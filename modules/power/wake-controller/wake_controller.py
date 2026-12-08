"""Manage a pool of designated Kubernetes worker nodes using WoL or switched PoE."""
import datetime
import json
import logging
import os
import re
import socket
import ssl
import time
import urllib.parse
import urllib.request

from kubernetes import client, config

log = logging.getLogger("wake-controller")


def _env(k, d):
    return os.environ.get(k, d)


DRY_RUN = _env("DRY_RUN", "true").lower() != "false"
POLL = int(_env("POLL_INTERVAL", "30"))
IDLE = int(_env("IDLE_DRAIN_SECONDS", "900"))
COOLDOWN = int(_env("WAKE_COOLDOWN", "180"))
POWER_MAP = json.loads(_env("NODE_POWER_MAP", "{}"))

PVE_TOKEN = _env("PROXMOX_API_TOKEN", "")
PVE_INSECURE = _env("PROXMOX_INSECURE", "false").lower() == "true"
POE_ENABLED = _env("POE_ENABLED", "false").lower() == "true"
POE_DRIVER = _env("POE_DRIVER", "").lower()
POE_HA_URL = _env("POE_HA_URL", "")
POE_HA_TOKEN = _env("POE_HA_TOKEN", "")
POE_HA_ENTITIES = json.loads(_env("POE_HA_ENTITIES", "{}"))
AM_URL = _env("ALERTMANAGER_URL", "")
# How long to keep trying to wake a down node before declaring it unresponsive.
# Only a later Ready observation resets the backoff.
WAKE_GIVEUP = int(_env("WAKE_GIVEUP_SECONDS", "900"))

last_busy = {}  # node -> ts last seen carrying workload
last_wake = {}  # node -> ts last woken
slept = set()   # nodes WE cordoned+powered off (so we know to uncordon on return)
confirmed_down = set()  # slept nodes we've since observed actually NotReady
node_silences = {}  # node -> [alertmanager silence id, ...] for deliberate sleeps
wake_since = {}  # node -> ts we STARTED trying to wake it (cleared when Ready)
unresponsive = set()  # nodes that ignored WoL long enough that we stopped asking


# --- hardware actions -------------------------------------------------------
def can_sleep(spec):
    """Check that the configured power backend can manage this worker."""
    m = spec.get("mechanism")
    if m == "wol":
        mac = spec.get("mac", "").replace(":", "").replace("-", "")
        endpoint = urllib.parse.urlsplit(spec.get("pve_endpoint", ""))
        configured = (
            re.fullmatch(r"[0-9a-fA-F]{12}", mac) is not None
            and endpoint.scheme == "https" and bool(endpoint.hostname)
            and bool(spec.get("pve_node"))
        )
        return configured and (DRY_RUN or bool(PVE_TOKEN))
    if m == "poe":
        entity = POE_HA_ENTITIES.get(str(spec.get("port")))
        driver_ready = POE_DRIVER == "ha" and all((POE_HA_URL, POE_HA_TOKEN, entity))
        return POE_ENABLED and (DRY_RUN or driver_ready)
    return False


def send_wol(mac, broadcast):
    packet = b"\xff" * 6 + bytes.fromhex(mac.replace(":", "").replace("-", "")) * 16
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.sendto(packet, (broadcast, 9))
    s.close()


def proxmox_node_shutdown(pve_node, endpoint):
    """Ask a Proxmox host to shut itself down (least-privilege Sys.PowerMgmt token).

    The worker is a VM with onboot=1, so it auto-starts when the host is later
    woken by a magic packet — wake(wol) targets the HOST NIC's MAC.
    """
    body = urllib.parse.urlencode({"command": "shutdown"}).encode()
    req = urllib.request.Request(
        f"{endpoint.rstrip('/')}/api2/json/nodes/{pve_node}/status",
        data=body,
        method="POST",
    )
    req.add_header("Authorization", f"PVEAPIToken={PVE_TOKEN}")
    ctx = ssl._create_unverified_context() if PVE_INSECURE else None
    with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
        log.info("proxmox: requested shutdown of node %s (HTTP %s)", pve_node, r.status)


def poe_set(port, on):
    """Enable/disable PoE on a switch port. Only the Home Assistant driver is
    wired (reliable, no reverse-engineering); other drivers raise so a misconfig
    fails loud instead of silently power-cutting a worker."""
    if POE_DRIVER == "ha":
        entity = POE_HA_ENTITIES.get(str(port))
        if not (POE_HA_URL and POE_HA_TOKEN and entity):
            raise RuntimeError(f"HA poe driver not fully configured for port {port}")
        action = "turn_on" if on else "turn_off"
        req = urllib.request.Request(
            f"{POE_HA_URL.rstrip('/')}/api/services/switch/{action}",
            data=json.dumps({"entity_id": entity}).encode(),
            method="POST",
            headers={"Authorization": f"Bearer {POE_HA_TOKEN}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            log.info("poe_set port %s -> %s via HA %s (HTTP %s)", port, on, entity, r.status)
        return
    raise NotImplementedError(
        "no PoE driver configured (set POE_DRIVER=ha + POE_HA_URL/TOKEN/ENTITIES, "
        "or implement your switch driver). Keep POE_ENABLED=false "
        "until a driver is configured and tested."
    )


def power_off(node):
    spec = POWER_MAP.get(node)
    if not spec:
        return
    mech = spec.get("mechanism")
    if DRY_RUN:
        log.info("[dry-run] would power off %s via %s", node, mech)
        return
    if mech == "wol":
        proxmox_node_shutdown(spec["pve_node"], spec["pve_endpoint"])
    elif mech == "poe":
        poe_set(spec["port"], False)
    else:
        raise ValueError(f"Unknown power mechanism: {mech}")


def wake(node):
    spec = POWER_MAP.get(node)
    if not spec:
        return
    mech = spec.get("mechanism")
    if DRY_RUN:
        log.info("[dry-run] would wake %s via %s", node, mech)
    elif mech == "wol":
        send_wol(spec["mac"], spec.get("broadcast", "255.255.255.255"))
        log.info("sent WoL magic packet to %s (%s)", node, spec["mac"])
    elif mech == "poe":
        if not POE_ENABLED:
            log.info("wake(%s): PoE mgmt disabled; worker stays on", node)
        else:
            poe_set(spec["port"], True)
            log.info("wake(%s): enabled PoE port %s", node, spec["port"])
    last_wake[node] = time.time()


# --- alertmanager silences (so a deliberate sleep doesn't page) --------------
def _am_request(path, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(f"{AM_URL.rstrip('/')}{path}", data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as r:
        raw = r.read()
        return json.loads(raw) if raw else None


def _rfc3339(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def silence_node(node, internal_ip):
    """Silence a node's down-cascade because WE deliberately powered it off. Covers
    both label schemes — node=<name> (KubeNodeUnreachable/NotReady/Kubelet*) and
    instance=<ip>:<port> (TargetDown for kubelet + node-exporter). A node that dies
    on its own is never cordoned by us, so it isn't silenced and still pages."""
    if DRY_RUN or not AM_URL or node in node_silences:
        return
    now = time.time()
    start, end = _rfc3339(now - 60), _rfc3339(now + 30 * 86400)  # long; removed on wake
    comment = f"wake-controller: {node} deliberately powered off (scale-to-zero)"
    matcher_sets = [
        # node-scoped: KubeNodeUnreachable / KubeNodeNotReady / KubeletInstanceUnreachable
        [{"name": "node", "value": node, "isRegex": False, "isEqual": True}],
    ]
    if internal_ip:
        ip_re = internal_ip.replace(".", r"\.") + r"(:[0-9]+)?"
        matcher_sets.append([{"name": "instance", "value": ip_re, "isRegex": True, "isEqual": True}])
    # A worker VM can share its power cycle with its dedicated hypervisor.
    host_ep = POWER_MAP.get(node, {}).get("pve_endpoint")
    if host_ep:
        host_ip = host_ep.split("://", 1)[-1].split("/", 1)[0].split(":", 1)[0]
        host_re = host_ip.replace(".", r"\.") + r"(:[0-9]+)?"
        matcher_sets.append([{"name": "instance", "value": host_re, "isRegex": True, "isEqual": True}])
    ids = []
    for m in matcher_sets:
        try:
            res = _am_request("/api/v2/silences", "POST", {
                "matchers": m, "startsAt": start, "endsAt": end,
                "createdBy": "wake-controller", "comment": comment,
            })
            ids.append(res["silenceID"])
        except Exception as e:  # noqa: BLE001 - never let alerting break the power loop
            log.warning("silence_node(%s): %s", node, e)
    if ids:
        node_silences[node] = ids
        log.info("silenced alerts for %s (%d silences)", node, len(ids))


def unsilence_node(node):
    if DRY_RUN or not AM_URL:
        return
    ids = node_silences.pop(node, [])
    for sid in ids:
        try:
            _am_request(f"/api/v2/silence/{sid}", "DELETE")
        except Exception as e:  # noqa: BLE001
            log.warning("unsilence_node(%s): %s", node, e)
    if ids:
        log.info("removed sleep-silences for %s", node)


def restore_silences():
    """Rebuild node_silences from Alertmanager on startup so delete-on-wake still
    works across controller restarts (state is otherwise in-memory only)."""
    if not AM_URL:
        return
    try:
        for s in _am_request("/api/v2/silences") or []:
            if s.get("status", {}).get("state") != "active" or s.get("createdBy") != "wake-controller":
                continue
            for name in POWER_MAP:  # node name is encoded in the comment
                if f": {name} " in s.get("comment", ""):
                    node_silences.setdefault(name, []).append(s["id"])
        if node_silences:
            log.info("restored sleep-silences: %s", {k: len(v) for k, v in node_silences.items()})
    except Exception as e:  # noqa: BLE001
        log.warning("could not restore silences: %s", e)


# --- kubernetes helpers -----------------------------------------------------
def node_ready(n):
    if not n:
        return False
    return any(c.type == "Ready" and c.status == "True" for c in (n.status.conditions or []))


def node_internal_ip(n):
    for a in (n.status.addresses or []) if n else []:
        if a.type == "InternalIP":
            return a.address
    return ""


def _is_managed_workload(p):
    refs = p.metadata.owner_references or []
    if any(o.kind == "DaemonSet" for o in refs):
        return False
    if "kubernetes.io/config.mirror" in (p.metadata.annotations or {}):
        return False
    return p.status.phase not in ("Succeeded", "Failed")


def workload_count(core, node):
    pods = core.list_pod_for_all_namespaces(field_selector=f"spec.nodeName={node}").items
    return sum(1 for p in pods if _is_managed_workload(p))


def has_pending(core):
    pods = core.list_pod_for_all_namespaces(field_selector="status.phase=Pending").items
    for p in pods:
        for c in p.status.conditions or []:
            if c.type == "PodScheduled" and c.status == "False" and c.reason == "Unschedulable":
                return True
    return False


CONTROL_PLANE_LABELS = {f"node-role.kubernetes.io/{role}" for role in ("control-plane", "master", "etcd")}
SLEEP_ANNOTATION = "homelab.io/power-sleep"


def cordon(core, node, on=True):
    if DRY_RUN:
        log.info("[dry-run] would %s %s", "cordon" if on else "uncordon", node)
        return
    core.patch_node(node, {
        "metadata": {"annotations": {SLEEP_ANNOTATION: "true" if on else None}},
        "spec": {"unschedulable": on},
    })


def drain(core, node):
    for p in core.list_pod_for_all_namespaces(field_selector=f"spec.nodeName={node}").items:
        if not _is_managed_workload(p):
            continue
        if DRY_RUN:
            log.info("[dry-run] would evict %s/%s", p.metadata.namespace, p.metadata.name)
            continue
        body = client.V1Eviction(
            metadata=client.V1ObjectMeta(name=p.metadata.name, namespace=p.metadata.namespace)
        )
        try:
            core.create_namespaced_pod_eviction(p.metadata.name, p.metadata.namespace, body)
        except Exception as e:  # noqa: BLE001 - PDB blocks are expected, retry next loop
            log.warning("evict %s/%s deferred: %s", p.metadata.namespace, p.metadata.name, e)


# --- control loop -----------------------------------------------------------
def reconcile(core):
    nodes = {n.metadata.name: n for n in core.list_node().items}
    now = time.time()
    # A hardware mapping is explicit and only worker nodes can be managed.
    eligible = {}
    for name, spec in POWER_MAP.items():
        node = nodes.get(name)
        if node is None or not can_sleep(spec):
            continue
        labels = node.metadata.labels or {}
        if CONTROL_PLANE_LABELS.intersection(labels) or labels.get("homelab.io/power") == "always_on":
            continue
        if node.spec.unschedulable and (node.metadata.annotations or {}).get(SLEEP_ANNOTATION) != "true":
            continue
        eligible[name] = node

    if has_pending(core):
        down = [name for name, node in eligible.items()
                if not node_ready(node) and name not in unresponsive
                and now - last_wake.get(name, 0) >= COOLDOWN]
        if down:
            name = down[0]
            wake_since.setdefault(name, now)
            waiting = now - wake_since[name]
            if waiting >= WAKE_GIVEUP:
                # Give up ASKING, not give up on the node: it stays uncordoned
                # and the moment it comes back on its own we reset below.
                log.error(
                    "%s has ignored wake attempts for %.0fs -> marking unresponsive, "
                    "stopping retries. Powered off at the wall, "
                    "dead, or WoL disabled in BIOS — needs a human.",
                    name, waiting,
                )
                unresponsive.add(name)
            else:
                log.info("pending pods present; waking %s (%.0fs so far)", name, waiting)
                wake(name)

    for name, n in eligible.items():
        if not node_ready(n):
            if name in slept:
                confirmed_down.add(name)  # our shutdown took effect; it's really down
                silence_node(name, node_internal_ip(n))  # ensure silenced while down (idempotent)
            continue
        # It answered. Whether it woke on its own, someone plugged it back in, or
        # the BIOS setting got fixed, clear the give-up state so normal
        # management (and normal alerting) resumes without an operator having to
        # restart this controller.
        if name in unresponsive:
            log.info("%s is Ready again after being unresponsive -> resuming management", name)
            unresponsive.discard(name)
            unsilence_node(name)
        wake_since.pop(name, None)
        # Node is Ready. Only treat it as "came back" once we've actually seen it go
        # NotReady — otherwise we'd uncordon in the ~40s Ready window right after
        # issuing the shutdown, before it powers off (which would also let pending
        # pods bind to a node that's about to die).
        if name in slept and name in confirmed_down:
            log.info("%s is Ready again -> uncordon", name)
            cordon(core, name, False)
            unsilence_node(name)  # it's back; let it alert normally again
            slept.discard(name)
            confirmed_down.discard(name)
            last_busy[name] = now
        if name in slept:
            continue  # asleep or awaiting power-off; don't re-sleep or re-evaluate
        if now - last_wake.get(name, 0) < COOLDOWN:
            continue
        if workload_count(core, name) > 0:
            last_busy[name] = now
            continue
        # Only disrupt a node we can actually power off; otherwise it's always-on.
        idle_for = now - last_busy.get(name, now)
        if idle_for >= IDLE:
            log.info("%s idle %.0fs >= %ds -> cordon+drain+off", name, idle_for, IDLE)
            cordon(core, name, True)
            try:
                drain(core, name)
                # Eviction is asynchronous; respect remaining pods and PDBs.
                if workload_count(core, name) > 0:
                    cordon(core, name, False)
                    last_busy[name] = now
                    continue
                power_off(name)
            except Exception:
                cordon(core, name, False)
                last_busy[name] = now
                raise
            silence_node(name, node_internal_ip(n))  # deliberate sleep -> don't page
            slept.add(name)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    config.load_incluster_config()
    core = client.CoreV1Api()
    # Seed idle accounting from startup so a node that's idle from the start still
    # accrues idle time and eventually sleeps (otherwise last_busy is only set when
    # a workload appears, and a never-busy node would never be considered idle).
    now0 = time.time()
    for name in POWER_MAP:
        last_busy.setdefault(name, now0)
    # Resume ownership only for nodes previously marked by this controller.
    restore_silences()
    try:
        for n in core.list_node().items:
            name = n.metadata.name
            annotations = n.metadata.annotations or {}
            labels = n.metadata.labels or {}
            if CONTROL_PLANE_LABELS.intersection(labels) or labels.get("homelab.io/power") == "always_on":
                continue
            if name not in POWER_MAP or annotations.get(SLEEP_ANNOTATION) != "true" or not n.spec.unschedulable:
                continue
            if node_ready(n):
                log.info("%s cordoned but Ready at startup -> uncordon (returned on its own)", name)
                cordon(core, name, False)
                unsilence_node(name)
                last_busy[name] = now0
            else:
                slept.add(name)
                confirmed_down.add(name)
        if slept:
            log.info("recovered slept (cordoned) nodes: %s", sorted(slept))
    except Exception as e:  # noqa: BLE001
        log.warning("could not recover slept state: %s", e)
    log.info(
        "wake-controller up (dry_run=%s poe_enabled=%s pve_token=%s am=%s idle=%ds nodes=%s)",
        DRY_RUN, POE_ENABLED, "set" if PVE_TOKEN else "unset", "set" if AM_URL else "unset",
        IDLE, list(POWER_MAP),
    )
    while True:
        try:
            reconcile(core)
        except Exception as e:  # noqa: BLE001 - keep the loop alive
            log.exception("reconcile error: %s", e)
        time.sleep(POLL)


if __name__ == "__main__":
    main()

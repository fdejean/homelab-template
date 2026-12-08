# Provision lab hosts

The playbooks build the host layer below Flux. Copy `inventory/example.yml` into the private deployment repository, edit the inventory groups for your hardware, and supply the connection user and SSH identity through your usual Ansible configuration. The example uses unresolvable names under `.invalid` and leaves disk identifiers, image checksums, login keys, and export clients for each site to supply.

From `ansible/`, install the collections and inspect the play without opening an SSH connection.

```sh
ansible-galaxy collection install -r requirements.yml
ansible-inventory -i inventory/example.yml --graph
ansible-playbook -i inventory/example.yml playbooks/site.yml --syntax-check
ansible-playbook -i inventory/example.yml playbooks/site.yml --list-hosts
```

Supply your private inventory with `-i` when running individual playbooks. The control node requires Ansible and SSH. Targets use Debian-family Linux, Python, sudo or root, and systemd. The Proxmox play targets a Proxmox VE node with `qm`. The Pi image builder needs an arm64 Debian host or configured arm64 binary emulation for its chroot.

| Playbook | Inventory group | What it manages |
| --- | --- | --- |
| `common.yml` | `managed_hosts` | Debian packages, unattended upgrades, timezone and optional QEMU guest agent. Configure WoL on physical hosts with `power_domain: wol` and `wol_interface`. Set `common_egress_guard_hosts` to deny host-originated traffic to selected IPv4 destinations. Optional GitHub SSH key refresh uses `common_admin_github_user` and `common_admin_keys_users`. Enable password hardening after key-based access works. |
| `proxmox_template.yml` | `proxmox` | Builds a Debian cloud-init VM template and verifies its name/VMID on reruns. Set `proxmox_template_vmid`, `_bridge`, `_storage`, `_image_url`, and `_checksum` using the `proxmox_template` prefix. Use that VMID with the [Proxmox OpenTofu module](../tofu/modules/vm/). |
| `nas.yml` | `nas` | Manages ZFS datasets, an ARC limit, scoped NFS exports and Sanoid snapshots on a dedicated NAS. Supply the pool, datasets and exports. A new pool requires `nas_create_pool: true` plus the blank disks' stable by-id paths. The role passes no force option. Install headers for the running kernel for ZFS DKMS. |
| `netboot.yml` | `netboot` | Builds a per-Pi TFTP tree and NFS root from a Raspberry Pi OS Lite arm64 image. Supply a pinned `netboot_image_url` and `netboot_image_checksum` (`sha256:…`), `netboot_nas_ip`, `netboot_ssh_pubkey`, `netboot_nfs_allowed` and `netboot_clients` entries with a hostname and eight-character board serial. Set DHCP's next-server address and configure each Pi's boot order for network boot. These root exports allow client root access, so restrict them to the boot clients' trusted network. |
| `k3s.yml` | `k3s_server`, `k3s_agents` | Installs the control plane and joins workers serially. The role waits for each node to report Ready before proceeding. |
| `docker_host.yml` | `docker_hosts` | Installs Docker Engine, Compose and Buildx from the Debian Docker repository and configures log rotation. The daemon uses its Unix socket. `docker_host_users` grants selected accounts root-equivalent socket access. |
| `node_exporter.yml` | `monitor_hosts` | Enables the Debian Prometheus node_exporter service on bare-metal machines for host and hardware metrics. Set the scrape targets in the private monitoring configuration. |
| `operations_access.yml` | `observer_hosts` | Installs an SSH key restricted to fixed reports. Supply one `operations_pubkey` and select `operations_commands` from `uptime`, `disk`, `memory`, `services`, `kernel`, and `zpool`. For example, `ssh lab-observer@HOST uptime` runs one report. Use a dedicated account whose only login key is managed by this role. The optional last two reports require sudo. |
| `macos_service.yml` | `macos_hosts` | Runs a site-provided executable as an unprivileged launchd job. Install the application privately and set `macos_service_label`, `macos_service_user`, `macos_service_directory`, and `macos_service_arguments` (absolute program path followed by its arguments). Supply secrets through the application's private configuration. |

## K3s and storage

Use one always-on server, zero or more workers, and unique inventory hostnames suitable as Kubernetes node names. Set `k3s_api_host` to the server's reachable DNS name or IPv4 address. Set per-host `k3s_node_labels` for scheduling and `k3s_node_ip` or `k3s_flannel_iface` on multi-homed nodes. K3s applies registration labels when a node first joins. The inventory's power labels are examples for always-on and wake-on-LAN scheduling.

The server uses embedded etcd, snapshots every six hours, and retains 20 snapshots. Set `k3s_etcd_snapshot_nfs` to the private NFS export and `k3s_etcd_snapshot_dir` to a dedicated mountpoint to store snapshots off-host. Back up `/var/lib/rancher/k3s/server/token` with the snapshots in private storage. [K3s backup and restore](https://docs.k3s.io/datastore/backup-restore)

A worker receives a CA-bound, agent-only join token. Tokens and the admin kubeconfig are root-readable, and the playbook suppresses token values in task output. Retrieve `/etc/rancher/k3s/k3s.yaml` through your private administration channel and replace its loopback API address with the configured endpoint. Bundled Traefik is disabled so the [Flux infrastructure layer](../kubernetes/infrastructure/README.md) can own ingress.

The role pins both the installer and binary to `k3s_version`. The initial release is `v1.36.7+k3s1`. Upgrade one Kubernetes minor at a time and check the supported versions of your controllers. K3s 1.32 and newer load the graceful-shutdown kubelet drop-in. This playbook configures fresh hosts and manages subsequent runs on those hosts. Review any existing service environment, config, node names, and join tokens before adopting an existing cluster. [K3s configuration](https://docs.k3s.io/installation/configuration)

On a Pi with NFS root, containerd needs local storage. Set `k3s_data_device` to a prepared filesystem by UUID or device path. The role mounts it at `/var/lib/rancher/k3s`. For a new dedicated disk, set `k3s_format_blank_device: true` and use a stable whole-disk `/dev/disk/by-id/` path. The initializer reads the entire device to check for zero bytes before creating ext4; it accepts an already initialized `k3s-data` volume on later runs. Prepare nonzero disks separately. Disk initialization is disabled by default. Configure `netboot_fan_curve` to supply four optional Pi 5 device-tree fan levels. Preseeding and TFTP root content use your private Pi inventory.

On a cgroup v2 worker with local ext4 storage, set a positive `k3s_swap_size_mb` (for example `2048`) to create a root-only swapfile on the K3s data volume. The role configures kubelet's `LimitedSwap` policy and sets `vm.swappiness` to 10 by default. Keep swap on encrypted storage when swap contents require confidentiality. Size changes and removal require a maintenance window to deactivate the swapfile and adjust its fstab and kubelet configuration. [Kubernetes swap management](https://kubernetes.io/docs/concepts/cluster-administration/swap-memory-management/)

For a NAS with application volumes and control-plane snapshots, the inventory can specify dataset-level export policy. Replace the example network with the authorized clients. An NFS subdirectory provisioner that changes ownership may require `no_root_squash` on its dedicated dataset.

```yaml
nas_pool_name: tank
nas_nfs_allowed: 192.0.2.0/24
nas_datasets:
  - {name: appdata}
  - {name: backups}
  - {name: etcd}
nas_exports:
  - {name: appdata, options: "rw,sync,no_subtree_check,no_root_squash"}
  - {name: backups, options: "rw,sync,no_subtree_check,root_squash"}
  - {name: etcd, options: "rw,sync,no_subtree_check,no_root_squash"}
nas_sanoid_datasets: [appdata, etcd]
```

The Pi builder seeds a sudo-capable automation user. Provision each client's initial root under a dedicated, empty build directory and protect write access to the exports. The image checksum selects its cache entry. The first successful image copy leaves a marker in the client root, so subsequent runs preserve client data. A new boot image for an existing client should be staged in a fresh directory and switched over during maintenance.

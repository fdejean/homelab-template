# Architecture and recovery

An always-on hypervisor runs the K3s server VM. Storage and networking stay available independently of worker capacity. A second hypervisor can host a worker that starts with the machine; diskless ARM workers can boot from the NAS. One operator can combine or omit these roles when adapting the inventory.

```mermaid
flowchart LR
  Router["Router / firewall<br/>DNS and DHCP"] --> Control["Always-on K3s server<br/>Flux and platform controllers"]
  Router --> Worker["Dedicated compute host<br/>worker VM"]
  Router --> Pi["Network-booted workers"]
  NAS["ZFS NAS<br/>NFS, TFTP, snapshots"] --> Pi
  NAS --> Control
  NAS --> Worker
  Platform["Private infrastructure repo"] --> Control
  Workloads["Private workload repo"] --> Control
  Control -->|wake and schedule| Worker
  Control -->|optional switched PoE| Pi
```

## Decisions to carry into an instance

- **Control plane.** A single K3s server with embedded etcd keeps the baseline small. During a server outage the Kubernetes API and scheduling are unavailable. Enable etcd snapshots and keep a protected copy of the K3s server token with each backup set. K3s uses the original token when restoring encrypted bootstrap data. A snapshot that exists only on the server's disk shares its failure domain. [K3s backup and restore](https://docs.k3s.io/datastore/backup-restore)
- **Storage.** Keep shared files on the NFS class backed by the always-on NAS. Use node-local storage on an always-on node for SQLite and other file-backed databases that require local locking semantics. A local-path PVC stays attached to its original node. Plan app-consistent backups separately from ZFS snapshots and K3s datastore snapshots.
- **Compute.** The wake controller and ingress or scale controller must be available while worker nodes sleep. Put the control plane, router and NAS outside the power map. Size and label the always-on nodes before enabling monitoring or self-hosted runners.
- **Networks.** The router owns the trusted network, firewall, DHCP and next-server configuration. Private DNS, hypervisor management, storage exports, the boot segment, and the L2 broadcast domain for WoL must agree with the deployment inventory. Provision router interfaces and physical switch/firmware settings in the deployment environment.
- **Remote access.** Use Tailscale identities and policy for private access. Publish a hostname through a Cloudflare tunnel only when intentionally configured with its identity and origin policy. Keep the actual DNS records, policy principals and origin routes in the deployment.
- **Recovery inputs.** Preserve the private repositories, age key backup, K3s token and snapshots, private OpenTofu state, NAS backups and router configuration. Restore routing and storage, then the server and Flux credentials, then reconcile infrastructure and private workloads. Test restores on separate capacity.

[Back to the setup guide](../README.md)

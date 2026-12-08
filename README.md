# Homelab template

This is the infrastructure-as-code template for our homelab. Our four-node K3s cluster runs Linux on **x86-64 (AMD64)** and **ARM64**. A Mac mini runs **macOS on Apple Silicon (ARM64)** alongside the cluster. With the on-demand worker asleep, the lab draws about 31 W at idle.

<p align="center">
  <img src="docs/images/homelab.webp" width="360" alt="DIGITUS 10-inch homelab rack with the N100 mini PC, PoE switch and Raspberry Pis">
</p>

## The Stack

We use OpenTofu to create the Proxmox VMs and Ansible to configure the hosts. Once K3s is up, Flux deploys workloads from Git, where SOPS and age keep secrets encrypted. We reach the lab through Tailscale, route HTTPS traffic with Traefik, and use Grafana to see the power draw Prometheus records as workers wake and sleep.

Both **Raspberry Pi 5 workers boot over the network**. Each fetches its boot files from the NAS over TFTP, then mounts its own root filesystem over NFS. The [Ansible NAS role](ansible/roles/nas/) manages the ZFS datasets, NFS shares and scheduled Sanoid snapshots. The third worker is a VM on the i7, which wakes over LAN when the cluster needs more capacity.

```mermaid
flowchart LR
    subgraph Cluster["K3s cluster · managed by Flux"]
        direction TB
        Control["Control plane<br/>N100 Proxmox VM"] --- Intel["x86-64 worker<br/>i7 Proxmox VM"]
        Control --- ARM["ARM64 workers<br/>2 × Raspberry Pi 5"]
    end
    Router["pfSense on the N100"] --- LAN["Lab LAN"]
    LAN --- Cluster
    LAN --- NAS["Pi 5 NAS<br/>ZFS storage over NFS"]
    LAN --- Mac["M4 Pro Mac mini<br/>Native macOS services"]
```

## Our hardware

| Hardware | Role in the lab |
| --- | --- |
| Intel N100 mini PC · 16 GB RAM | Always-on Proxmox host for the pfSense router and K3s control plane |
| Intel Core i7-6700 desktop · 24 GB RAM | On-demand Proxmox host for the x86-64 worker |
| 2 × Raspberry Pi 5 · 8 GB RAM each | PoE-powered ARM64 workers |
| Raspberry Pi 5 · 8 GB RAM, 3 × 2 TB SSDs | Always-on ZFS RAIDZ1 NAS providing NFS storage and snapshots |
| Mac mini M4 Pro · 24 GB unified memory | Native macOS services managed by Ansible and launchd |
| TP-Link TL-SG108PE | Eight-port gigabit switch with four PoE+ ports |

## Grafana

These recordings use the [template dashboard](kubernetes/infrastructure/configs/dashboard/homelab-overview.json) with simulated metrics. Power rises as the fourth worker wakes to take load, then drops back to idle when it sleeps.

![Grafana power and energy panels showing the simulated worker wake and sleep cycle](docs/images/grafana-power.gif)

<details>
<summary>See node readiness and CPU usage during the same cycle</summary>

![Grafana cluster panels showing the ready node count rise from three to four and return to three](docs/images/grafana-cluster.gif)

</details>

## Use the template

Choose **Use this template → Create a new repository → Private** and fill in your own inventory. The included workload is a demo. Your apps, routes and encrypted secrets can live in a separate private repository.

[Setup guide](docs/setup.md) · [Architecture and recovery](docs/architecture.md) · [Private workload setup](examples/private-workloads/) · [MIT license](LICENSE)

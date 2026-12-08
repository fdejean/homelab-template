# Homelab template

This is the infrastructure-as-code template for our homelab. Our four-node K3s cluster runs Linux on **x86-64 (AMD64)** and **ARM64**. A Mac mini runs **macOS on Apple Silicon (ARM64)** alongside the cluster. With the on-demand worker asleep, the lab draws about 31 W at idle.

<p align="center">
  <img src="docs/images/homelab.webp" width="360" alt="DIGITUS 10-inch homelab rack with the N100 mini PC, PoE switch and Raspberry Pis">
</p>

## The Stack

- **Provisioning.** OpenTofu creates VMs on Proxmox. Ansible configures the Linux hosts and manages native macOS services with launchd.
- **Kubernetes and GitOps.** K3s runs the cluster. Flux applies manifests from Git, where SOPS and age keep secrets encrypted.
- **Networking.** pfSense handles routing and firewall rules, Tailscale provides private remote access, and Traefik routes HTTPS requests to services.
- **Storage.** The NAS serves ZFS datasets over NFS. K3s also provides node-local storage for workloads that need a local disk.
- **Monitoring.** Prometheus collects metrics and Grafana shows node health, storage use and power draw.

## Our hardware

| Hardware | Role in the lab |
| --- | --- |
| Intel N100 mini PC · 16 GB RAM | Always-on Proxmox host for the pfSense router and K3s control plane |
| Intel Core i7-6700 desktop · 24 GB RAM | Hosts a K3s worker VM on Proxmox. Wake-on-LAN starts the host when pods need more capacity |
| 2 × Raspberry Pi 5 · 8 GB RAM each | PoE-powered ARM64 workers that boot over the network from the NAS |
| Raspberry Pi 5 · 8 GB RAM, 3 × 2 TB SSDs | Always-on ZFS RAIDZ1 NAS providing NFS storage and snapshots |
| Mac mini M4 Pro · 24 GB unified memory | Native macOS services managed by Ansible and launchd |
| TP-Link TL-SG108PE | Eight-port gigabit switch with four PoE+ ports |

## Use the template

Choose **Use this template → Create a new repository → Private** and fill in your own inventory. The included workload is a demo. Your apps, routes and encrypted secrets can live in a separate private repository.

[Setup guide](docs/setup.md) · [Architecture and recovery](docs/architecture.md) · [Private workload setup](examples/private-workloads/) · [MIT license](LICENSE)

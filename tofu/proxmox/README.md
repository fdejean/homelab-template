# Proxmox guests

The root config provisions a map of full cloud-init clones through one Proxmox API endpoint. Each guest can specify its own hypervisor, VM ID, CPU, memory, disk, bridge, VLAN, SSH public key, IP configuration and startup policy. The example pairs an always-on control plane with a worker that starts when its dedicated host wakes. Add a guest for an isolated Docker host in the same way.

Build a cloud-init template on each target node first. The [Ansible host configuration](../../ansible/) includes this workflow. For disk resizing, the source must use a `scsi0` root disk and the requested size must be at least its original size.

Copy `terraform.tfvars.example` to `terraform.tfvars` in this directory. Set your values and export `PROXMOX_VE_ENDPOINT` and `PROXMOX_VE_API_TOKEN` from private storage. Run `tofu init`, `tofu validate` and `tofu plan` here. A clone using DHCP needs a stable lease or DNS record for the Ansible inventory.

For independent Proxmox installations, use a separate root/state per API endpoint with its own subset of guests and credentials. A single root can target multiple nodes of the same Proxmox cluster. Keep private state available for recovery and check any replacement in the plan before adopting existing VMs.

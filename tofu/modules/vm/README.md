# Proxmox cloud-init VM

This optional OpenTofu module clones one Linux VM from a cloud-init template on the same Proxmox node. It defaults to DHCP and installs a public SSH key for the guest login. The [fleet configuration](../../proxmox/) shows how to specify a static address, gateway, VM sizing, VLAN and startup policy. The target datastore must support VM disks, and the bridge must reach a DHCP server.

To use it, create a root configuration in the `tofu/` directory of your private deployment repository. For example, save this as `tofu/main.tf`.

```hcl
terraform {
  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = "~> 0.111.0"
    }
  }
}

provider "proxmox" {}

variable "guest" {
  type = object({
    name                = string
    node_name           = string
    template_id         = number
    datastore_id        = string
    bridge              = string
    guest_user          = string
    ssh_public_key_path = string
  })
}

module "vm" {
  source = "./modules/vm"

  name           = var.guest.name
  node_name      = var.guest.node_name
  template_id    = var.guest.template_id
  datastore_id   = var.guest.datastore_id
  bridge         = var.guest.bridge
  guest_user     = var.guest.guest_user
  ssh_public_key = file(pathexpand(var.guest.ssh_public_key_path))
}
```

Set `guest` in a local `terraform.tfvars` using your own site values and the path to a public key (`.pub`). Set `PROXMOX_VE_ENDPOINT` and `PROXMOX_VE_API_TOKEN` in the calling environment. From `tofu/`, run `tofu init`, `tofu validate`, then `tofu plan` to review the proposed VM. [Provider setup and authentication](https://github.com/bpg/terraform-provider-proxmox/blob/v0.111.0/docs/index.md)

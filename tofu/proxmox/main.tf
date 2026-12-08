terraform {
  required_version = ">= 1.9"
  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = "~> 0.111.0"
    }
  }
}

# The provider accepts PROXMOX_VE_ENDPOINT and PROXMOX_VE_API_TOKEN.
provider "proxmox" {}

variable "guests" {
  description = "Guests managed through this endpoint, keyed by guest hostname."
  type = map(object({
    node_name     = string
    template_id   = number
    datastore_id  = string
    bridge        = string
    guest_user    = string
    public_key    = string
    vm_id         = optional(number)
    cores         = optional(number)
    memory_mib    = optional(number)
    root_disk_gib = optional(number)
    ipv4_address  = optional(string, "dhcp")
    ipv4_gateway  = optional(string)
    dns_servers   = optional(list(string), [])
    on_boot       = optional(bool, true)
    vlan_id       = optional(number)
    tags          = optional(list(string), [])
  }))
}

module "guest" {
  for_each = var.guests
  source   = "../modules/vm"

  name           = each.key
  node_name      = each.value.node_name
  template_id    = each.value.template_id
  datastore_id   = each.value.datastore_id
  bridge         = each.value.bridge
  guest_user     = each.value.guest_user
  ssh_public_key = trimspace(file(pathexpand(each.value.public_key)))
  vm_id          = each.value.vm_id
  cores          = each.value.cores
  memory_mib     = each.value.memory_mib
  root_disk_gib  = each.value.root_disk_gib
  ipv4_address   = each.value.ipv4_address
  ipv4_gateway   = each.value.ipv4_gateway
  dns_servers    = each.value.dns_servers
  on_boot        = each.value.on_boot
  vlan_id        = each.value.vlan_id
  tags           = each.value.tags
}

output "vm_ids" {
  value = { for name, guest in module.guest : name => guest.vm_id }
}

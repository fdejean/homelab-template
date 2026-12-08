terraform {
  required_version = ">= 1.9"

  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = "~> 0.111.0"
    }
  }
}

resource "proxmox_virtual_environment_vm" "guest" {
  name      = var.name
  node_name = var.node_name

  clone {
    vm_id        = var.template_id
    full         = true
    datastore_id = var.datastore_id
  }

  network_device {
    bridge = var.bridge
  }

  initialization {
    datastore_id = var.datastore_id

    ip_config {
      ipv4 {
        address = "dhcp"
      }
    }

    user_account {
      username = var.guest_user
      keys     = [trimspace(var.ssh_public_key)]
    }
  }
}

output "vm_id" {
  description = "VM ID allocated by Proxmox for the clone."
  value       = proxmox_virtual_environment_vm.guest.vm_id
}

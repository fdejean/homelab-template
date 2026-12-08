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
  vm_id     = var.vm_id
  on_boot   = var.on_boot
  tags      = var.tags

  dynamic "cpu" {
    for_each = var.cores == null ? [] : [var.cores]
    content {
      cores = cpu.value
      type  = "host"
    }
  }

  dynamic "memory" {
    for_each = var.memory_mib == null ? [] : [var.memory_mib]
    content {
      dedicated = memory.value
    }
  }

  dynamic "disk" {
    for_each = var.root_disk_gib == null ? [] : [var.root_disk_gib]
    content {
      datastore_id = var.datastore_id
      interface    = "scsi0"
      size         = disk.value
    }
  }

  clone {
    vm_id        = var.template_id
    full         = true
    datastore_id = var.datastore_id
  }

  network_device {
    bridge  = var.bridge
    vlan_id = var.vlan_id
  }

  initialization {
    datastore_id = var.datastore_id

    ip_config {
      ipv4 {
        address = var.ipv4_address
        gateway = var.ipv4_gateway
      }
    }

    dynamic "dns" {
      for_each = length(var.dns_servers) == 0 ? [] : [var.dns_servers]
      content {
        servers = dns.value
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

variable "name" {
  description = "Hostname for the new guest."
  type        = string
}

variable "node_name" {
  description = "Proxmox node hosting the source template and the new VM."
  type        = string
}

variable "template_id" {
  description = "ID of a Linux cloud-init VM template on this node."
  type        = number
}

variable "datastore_id" {
  description = "Destination storage for the cloned disks and the cloud-init drive."
  type        = string
}

variable "bridge" {
  description = "Proxmox bridge connected to a network with DHCP."
  type        = string
}

variable "guest_user" {
  description = "Linux login name to configure through cloud-init."
  type        = string
}

variable "ssh_public_key" {
  description = "OpenSSH public key for the guest login."
  type        = string
}

variable "vm_id" {
  description = "Optional VM ID. Proxmox allocates one when omitted."
  type        = number
  default     = null
}

variable "on_boot" {
  description = "Start the VM when its Proxmox host boots."
  type        = bool
  default     = null
}

variable "cores" {
  type    = number
  default = null
}

variable "memory_mib" {
  type    = number
  default = null
}

variable "root_disk_gib" {
  description = "Optional enlarged scsi0 disk size. Use a template with its root disk on scsi0."
  type        = number
  default     = null
}

variable "tags" {
  type    = list(string)
  default = null
}

variable "vlan_id" {
  type    = number
  default = null
}

variable "ipv4_address" {
  description = "Cloud-init IPv4 CIDR or dhcp."
  type        = string
  default     = "dhcp"
}

variable "ipv4_gateway" {
  type    = string
  default = null
}

variable "dns_servers" {
  type    = list(string)
  default = []
}

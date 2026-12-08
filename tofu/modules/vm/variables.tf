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

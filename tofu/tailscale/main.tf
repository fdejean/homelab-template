terraform {
  required_version = ">= 1.9"
  required_providers {
    tailscale = {
      source  = "tailscale/tailscale"
      version = "~> 0.29.2"
    }
  }
}

provider "tailscale" {}

variable "manage_policy" {
  description = "Enable ownership of the complete policy on a new tailnet."
  type        = bool
  default     = false
}

variable "subnet_routes" {
  description = "Routes advertised by a subnet router owned by tag:gateway."
  type        = set(string)
  default     = []
  validation {
    condition     = alltrue([for subnet in var.subnet_routes : can(cidrhost(subnet, 0))])
    error_message = "Each advertised route must be an IPv4 or IPv6 CIDR prefix."
  }
}

variable "allow_exit_node" {
  type    = bool
  default = false
}

variable "ssh_users" {
  description = "OS accounts permitted for Tailscale SSH administrators."
  type        = set(string)
  default     = ["autogroup:nonroot"]
}

locals {
  nodes = ["tag:server", "tag:worker", "tag:cloud"]
  policy = {
    tagOwners = {
      "tag:server"       = ["autogroup:admin"]
      "tag:worker"       = ["autogroup:admin"]
      "tag:storage"      = ["autogroup:admin"]
      "tag:gateway"      = ["autogroup:admin"]
      "tag:cloud"        = ["autogroup:admin"]
      "tag:k8s-operator" = ["autogroup:admin"]
      "tag:k8s"          = ["tag:k8s-operator"]
    }
    autoApprovers = merge(
      { routes = { for route in var.subnet_routes : route => ["tag:gateway"] } },
      var.allow_exit_node ? { exitNode = ["tag:gateway"] } : {}
    )
    acls = [
      { action = "accept", src = ["autogroup:admin"], dst = ["*:*"] },
      { action = "accept", src = local.nodes, dst = [for node in local.nodes : "${node}:*"] },
      { action = "accept", src = local.nodes, dst = ["tag:storage:2049", "tag:storage:111"] },
    ]
    ssh = [
      { action = "check", src = ["autogroup:admin"], dst = ["tag:server", "tag:worker", "tag:storage", "tag:gateway", "tag:cloud"], users = var.ssh_users },
    ]
    tests = [
      { src = "tag:worker", accept = ["tag:server:6443", "tag:storage:2049"], deny = ["tag:gateway:22"] }
    ]
  }
}

resource "tailscale_acl" "policy" {
  count                      = var.manage_policy ? 1 : 0
  acl                        = jsonencode(local.policy)
  overwrite_existing_content = false
  reset_acl_on_destroy       = false
}

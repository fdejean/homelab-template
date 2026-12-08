terraform {
  required_version = ">= 1.9"
  required_providers {
    ovh = {
      source  = "ovh/ovh"
      version = "~> 1.8.0"
    }
    tailscale = {
      source  = "tailscale/tailscale"
      version = "~> 0.29.2"
    }
  }
}

provider "ovh" {}
provider "tailscale" {}

variable "workers" {
  description = "Private worker names mapped to their OVH project, region, image, flavor and existing SSH key."
  type = map(object({
    project_id   = string
    region       = string
    image_id     = string
    flavor_id    = string
    ssh_key_name = string
  }))
  default = {}
  validation {
    condition     = alltrue([for name in keys(var.workers) : can(regex("^[a-z]([a-z0-9-]{0,61}[a-z0-9])?$", name))])
    error_message = "Worker keys must be valid DNS hostname labels."
  }
}

variable "k3s_version" {
  description = "Exact upstream K3s version matching the private cluster."
  type        = string
  default     = null
}

variable "server_url" {
  description = "K3s API HTTPS URL reachable from the worker over the overlay."
  type        = string
  default     = null
  validation {
    condition     = var.server_url == null || can(regex("^https://[^/]+/?$", var.server_url))
    error_message = "Supply the HTTPS address of the private K3s API."
  }
}

variable "agent_token" {
  description = "Private K3s secure-format agent join token."
  type        = string
  sensitive   = true
  default     = null
}

resource "tailscale_tailnet_key" "worker" {
  for_each            = var.workers
  reusable            = false
  ephemeral           = true
  preauthorized       = true
  expiry              = 3600
  recreate_if_invalid = "never"
  tags                = ["tag:cloud"]
}

resource "ovh_cloud_project_instance" "worker" {
  for_each       = var.workers
  service_name   = each.value.project_id
  region         = each.value.region
  billing_period = "hourly"
  name           = each.key
  lifecycle {
    precondition {
      condition     = var.server_url != null && try(length(var.k3s_version), 0) > 0 && try(length(var.agent_token), 0) > 0
      error_message = "Each worker needs a cluster API URL, K3s version and private agent token."
    }
  }
  boot_from {
    image_id = each.value.image_id
  }
  flavor {
    flavor_id = each.value.flavor_id
  }
  network {
    public = true
  }
  ssh_key {
    name = each.value.ssh_key_name
  }
  user_data = templatefile("${path.module}/cloud-init.yaml.tftpl", {
    settings = yamlencode({
      hostname = each.key
      write_files = [
        {
          path        = "/root/.overlay-auth"
          permissions = "0600"
          content     = tailscale_tailnet_key.worker[each.key].key
        },
        {
          path        = "/etc/rancher/k3s/agent-token"
          permissions = "0600"
          content     = var.agent_token
        },
        {
          path        = "/etc/rancher/k3s/config.yaml"
          permissions = "0600"
          content = yamlencode({
            server        = var.server_url
            token-file    = "/etc/rancher/k3s/agent-token"
            flannel-iface = "tailscale0"
            node-label    = ["homelab.io/power=cloud"]
          })
        },
        {
          path        = "/etc/rancher/k3s/install-version"
          permissions = "0600"
          content     = var.k3s_version
        }
      ]
    })
  })
}

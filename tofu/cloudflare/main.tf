terraform {
  required_version = ">= 1.9"
  required_providers {
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "~> 5.21.1"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.9.0"
    }
  }
}

provider "cloudflare" {}

variable "account_id" {
  type    = string
  default = null
}

variable "existing_idp_id" {
  description = "Existing Access identity provider used when the optional GitHub IdP is disabled."
  type        = string
  default     = null
}

variable "manage_github_idp" {
  type    = bool
  default = false
}

variable "github_oauth" {
  description = "GitHub OAuth application credentials for the optional managed IdP."
  type        = object({ client_id = string, client_secret = string })
  default     = null
  sensitive   = true
}

variable "tenants" {
  description = "Tunnel names mapped to their DNS zone, private origin, and per-host Access email allowlists."
  type = map(object({
    zone_id            = string
    origin             = string
    origin_server_name = optional(string)
    services           = map(object({ allowed_emails = list(string) }))
  }))
  default = {}
  validation {
    condition = alltrue(flatten([
      for tenant in values(var.tenants) : [
        for service in values(tenant.services) : length(service.allowed_emails) > 0
      ]
    ]))
    error_message = "Every published hostname needs at least one allowed email address."
  }
}

resource "cloudflare_zero_trust_access_identity_provider" "github" {
  count      = var.manage_github_idp ? 1 : 0
  account_id = var.account_id
  name       = "GitHub"
  type       = "github"
  config     = var.github_oauth
  lifecycle {
    precondition {
      condition     = var.github_oauth != null && var.account_id != null
      error_message = "Supply the account ID and OAuth credentials for the managed identity provider."
    }
  }
}

module "tenant" {
  for_each           = var.tenants
  source             = "./modules/tenant"
  account_id         = var.account_id
  zone_id            = each.value.zone_id
  tunnel_name        = each.key
  origin             = each.value.origin
  origin_server_name = each.value.origin_server_name
  services           = each.value.services
  idp_id             = var.manage_github_idp ? cloudflare_zero_trust_access_identity_provider.github[0].id : var.existing_idp_id
}

output "connector_tokens" {
  value     = { for name, tenant in module.tenant : name => tenant.tunnel_token }
  sensitive = true
}

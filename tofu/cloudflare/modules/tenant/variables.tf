variable "account_id" {
  description = "Cloudflare account that owns this tenant's tunnel + Access."
  type        = string
  nullable    = false
}

variable "zone_id" {
  description = "Zone in which this tenant's DNS records are created."
  type        = string
}

variable "tunnel_name" {
  description = "Name of this tenant's cloudflared tunnel."
  type        = string
}

variable "origin" {
  description = "Backend the tunnel proxies to (in-cluster Traefik)."
  type        = string
}

variable "idp_id" {
  description = "Access identity provider ID used to authenticate users."
  type        = string
  nullable    = false
}

variable "services" {
  description = "Published services for this tenant, keyed by public FQDN."
  type = map(object({
    allowed_emails = list(string)
  }))
}

variable "session_duration" {
  description = "Access session lifetime."
  type        = string
  default     = "24h"
}

variable "origin_server_name" {
  description = "Optional certificate hostname when connecting to an HTTPS origin."
  type        = string
  default     = null
}

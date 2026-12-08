terraform {
  required_providers {
    # Provider is passed in by the root (default now; an aliased per-account
    # provider later, when a tenant moves to its own Cloudflare account).
    cloudflare = {
      source = "cloudflare/cloudflare"
    }
    random = {
      source = "hashicorp/random"
    }
  }
}

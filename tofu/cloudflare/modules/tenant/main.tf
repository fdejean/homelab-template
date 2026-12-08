# One tenant = one cloudflared tunnel + its DNS + its Access apps. Instantiated
# once per tenant by the root so each gets an isolated connector + credential.

# Tunnel shared secret (we mint it so we can build the connector run-token).
resource "random_bytes" "tunnel_secret" {
  length = 32
}

resource "cloudflare_zero_trust_tunnel_cloudflared" "this" {
  account_id    = var.account_id
  name          = var.tunnel_name
  tunnel_secret = random_bytes.tunnel_secret.base64
  config_src    = "cloudflare" # config managed remotely, by the resource below
}

# Ingress: this tenant's hostnames -> in-cluster Traefik, with a 404 catch-all so
# the tunnel can never be used as an open proxy into the LAN.
resource "cloudflare_zero_trust_tunnel_cloudflared_config" "this" {
  account_id = var.account_id
  tunnel_id  = cloudflare_zero_trust_tunnel_cloudflared.this.id

  # New administrative hostnames must have their Access application and policy
  # before the connector accepts them. DNS alone is not the publication boundary:
  # an existing wildcard or cached record can already reach this tunnel.
  depends_on = [cloudflare_zero_trust_access_application.app]

  config = {
    ingress = concat(
      [for fqdn in sort(keys(var.services)) : {
        hostname = fqdn
        service  = var.origin
        origin_request = {
          origin_server_name = var.origin_server_name
        }
      }],
      [{ service = "http_status:404" }],
    )
  }
}

# Public DNS in this tenant's zone: <fqdn> CNAME -> <tunnel>.cfargotunnel.com.
resource "cloudflare_dns_record" "tunnel" {
  for_each = var.services

  # Keep public DNS behind the same Access-first ordering as tunnel ingress.
  depends_on = [cloudflare_zero_trust_access_application.app]

  zone_id = var.zone_id
  name    = each.key
  type    = "CNAME"
  content = "${cloudflare_zero_trust_tunnel_cloudflared.this.id}.cfargotunnel.com"
  proxied = true
  ttl     = 1
  comment = "${var.tunnel_name} tunnel — managed by tofu/cloudflare"
}

# Allow-policy per service: GitHub-authenticated AND on the email allowlist.
resource "cloudflare_zero_trust_access_policy" "allow" {
  for_each = var.services

  account_id = var.account_id
  name       = "allow-${each.key}"
  decision   = "allow"

  include = [
    for email in each.value.allowed_emails : { email = { email = email } }
  ]
}

# Access application per published hostname, gated by its policy.
resource "cloudflare_zero_trust_access_application" "app" {
  for_each = var.services

  account_id                = var.account_id
  name                      = each.key
  type                      = "self_hosted"
  domain                    = each.key
  session_duration          = var.session_duration
  allowed_idps              = [var.idp_id]
  auto_redirect_to_identity = true
  app_launcher_visible      = true

  policies = [{
    id         = cloudflare_zero_trust_access_policy.allow[each.key].id
    precedence = 1
  }]
}

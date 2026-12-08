output "tunnel_token" {
  description = "Connector run-token (env TUNNEL_TOKEN) for this tenant's cloudflared."
  sensitive   = true
  value = base64encode(jsonencode({
    a = var.account_id
    t = cloudflare_zero_trust_tunnel_cloudflared.this.id
    s = random_bytes.tunnel_secret.base64
  }))
}

output "tunnel_id" {
  description = "Tunnel UUID (DNS target <id>.cfargotunnel.com)."
  value       = cloudflare_zero_trust_tunnel_cloudflared.this.id
}

output "hostnames" {
  description = "FQDNs fronted by this tenant's tunnel."
  value       = sort(keys(var.services))
}

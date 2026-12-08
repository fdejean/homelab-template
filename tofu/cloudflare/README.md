# Cloudflare tunnels and Access

This root manages one tunnel and credential per tenant within a Cloudflare account. It creates proxied DNS records and a per-host Access application and allowlist. Access is created before tunnel routes and DNS. Unmatched requests get HTTP 404. HTTPS origins require valid TLS; set `origin_server_name` when the hostname on the origin certificate differs from the connection address.

Use a private backend with encryption and access controls. Terraform state contains tunnel secrets and any managed OAuth credential. Set `CLOUDFLARE_API_TOKEN` through your local secret manager and supply the account ID, identity provider ID and tenant map in the private instance. For a new GitHub IdP, enable `manage_github_idp` and inject `github_oauth` through a secret manager. Existing IdPs can be selected with `existing_idp_id`. Supply your own callback URL from Cloudflare Access when registering the OAuth application.

```hcl
# Example shape for your private tfvars
tenants = {
  "example-tenant" = {
    zone_id = "your-zone-id"
    origin  = "http://ingress.example.invalid"
    services = {
      "portal.example.org" = { allowed_emails = ["operator@example.org"] }
    }
  }
}
```

Run `tofu init`, `tofu validate` and `tofu plan`. Pass the matching sensitive `connector_tokens` value to the private connector as `TUNNEL_TOKEN`. Each additional account needs a separate root or provider configuration. Keep the real hostname list and encrypted connector credentials in the private instance.

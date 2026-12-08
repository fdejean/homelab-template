# Optional cloud workers

This root prepares a short-lived, single-use tailnet join key and an hourly OVH Public Cloud instance for each entry in `workers`. The empty map creates zero workers. Cloud-init registers an ephemeral node tagged `tag:cloud` and joins K3s over `tailscale0`. The node has the Kubernetes label `homelab.io/power=cloud` for workload placement.

Use an OVH project with a cloud-init-capable Linux image, a registered SSH public key, a public network, and inbound filtering appropriate to that network. The image needs curl and the ability to install Tailscale, systemd and K3s. Configure the provider with `OVH_ENDPOINT`, `OVH_APPLICATION_KEY`, `OVH_APPLICATION_SECRET`, and `OVH_CONSUMER_KEY`. Supply `TAILSCALE_TAILNET`, `TAILSCALE_OAUTH_CLIENT_ID` and `TAILSCALE_OAUTH_CLIENT_SECRET` privately. Grant the client authority to generate device keys for `tag:cloud`.

Provide `k3s_version`, the matching `server_url` over the overlay, and a secure-format K3s **agent** token from your secret manager. The control plane and other nodes must route the cluster traffic over the overlay. Confirm K3s API certificate names and firewall rules before enabling a worker.

```hcl
# Example shape for your private tfvars
workers = {
  "worker-a" = {
    project_id   = "your-project-id"
    region       = "your-region"
    image_id     = "your-image-id"
    flavor_id    = "your-flavor-id"
    ssh_key_name = "your-registered-key"
  }
}
```

Review `tofu plan` before applying. OVH instance user data and OpenTofu state contain bootstrapping credentials. Restrict access to state, the OVH project, and cloud-init's guest logs and instance data. When retiring a worker, drain workloads before removing its map entry, then remove the stale Kubernetes Node. Instance creation and removal affect provider billing.

Instance user data is a creation-time field. Changes to the join token, K3s version or cloud-init can plan instance replacement. For a worker rebuild, provision a new worker name or replace both its single-use tailnet key and instance together so the new guest receives a fresh key.

# Workload patterns

The synthetic example serves the text of the `welcome` ConfigMap using BusyBox. It runs as a non-root user on a read-only filesystem and provides an internal ClusterIP service. Its network policy allows ingress from pods in the same namespace and denies egress. Enforce these policies with a compatible CNI. Render the example with `kubectl kustomize kubernetes/apps`. After deployment, use `kubectl -n homelab-demo port-forward service/example-web 8080:80` and visit `http://localhost:8080`.

Your private deployment repository owns your workload names, container images, integrations, secrets and hostnames. Use this sample as a base for a new private app. Add the components you need to the **private** Kustomization that includes the app. The patches target the example Deployment and namespace by name, so update them when renaming the sample.

```yaml
# Example addition to kubernetes/apps/kustomization.yaml in your private copy
components:
  - components/local-storage
  - components/secret
```

| Component | What it adds | What the deployment supplies |
| --- | --- | --- |
| `local-storage` | A single-writer PVC at `/data` plus `Recreate` rollouts, suitable for a file-backed database | The K3s `local-path` StorageClass, backups and, when nodes can sleep, a private node selector for a persistent node |
| `shared-storage` | A shared ReadWriteMany claim at `/shared` | An RWX StorageClass named `nfs` or a patch selecting your class. Use it for shared files. Keep SQLite on node-local or supported block storage. |
| `secret` | A read-only mount at `/run/secrets/workload` | A Secret named `workload-runtime` in the app namespace, created by your private SOPS or external secret workflow. Each Secret key becomes a filename. |
| `on-demand` | A TLS Ingress, Traefik middleware for Sablier, and a narrow ingress allowance | Traefik with the Sablier plugin and controller, the correct controller service and pod selector, your hostname, and a matching certificate. Enable Traefik's `providers.kubernetesIngress.allowEmptyServices` to route the first request to a scaled-down service. Flux leaves the replica count to the on-demand controller. |
| `public-egress` | DNS to cluster DNS and HTTP(S) over IPv4, excluding private, loopback, link-local, shared and multicast ranges | Confirm your CNI's DNS labels and IP translation behavior. Add private site exclusions if any cluster or site addresses use public ranges. |
| `namespace-reader` | A dedicated token and a namespace Role for read-only workload status and events | A private CNI policy permitting that pod to reach your Kubernetes API. The default egress policy blocks the API. |

The sample HTTP server needs only its ConfigMap. Configure your own container to consume the mounted data and secrets. Storage examples create new claims. When adapting an existing workload, retain the claim names and review retention and backups before changing its Flux resource set.

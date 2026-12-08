# Kubernetes infrastructure

Flux installs controllers first, waits for the Helm releases, then applies their configuration and finally reconciles apps. The default installs cert-manager v1.21.3 and a namespaced self-signed test issuer in `cert-manager`. The issuer can be used to exercise certificate reconciliation without a DNS provider or a public certificate request. Use a supported Kubernetes version for this profile, including K3s 1.33–1.36. [cert-manager compatibility](https://cert-manager.io/docs/releases/)

## Choose the cluster's profiles

In your deployment repository, uncomment each desired resource in [controllers/kustomization.yaml](controllers/kustomization.yaml) and its companion entries in [configs/kustomization.yaml](configs/kustomization.yaml). Prepare any private inputs in the same change or provision them first. If using Flux decryption, add encrypted inputs to the **controllers** layer so the Helm releases can access them while Flux waits. [SOPS setup](../../secrets/)

| Profile | What to configure in the deployment repo |
| --- | --- |
| [Traefik](controllers/traefik.yaml) | Enable on clusters without an ingress controller, including the supplied Ansible configuration. For an existing K3s cluster with packaged Traefik, continue using that installation. The template chart listens through a ClusterIP and serves ingresses selecting `ingressClassName: traefik`. For LAN ingress, choose a load balancer in the deployment repo and set `service.spec.type` accordingly. |
| [DNS certificates](configs/dns-issuer.yaml) | Set the ACME contact email and DNS zone. Supply a `cloudflare-dns` Secret with an `api-token` key in `cert-manager`, scoped to the selected zone. Enable the staging issuer to test challenges. For trusted certificates, add a production issuer with its own account key and the production ACME directory. Set the issuer and DNS names in the optional [wildcard Certificate and TLSStore](configs/wildcard.yaml). Deploy both into the namespace of your Traefik installation. |
| [NFS storage](controllers/nfs.yaml) | Set the NFS server and export. Nodes that mount volumes need an NFS client and access to the export. The resulting `nfs` StorageClass supports shared storage with a Retain reclaim policy. K3s keeps its local-path class for workloads requiring local disks. |
| [Monitoring](controllers/monitoring.yaml) | Prometheus, Alertmanager and Grafana request 20 GiB, 2 GiB and 5 GiB of `local-path` storage respectively. Adjust capacity and the storage class for your nodes. Enable [dashboard](configs/dashboard/) to import the cluster, temperature, storage and power panels into Grafana. The power panels use the optional Tasmota exporter. |
| [Tailscale](controllers/tailscale.yaml) | Supply an `operator-oauth` Secret in `tailscale` containing `client_id` and `client_secret`. Set the operator and proxy tag ownership in your tailnet. The operator starts with its Kubernetes API server proxy off. Kernel-mode proxy pods require extra capabilities, so review the namespace's baseline policy before adding such proxies. [Tailscale operator installation](https://tailscale.com/kb/1236/kubernetes-operator) |
| [Cloudflare Tunnel](controllers/cloudflared.yaml) | Create a remotely managed tunnel and supply its token in the `cloudflared` namespace as Secret `tunnel-credentials`, key `token`. Configure each hostname, route and access policy in your private Cloudflare configuration. The connector can reach IPv4 tunnel endpoints on 7844, cluster DNS and Traefik pods in `traefik` or `kube-system` on 8000/8443. Adapt that policy if your CNI, resolver or ingress target differs. Enable [tunnel-monitor.yaml](configs/tunnel-monitor.yaml) once monitoring is installed. |
| [Sablier](controllers/sablier.yaml) | Deploy the Kubernetes workload scaler. By default the API accepts requests from the ingress-controller namespaces. Configure the middleware and opt in each workload as described below. |
| [GitHub Actions runners](controllers/runners.yaml) | Register an ephemeral Linux scale set with the GitHub repository or organization you choose. Supply the two external inputs described below. |

To preview the manifests you selected before committing, run these commands from the repository root.

```sh
kubectl kustomize kubernetes/infrastructure/controllers
kubectl kustomize kubernetes/infrastructure/configs
```

## Monitoring and alerts

The profile disables unexposed K3s component scrape jobs. The node exporter collects host filesystem and process metrics on each Linux node and listens on the pod network. The chart's node exporter needs host mounts and host PID access. The cluster network plugin must implement NetworkPolicy for the included ingress restrictions to take effect.

Prometheus keeps ten days of metrics with an 18 GB size limit. The Helm install and upgrade skip workload readiness waits so a deliberately sleeping node cannot block every GitOps layer on the node-exporter DaemonSet. Use `flux get helmreleases -n monitoring` and pod status to check the rollout.

For a mixed-power cluster, label the nodes that stay online and set the individual node selectors for Prometheus, Alertmanager, Grafana, kube-state-metrics, the Prometheus operator, Traefik, cert-manager (including its webhook and CA injector), and Sablier. Apply the selectors before provisioning local-path PVCs so the volumes bind to the intended node. The template schedules on any eligible node until your deployment supplies these labels.

The power-aware rules use `homelab.io/power=wol` on nodes that may sleep, plus `homelab.io/wake-via` for the host that wakes them. They distinguish ordinary sleep from a week-long outage, account for unreachable nodes in pod/DaemonSet/target alerts, and inhibit the node alerts for planned sleep. To monitor hypervisors, add your node exporter endpoints under `prometheus.prometheusSpec.additionalScrapeConfigs` with `job_name: proxmox-hosts` and set each `hypervisor` target label to its corresponding `homelab.io/wake-via` value. The default receiver keeps alerts local. To notify through Telegram, set your chat ID in the [Telegram component](controllers/components/telegram-alerts/), create the Secret `alertmanager-telegram` in `monitoring` with the bot credential under `token`, and enable the component alongside monitoring. It groups related events, suppresses routine sleep notifications and sends resolved alerts.

Grafana generates its initial admin credentials inside the cluster. Retrieve them from Secret `kube-prometheus-stack-grafana` in `monitoring`. Access its ClusterIP service locally with a port-forward using your chosen kubeconfig context.

```sh
kubectl --context="${LAB_CONTEXT:?set LAB_CONTEXT}" -n monitoring port-forward svc/kube-prometheus-stack-grafana 3000:80
```

## Start workloads on demand

Enable the [Traefik plugin component](controllers/components/traefik-sablier/) in the controllers kustomization together with the Traefik and Sablier profiles. It registers the plugin with Traefik and keeps routes available while their services have zero endpoints. Attach the [on-demand workload component](../apps/components/on-demand/) to a workload in the deployment repository. The scaler listens at `http://sablier-sablier.sablier.svc:10000`.

For packaged Traefik, set the component's plugin and provider values in the configuration that owns the ingress controller. The pinned plugin targets Traefik v3.8. Choose a compatible plugin release if the packaged controller runs an older version. [Kubernetes provider](https://sablierapp.dev/providers/kubernetes/) · [Traefik plugin](https://github.com/sablierapp/sablier-traefik-plugin)

## GitHub Actions runners

Create a ConfigMap named `runner-settings` in `arc-runners` with a `github-url` entry pointing to the repository or organization. Create a Secret named `runner-auth` in the same namespace. The chart accepts GitHub App credentials using keys `github_app_id`, `github_app_installation_id` and `github_app_private_key`, or a scoped token under `github_token`. Keep its credentials in the deployment's secret store. [ARC authentication](https://docs.github.com/en/actions/how-tos/manage-runners/use-actions-runner-controller/authenticate-to-the-api)

The controller runs in `arc-systems`. Choose your queues by uncommenting the release files in the controllers kustomization. Each scale set starts with zero runners. The `runs-on` value in the workflow selects its queue. [Upstream runner image](https://github.com/actions/runner/pkgs/container/actions-runner) · [ARC scale-set options](https://docs.github.com/en/actions/how-tos/manage-runners/use-actions-runner-controller/deploy-runner-scale-sets)

| Workflow `runs-on` | Profile | Scheduling and job support |
| --- | --- | --- |
| `runner-linux` | [runners.yaml](controllers/runners.yaml) | Up to two shell or JavaScript jobs on Linux workers. For an ARM light lane, set `spec.values.template.spec.nodeSelector` to `{kubernetes.io/arch: arm64}`. |
| `runner-amd64` | [runners-amd64.yaml](controllers/runners-amd64.yaml) with `runners.yaml` | One unprivileged shell or JavaScript job on an amd64 node. Reuses the basic lane's credentials and configuration in `arc-runners`. |
| `runner-docker` | [runners-docker.yaml](controllers/runners-docker.yaml) with `runners.yaml` | One Docker-capable job on a dedicated worker. ARC starts a privileged Docker sidecar, shares its Unix socket with the job container and uses ephemeral workspace storage. |

To enable the Docker queue, supply the `trusted-runner-settings` ConfigMap and a **separate** `trusted-runner-auth` Secret in `arc-docker`, with the same key names as the basic lane above. Use a GitHub App installation restricted to a trusted private workflow repository and set `github-url` to that repository. A privileged Docker job has root-equivalent access to its worker. Reserve disposable workers for it, label those workers `homelab.io/ci=docker`, and taint them `homelab.io/ci=docker:NoSchedule` to keep ordinary pods off newly provisioned CI nodes. The lane excludes control-plane and etcd nodes. Until a matching worker is ready, its jobs stay queued or pending. Limit who can submit workflows and who can create pods in this namespace.

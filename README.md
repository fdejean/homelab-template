# Homelab template

This repository describes a power-aware homelab built on Proxmox, Debian, K3s and Flux. An always-on control plane runs the controllers. Extra workers can boot over the network or wake when demand grows. The example workload is a synthetic HTTP service. See the [architecture and recovery notes](docs/architecture.md) for topology, placement and backup decisions.

## What you can reproduce

| Layer | Implementation |
| --- | --- |
| Compute and hosts | [Proxmox VM fleet](tofu/proxmox/) with cloud-init, [Ansible](ansible/) for host configuration, a single-server embedded-etcd K3s cluster, worker joins, NAS, Pi netboot, Docker and host monitoring |
| Storage and power | [ZFS/NFS and snapshot setup](ansible/), K3s local-path for node-local volumes, [optional worker wake, sleep and energy metering](modules/power/) |
| Private networking | [Tailscale policy and subnet approvals](tofu/tailscale/), [Cloudflare tunnels, per-site DNS and Access policies](tofu/cloudflare/), [optional OVH capacity](tofu/ovh/) |
| Cluster services | [Flux controllers and configuration](kubernetes/infrastructure/), cert-manager, Traefik, NFS provisioning, monitoring, dashboards, workload scaling, mesh/tunnel connectors and CI runner sets |
| Delivery | [SOPS and age](secrets/), [multi-architecture CI runner image](modules/runner-image/), [workload building blocks](kubernetes/apps/) and a [second private Flux source](examples/private-workloads/) |

## Deployment order

1. Create a **private** repository with **Use this template**. Put the real inventory, hostnames and integration settings there. A separate private workload source can hold everything that identifies your applications, including registry paths, DNS names, routes, custom dashboards and alert receivers.
2. For new machines, prepare the cloud-init template on each hypervisor, provision guests with OpenTofu, then run the Ansible plays for the NAS, workers and control plane as applicable. A cluster with functioning Kubernetes can start at the Flux step. The included Ansible configuration leaves Traefik to Flux.
3. Choose the profiles in the [cluster services guide](kubernetes/infrastructure/). The default bootstraps cert-manager, a local test issuer and the sample service. Components that need a specific storage backend, cloud account, credential or power controller are opt-in. Choose the appropriate ingress setup for the cluster.
4. Bootstrap Flux in the deployment repository using the commands below. For credentials and real workloads, configure [decryption](secrets/) and the [private workload source](examples/private-workloads/).

## Preview locally

The optional mise tool configuration pins the CLI versions for the examples. From the repository root, render the sample with `kubectl kustomize kubernetes/apps`. Run `make check` to render the Flux stages and check OpenTofu formatting and Ansible syntax. The [Ansible setup](ansible/README.md) lists its required collections.

## Start a private lab

Select a new cluster and set `LAB_CONTEXT`, `LAB_OWNER` and `LAB_REPO` to the kubeconfig context, GitHub account and private repository name. The example uses a personal account and a `main` branch. For an organization, omit `--personal`. Bootstrap installs controllers in the selected cluster and commits the generated manifests under `clusters/home/flux-system/`. The token prompt supports a one-time bootstrap using a read-only deploy key for ongoing reconciliation. [Flux bootstrap permissions](https://fluxcd.io/flux/installation/bootstrap/github/)

```sh
kubectl --context="${LAB_CONTEXT:?set LAB_CONTEXT}" get nodes
flux check --pre --context="$LAB_CONTEXT"
flux bootstrap github --personal --token-auth=false \
  --context="${LAB_CONTEXT:?set LAB_CONTEXT}" --owner="${LAB_OWNER:?set LAB_OWNER}" \
  --repository="${LAB_REPO:?set LAB_REPO}" --branch=main --path=clusters/home
```

Check the four Flux Kustomizations and the example ConfigMap.

```sh
flux get kustomizations --context="${LAB_CONTEXT:?set LAB_CONTEXT}"
kubectl --context="$LAB_CONTEXT" -n homelab-demo get configmap welcome -o jsonpath='{.data.message}{"\n"}'
```

The `flux-system`, `infra-controllers`, `infra-configs` and `apps` Kustomizations should report `Ready=True`. The ConfigMap should print `Hello from Flux`.

## Use it with an existing lab

Keep the current Flux bootstrap and its private deployment repository. Adopt a component at a time through the lab's normal review process. For example, use a Git source for the VM module from a private deployment with read access. Replace `OWNER`, `REPO`, and `COMMIT_SHA` below with the template coordinates and the reviewed commit. Use the module's inputs from its [usage example](tofu/modules/vm/README.md).

```hcl
source = "git::https://github.com/OWNER/REPO.git//tofu/modules/vm?ref=COMMIT_SHA"
```

To upgrade, change the pinned revision and review the OpenTofu plan. For VMs already managed by OpenTofu, first check how existing resource addresses map to the module. A plan that proposes replacing a running VM needs investigation. A repository generated with **Use this template** starts its own history, so later template releases are explicit upgrades.

Keep node inventory, addresses, domain and tunnel mappings, and per-site SOPS ciphertext in the private deployment repository. Store credentials, age private keys, kubeconfigs, and OpenTofu state in appropriate private storage outside Git. When adding a reusable component here, write a fresh example with dummy inputs. Before publishing, review the outgoing files for site details and run [Gitleaks](https://github.com/gitleaks/gitleaks) on both the working tree and the committed history.

```sh
gitleaks dir --redact .
gitleaks git --redact --log-opts="--all" .
```

## License

[MIT](LICENSE)

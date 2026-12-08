# Homelab template

Start a GitOps repository for an existing Kubernetes cluster, including K3s. Flux reconciles a demo namespace and a ConfigMap from Git. You can try the layout without a registry account, a DNS zone, or a public endpoint. For labs that run on Proxmox, an optional [OpenTofu VM module](tofu/modules/vm/) clones a cloud-init template.

## Preview locally

From the repository root, render the example with `kubectl`. This works offline.

```sh
kubectl kustomize kubernetes/apps
```

The output contains a Namespace named `homelab-demo` and a ConfigMap named `welcome`. Change `data.message` in `kubernetes/apps/demo.yaml` and render it again to see what Flux would reconcile.

## Start a private lab

1. On GitHub, choose **Use this template → Create a new repository → Private**. Save site-specific configuration in that repository. A regular fork of a public repository is public. [GitHub template workflow](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-repository-from-a-template) · [Fork visibility](https://docs.github.com/en/pull-requests/reference/forks)
2. For a new cluster, install the Flux CLI and set `LAB_CONTEXT`, `LAB_OWNER`, and `LAB_REPO` to your kubeconfig context, GitHub account, and new private repository name. The commands below assume a personal GitHub account and a `main` branch. For an organization, omit `--personal`.
3. Confirm the target cluster. Bootstrap installs the Flux controllers on that cluster and commits their manifests under `clusters/home/flux-system/` in the selected repository. Use the bootstrap token prompt or your local secret manager. The controllers use a read-only SSH deploy key. [Flux bootstrap prerequisites and token permissions](https://fluxcd.io/flux/installation/bootstrap/github/)

```sh
kubectl --context="${LAB_CONTEXT:?set LAB_CONTEXT}" get nodes
flux check --pre --context="$LAB_CONTEXT"
flux bootstrap github --personal --token-auth=false \
  --context="${LAB_CONTEXT:?set LAB_CONTEXT}" --owner="${LAB_OWNER:?set LAB_OWNER}" \
  --repository="${LAB_REPO:?set LAB_REPO}" --branch=main --path=clusters/home
```

4. Check that Flux has reconciled the example.

```sh
flux get kustomizations --context="${LAB_CONTEXT:?set LAB_CONTEXT}"
kubectl --context="$LAB_CONTEXT" -n homelab-demo get configmap welcome -o jsonpath='{.data.message}{"\n"}'
```

Both Flux Kustomizations (`flux-system` and `apps`) should report `Ready=True`. The ConfigMap should print `Hello from Flux`.

## Use it with an existing lab

Keep the current Flux bootstrap and its private deployment repository. Adopt a component at a time through the lab's normal review process. For example, use a Git source for the VM module once the template is published. Replace `OWNER`, `REPO`, and `COMMIT_SHA` below with the template coordinates and the reviewed commit. Use the module's inputs from its [usage example](tofu/modules/vm/README.md).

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

# Private workload source

A private deployment can point Flux at a second private repository for workload manifests. This keeps application names, image references, routes, alerts and encrypted settings with their owners.

Use a repository containing a Kustomization at `kubernetes/apps/`, or change the path in `workloads.yaml`. Set the URL and branch in `source.yaml` in the private deployment. Give Flux a repository-scoped, read-only deploy key in `flux-system/private-workloads-read`. Configure the private repository's recipient and install the cluster key using the [SOPS guide](../../secrets/README.md). Omit the decryption block for a source containing only plaintext configuration.

Once the credentials exist, add `../../examples/private-workloads` to the resources in the private deployment's `clusters/home/kustomization.yaml`. The example is independent of the synthetic workload examples and targets a separate repository. If an existing Flux Kustomization already owns the same objects, transfer reconciliation ownership before pointing the new source at them.

[Flux GitRepository SSH authentication](https://fluxcd.io/flux/components/source/gitrepositories/#ssh-authentication)

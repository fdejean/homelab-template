# SOPS and age

Configure this in each private deployment repository that needs secrets. The public age recipient belongs in its creation rules. Keep the private key outside Git and preserve a backup for cluster recovery.

1. Generate a new key in a private directory outside the checkout. Use a unique key path for this cluster. The pinned age version uses the classic X25519 format with this flag, which is compatible with the pinned SOPS version. Copy the public recipient printed by the second command.

   ```sh
   umask 077
   export SOPS_AGE_KEY_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/sops/age/lab.agekey"
   mkdir -p "$(dirname "$SOPS_AGE_KEY_FILE")"
   age-keygen -pq=false -o "$SOPS_AGE_KEY_FILE"
   age-keygen -y "$SOPS_AGE_KEY_FILE"
   ```

2. From the repository root, copy `secrets/.sops.yaml.example` to `.sops.yaml` and replace both recipient placeholders. In a separate workload repository, keep the same rules or adapt the path regex to its layout. The Kubernetes rule encrypts `data` and `stringData` while preserving the object metadata that Kustomize needs.

3. After Flux bootstrap, install the key in the intended cluster. Flux reads keys ending in `.agekey` from this Secret.

   ```sh
   kubectl --context="${LAB_CONTEXT:?set LAB_CONTEXT}" -n flux-system create secret generic sops-age \
     --from-file=cluster.agekey="$SOPS_AGE_KEY_FILE"
   ```

4. In `clusters/home/kustomization.yaml`, add the component below. It enables decryption for the three deployment stages.

   ```yaml
   components:
     - ../../secrets/flux
   ```

5. Create a Kubernetes Secret with your editor using `sops kubernetes/apps/settings.sops.yaml`. Set the namespace, name and stringData fields in the editor. SOPS saves the encrypted document. Add the file to the owning Kustomization only after checking its encryption metadata with `sops filestatus kubernetes/apps/settings.sops.yaml`. Commit the encrypted file in the private repository.

[Flux SOPS guide](https://fluxcd.io/flux/guides/mozilla-sops/)

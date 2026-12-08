# On-demand workers and power metrics

Both directories are optional Kustomize bases. An always-on node labelled `homelab.io/power=always_on` runs the controller and meter. Add the paths you select to the private deployment's infrastructure controllers, or create separate Flux Kustomizations pointing at those paths.

## Wake controller

`wake-controller/` monitors pending pods and designated workers. A pending, unschedulable pod can trigger Wake-on-LAN for a dedicated Proxmox host. A worker VM with Proxmox autostart returns with the host. The PoE driver can switch a stateless network-booted worker via a Home Assistant switch entity. Set `POE_ENABLED=true`, `POE_DRIVER=ha`, the API URL and a port-to-entity map for that driver.

The default node map is empty and `DRY_RUN=true`. In the private copy, edit the generated ConfigMap literals or use a Kustomize overlay. A WoL entry has the following shape. Supply the MAC of the dedicated host, the broadcast address of its network segment, and the Proxmox node and API endpoint.

```json
{"worker-a":{"mechanism":"wol","mac":"02:00:00:00:00:01","broadcast":"192.0.2.255","pve_node":"compute-a","pve_endpoint":"https://compute-a.example.invalid:8006"}}
```

Use only dedicated worker hosts: a Proxmox shutdown powers off every guest on that host. Leave the router, storage, and control-plane hosts outside the map. The controller uses host networking for L2 broadcast. Mount your private CA where needed. Keep tokens in the optional `power-system/wake-controller-credentials` Secret. The Proxmox credential is `PROXMOX_API_TOKEN` with `Sys.PowerMgmt` scoped to the chosen host. The PoE driver uses `POE_HA_TOKEN` and `POE_HA_ENTITIES` (JSON keyed by port). Review the dry-run logs and enable writes only after checking the private mapping.

The default Deployment loads the Kubernetes Python client into an ephemeral volume at startup. To bake it into an image, build the included Dockerfile in your own registry, set its image reference in the private Deployment and remove the container command and args so its entrypoint runs.

Idle workers are cordoned and checked again for active workloads before shutdown. A blocked eviction or a new pod defers sleep. The controller marks its own cordons for recovery when a worker returns. The optional `ALERTMANAGER_URL` enables node-scoped silences during sleep.

## Power meter

`meter/` publishes Tasmota energy readings to Prometheus using its ServiceMonitor. Enable the monitoring profile first and create ConfigMap `monitoring/meter-settings` with a `base-url` key holding your meter's origin. The collector requests the device's `Status 8` endpoint. The node running it needs a route to the meter.

Render either base locally with `kubectl kustomize modules/power/wake-controller` or `kubectl kustomize modules/power/meter`.

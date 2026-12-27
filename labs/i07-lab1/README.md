# i07-lab1 · The node doctor

Write a tool that looks at a Node and its heartbeat and names the most likely problem. Then hand a kubelet a Pod of
your own, without asking the API server.

```sh
pixi run start i07-lab1
# edit work/i07-lab1/doctor.py and work/i07-lab1/hello.yaml
pixi run grade i07-lab1
```

Use only the standard library. To see real input:

```sh
kubectl get node internals-worker -o json
kubectl -n kube-node-lease get lease internals-worker -o json
```

## Specification: `doctor.py`

### `lease_age(lease, now)`

Return the seconds since `spec.renewTime` as a float. `now` is a `datetime` with a time zone. Kubernetes writes the
time like `2026-12-26T23:12:11.109799Z`.

### `diagnose(node, lease, now)`

Return the **first** match from this table. The order matters: old conditions mean nothing once the kubelet is silent.

| Return | When |
| --- | --- |
| `"kubelet silent"` | There's no Lease (`None`), the Lease is older than its `spec.leaseDurationSeconds`, or the `Ready` condition is missing or `Unknown` |
| `"runtime down"` | `Ready` is `False` and its message contains `container runtime is down` or `PLEG is not healthy` |
| `"network not ready"` | `Ready` is `False` and its message contains `NetworkPluginNotReady` or `cni plugin not initialized` |
| `"not ready: MESSAGE"` | `Ready` is `False` for any other reason, with the condition's message |
| `"pressure: TYPES"` | `MemoryPressure`, `DiskPressure`, or `PIDPressure` is `True`. List them in alphabetical order, joined by a comma and a space |
| `"cordoned"` | `spec.unschedulable` is true |
| `"healthy"` | Nothing else applies |

PLEG is the part of the kubelet that asks the runtime for container changes. Its complaint means the runtime is too
slow, or gone.

## Specification: `hello.yaml`

One Pod manifest: name `doctor-visit`, label `app: doctor-visit`, and one container called `web` that runs
`nginx:1.27-alpine`, with CPU and memory requests **and** limits. Leave out `metadata.namespace` or use `default`.
Leave out `nodeName`: the file's place decides the node.

Put it on the worker:

```sh
docker cp work/i07-lab1/hello.yaml internals-worker:/etc/kubernetes/manifests/doctor-visit.yaml
```

## Live check (optional)

`pixi run grade-live i07-lab1` asks your doctor about both nodes, which should be healthy, and looks for the mirror Pod
`doctor-visit-internals-worker`. Remove the file from the worker afterwards.

## Done when

`pixi run grade i07-lab1` passes, and your doctor names the right problem after you stop the kubelet and after you stop
containerd.

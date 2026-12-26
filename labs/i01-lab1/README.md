# i01-lab1 · Take a census of your cluster

Write a small tool that turns raw command output into a map of the cluster, and record what you saw in the module's
four experiments.

```sh
pixi run start i01-lab1
# edit work/i01-lab1/census.py and work/i01-lab1/answers.toml
pixi run grade i01-lab1
```

Use only the standard library. To see the input for yourself:

```sh
docker exec internals-control-plane ss -tlnp
kubectl get pods -A -o json
```

## Specification: `census.py`

### `listeners(ss_text)`

Parse the output of `ss -tlnp`, with or without its header line. Return a list of dicts, sorted by port and then
address, with no duplicates:

```python
{"process": "kube-apiserver", "address": "0.0.0.0", "port": 6443, "local": False}
```

| Rule | Why |
| --- | --- |
| The address and port come from the *local* address column | The other address column is the remote side |
| Skip lines with no `users:((...))` part | Docker's own DNS helper shows up without a process name |
| IPv6 addresses look like `[::1]:2379` and `*:6443`. Return `::1` and `*` | Some clusters listen on IPv6 |
| `local` is `True` for addresses starting with `127.` and for `::1` | Only programs on that node can connect |

### `exposed(entries)`

Given the result of `listeners`, return a **sorted** list of the unique ports that aren't local.

### `keeper(pod)`

Given one Pod as a dict from `kubectl get pods -o json`, return what keeps it alive:

| Return | When its first `metadata.ownerReferences` entry has kind |
| --- | --- |
| `"kubelet"` | `Node`: it's a static Pod |
| `"daemonset"` | `DaemonSet` |
| `"replicaset"` | `ReplicaSet` |
| `"nothing"` | There are no owner references |

For any other kind, return that kind in lowercase, such as `"job"`.

### `census(pods)`

Given a list of Pods, return a dict from each keeper to a **sorted** list of `namespace/name`.

## Specification: `answers.toml`

Run the module's four experiments, then answer from what you observed. The file explains each key.

## Live check (optional)

In a terminal where you've loaded `internals.env`, run `pixi run grade-live i01-lab1`. It gives your `census()` the
Pods of your real cluster and checks that it finds the four control-plane Pods.

## Done when

`pixi run grade i01-lab1` passes, and all four components you stopped are running again.

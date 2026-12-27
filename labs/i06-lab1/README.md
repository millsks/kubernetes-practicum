# i06-lab1 · Write a scheduler

Write the decisions of `tiny-scheduler`. The provided `runner.py` finds Pods that ask for it by name, calls your
`choose`, and sends the binding.

```sh
pixi run start i06-lab1
# edit work/i06-lab1/scheduler.py
pixi run grade i06-lab1
```

You may use the standard library and `kubelab`, whose `parse_cpu` and `parse_memory` read quantities. Objects look
exactly as `kubectl get -o json` prints them, so any optional field may be missing.

## Specification: `scheduler.py`

### `requested(pod)`

Return `(cpu, memory)`: the sum of `resources.requests` over `spec.containers`, as CPUs and bytes. A missing request
counts as 0.

### `used(node_name, pods)`

Return `(cpu, memory)` summed over the Pods whose `spec.nodeName` is that node. Skip Pods whose `status.phase` is
`Succeeded` or `Failed`: they've finished.

### `reasons(pod, node, pods)`

Return the list of reasons this node can't run the Pod, in this order. An empty list means that it can.

| Reason | When |
| --- | --- |
| `"cordoned"` | `spec.unschedulable` is true |
| `"taint"` | Any taint with effect `NoSchedule` or `NoExecute` isn't tolerated. Use the matching rules from exercise `i06-e1` |
| `"selector"` | A `spec.nodeSelector` entry isn't among the node's labels |
| `"cpu"` | The request is more than what's left of `status.allocatable.cpu` |
| `"memory"` | The same for memory |

### `score(pod, node, pods)`

Return a number from 0 to 100: imagine the Pod placed there, calculate the free share of CPU and the free share of
memory, and return the average of the two, times 100. Emptier is better.

### `choose(pod, nodes, pods)`

Return the name of the possible node with the highest score. Break ties by name, alphabetically. Return `None` if no
node is possible.

## Try it

The Pod `other` from the module is still waiting for `tiny-scheduler`:

```sh
pixi run python work/i06-lab1/runner.py
```

## Live check (optional)

`pixi run grade-live i06-lab1` creates a Pod for `tiny-scheduler` in a throwaway namespace, runs your scheduler once,
and checks where it lands. It also creates a Pod that can't fit anywhere, which must stay unassigned.

## Done when

`pixi run grade i06-lab1` passes, and `other` is running.

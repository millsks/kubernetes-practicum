# i08-lab1 · Map the Pod network

Write a tool that reads a node's real routing table and explains how a packet gets from one Pod to another, or which
route is missing.

```sh
pixi run start i08-lab1
# edit work/i08-lab1/netmap.py
pixi run grade i08-lab1
```

Use only the standard library; `ipaddress` does the hard part. To see real input:

```sh
docker exec internals-worker ip route
```

## Specification: `netmap.py`

A **node** here is a small dict: `{"name": "w", "cidr": "10.244.1.0/24", "ip": "172.18.0.3"}`.

### `parse_routes(text)`

Parse `ip route` output into a list of dicts in the same order: `{"to": ..., "via": ..., "dev": ...}`.

| Line | `to` | `via` | `dev` |
| --- | --- | --- | --- |
| `default via 172.18.0.1 dev eth0` | `0.0.0.0/0` | `172.18.0.1` | `eth0` |
| `10.244.0.0/24 via 172.18.0.2 dev eth0` | `10.244.0.0/24` | `172.18.0.2` | `eth0` |
| `10.244.1.16 dev veth91bb0215 scope host` | `10.244.1.16/32` | `None` | `veth91bb0215` |

Skip blank lines. Ignore the words after `dev NAME`.

### `lookup(routes, ip)`

Return the parsed route with the longest matching prefix, or `None`.

### `path(src, dst, nodes)`

Return the list of steps from one Pod IP to another, given all nodes:

| Case | Result |
| --- | --- |
| The same IP | `["loopback"]` |
| Both on node `w` | `["veth on w", "veth on w"]` |
| From node `w` to node `c` | `["veth on w", "w to c", "veth on c"]` |

Raise `ValueError` when either IP isn't in any node's range.

### `missing_routes(node, nodes, routes)`

Given one node and its parsed routes, return the sorted names of the **other** nodes whose Pods it can't reach
properly: the route that `lookup` finds for the first usable address in that node's `cidr` must have that node's `ip`
as its `via`. A default route doesn't count, since it sends the packet the wrong way.

## Live check (optional)

`pixi run grade-live i08-lab1` places every Pod in your cluster on a node by its IP alone, and compares the result with
what the API server says.

## Done when

`pixi run grade i08-lab1` passes, and `missing_routes` spots the fault from the module's experiment 1.

# i09-lab1 · The Service tracer

Write a tool that reads the kernel's Service rules and shows where a connection can end up, with the true odds for
each Pod. Then use it to prove when the rules are out of date.

```sh
pixi run start i09-lab1
# edit work/i09-lab1/tracer.py
pixi run grade i09-lab1
```

Use only the standard library. To see real input, on the worker:

```sh
iptables-save -t nat
iptables-save
```

The first prints only the `nat` table. The second prints every table, including the `REJECT` rules for Services without
endpoints. Your functions must work with either.

## Specification: `tracer.py`

### `trace(rules, cluster_ip, port)`

Follow the TCP rules for one Service and return a dict from `"ip:port"` of each Pod to its share of new connections,
rounded to 3 places. Return `{}` when no rule leads to a Pod.

1. Find the `KUBE-SERVICES` rule with `-d <cluster_ip>/32`, `-p tcp`, and `--dport <port>` that jumps (`-j`) to a
   chain starting with `KUBE-SVC-`.
2. In that chain, go through the rules that jump to a chain starting with `KUBE-SEP-`, **in order**. A rule with
   `--probability P` takes the share P of what's left. A rule without one takes everything that's left.
3. In each `KUBE-SEP-` chain, the address is after `--to-destination`.

Comments in the rules are in double quotes and contain spaces. `shlex.split` handles them. Match the port exactly: 80
isn't 8080.

### `verdict(rules, cluster_ip, port, endpoints)`

`endpoints` is the list of `"ip:port"` from the EndpointSlices. Return the first match:

| Return | When |
| --- | --- |
| `"no endpoints"` | `endpoints` is empty |
| `"unknown service"` | The rules never mention this address and port in `KUBE-SERVICES` |
| `"stale: missing X; dead Y"` | The Pods in the rules differ from `endpoints`. X lists those only in `endpoints`, and Y those only in the rules, each sorted and joined by a comma and a space. Write `none` for an empty list |
| `"ok"` | They agree |

## Live check (optional)

`pixi run grade-live i09-lab1` reads the rules through a kube-proxy Pod, and compares your trace of the cluster's DNS
Service with its EndpointSlices. It needs kube-proxy in `iptables` mode, which kind uses by default.

## Done when

`pixi run grade i09-lab1` passes, and your tool says `stale` during the module's kube-proxy experiment.

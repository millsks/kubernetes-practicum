# i10-lab1 · The quorum planner

Write the config for a cluster with three control-plane nodes, and a planner that says what a cluster can survive and
what to do when it doesn't.

```sh
pixi run start i10-lab1
# edit work/i10-lab1/kind-ha.yaml and work/i10-lab1/planner.py
pixi run grade i10-lab1
```

Use only the standard library.

## Specification: `kind-ha.yaml`

Name `internals-ha`, exactly three `control-plane` nodes, no workers, no port mappings, and no problems from
`kubelab.check_kind_config`.

## Specification: `planner.py`

### `can_write(total, alive)`

`True` when a cluster of `total` etcd members, of which `alive` work and can reach each other, still has quorum.

### `after_split(groups)`

A network failure divides the members into groups that can't reach each other. `groups` is a list of group sizes. Return
the index of the group that can still write, or `None`. The total is the sum of all groups.

### `survives_zone_loss(layout)`

`layout` maps a zone, such as a rack or a site, to its number of members. `True` only when **any single** zone can be
lost and the rest keep quorum.

### `next_step(total, alive, coming_back)`

`coming_back` says how many of the dead members can be repaired with their data intact. Return the first match:

| Return | When |
| --- | --- |
| `"nothing to do"` | Every member is alive |
| `"repair"` | At least one dead member can be repaired, and with those members back there is quorum |
| `"remove the dead member, then add a new one"` | There's quorum now, and nothing can be repaired |
| `"restore a snapshot to one member, then add others"` | Quorum is lost for good |

## Live check (optional)

With the HA cluster running and `PRACTICUM_CONTEXT=kind-internals-ha` exported, run `pixi run grade-live i10-lab1`. It
looks for three Ready control-plane nodes and three etcd members. Run it before you delete the cluster.

## Done when

`pixi run grade i10-lab1` passes, and you've watched a cluster lose quorum and get it back.

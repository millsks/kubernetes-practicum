# i00-lab1 · The clean lab

Write the two files that define your lab: the variables that keep it separate, and the cluster itself.

```sh
pixi run start i00-lab1
# edit work/i00-lab1/internals.env and work/i00-lab1/kind-internals.yaml
pixi run grade i00-lab1
```

## Specification: `internals.env`

You load this file with `source`, so it holds ordinary shell commands, one per line. No secrets belong in it.

| Requirement | Why |
| --- | --- |
| Exports `COLIMA_PROFILE` as `internals` | A plain `colima` command means this VM |
| Exports `DOCKER_CONTEXT` as the context Colima creates for that profile | `docker` and `kind` use this VM's Docker |
| Unsets `DOCKER_HOST` | It would override `DOCKER_CONTEXT` |
| Exports `KUBECONFIG` as `$HOME/.kube/internals.config` | Your usual kubeconfig is neither read nor changed |
| Exports `PRACTICUM_CONTEXT` as the context kind creates for a cluster named `internals` | Live checks grade the right cluster |

## Specification: `kind-internals.yaml`

| Requirement | Why |
| --- | --- |
| `kubelab.check_kind_config` reports no problems | kind rejects malformed configs |
| `name: internals` | Every command in this track uses it |
| One `control-plane` node, then one `worker` | Enough to see the difference between the two |
| No `extraPortMappings` | This cluster doesn't need ports on your Mac |

## Live check (optional)

Start the VM and create the cluster as the module describes. Then, in a terminal where you've loaded the file:

```sh
pixi run grade-live i00-lab1
```

It checks that `kind-internals` is the only context kubectl can see, and that both nodes are `Ready`.

## Done when

`pixi run grade i00-lab1` passes and `kubectl get nodes` shows two Ready nodes.

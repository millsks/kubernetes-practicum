# i02-lab1 · A hardened container, no Kubernetes

`starter/config.json` is exactly what `runc spec` writes. Turn it into a locked-down, resource-limited container, then
run it on your worker node.

```sh
pixi run start i02-lab1
# edit work/i02-lab1/config.json
pixi run grade i02-lab1
```

The file format is described in the [OCI runtime specification](https://github.com/opencontainers/runtime-spec/blob/main/config.md).
Its [Linux page](https://github.com/opencontainers/runtime-spec/blob/main/config-linux.md) covers `linux.resources`.

## Specification: `config.json`

| Requirement | Field | Kubernetes equivalent |
| --- | --- | --- |
| Runs `sleep 600` | `process.args` | `command` |
| No terminal, so that it can run in the background | `process.terminal` | `tty: false` |
| Runs as user and group 1000 | `process.user` | `runAsUser`, `runAsGroup` |
| No capabilities, in any set | `process.capabilities` | `capabilities: {drop: [ALL]}` |
| Can't gain privileges | `process.noNewPrivileges` | `allowPrivilegeEscalation: false` |
| Root filesystem is `rootfs`, read-only | `root` | `readOnlyRootFilesystem: true` |
| Hostname is `handmade` | `hostname` | The Pod's name |
| New `pid`, `network`, `ipc`, `uts`, and `mount` namespaces, none of them joined by path | `linux.namespaces` | What the pause container and runtime set up |
| At most 64 MiB of memory | `linux.resources.memory.limit` | `limits.memory: 64Mi` |
| At most half a CPU, measured over a period of 100000 microseconds | `linux.resources.cpu` | `limits.cpu: 500m` |
| At most 32 processes | `linux.resources.pids.limit` | The kubelet's `podPidsLimit` |
| Its cgroup is `/handmade` | `linux.cgroupsPath` | Chosen by the kubelet |

Leave `mounts`, `maskedPaths`, and `readonlyPaths` as they are. They hide sensitive kernel files.

## Run it for real

You need the root filesystem from step 2 of the module at `/root/handmade/rootfs` on the worker. On your Mac:

```sh
docker cp work/i02-lab1/config.json internals-worker:/root/handmade/config.json
docker exec -it internals-worker bash
```

Then on the worker:

```sh
cd /root/handmade
runc run -d handmade < /dev/null > /dev/null
runc list
```

`-d` runs it in the background. The two redirections keep it from holding on to your terminal. Now test each limit,
and predict the result first:

| Command on the worker | What it tests |
| --- | --- |
| `runc exec handmade id` | The user |
| `runc exec handmade touch /x` | The read-only filesystem |
| `runc exec handmade grep CapBnd /proc/self/status` | The capabilities: all zeros means none |
| `cat /sys/fs/cgroup/handmade/memory.max /sys/fs/cgroup/handmade/cpu.max` | What the kernel was told |
| `runc exec handmade tail /dev/zero` followed by `echo $?` | The memory limit and its exit code |
| `runc exec handmade sh -c 'i=0; while [ $i -lt 40 ]; do sleep 5 & i=$((i+1)); done'` | The process limit |

Clean up with `runc delete -f handmade`.

## Done when

`pixi run grade i02-lab1` passes, and you've seen every limit hold.

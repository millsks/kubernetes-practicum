# i11-lab1 · Ten broken clusters

Ten faults, one complaint each. Find the cause, repair it by hand, and write down what failed and how you know.

You need a healthy two-node `internals` cluster and your settings loaded:

```sh
source work/i00-lab1/internals.env
pixi run start i11-lab1
pixi run python work/i11-lab1/exam.py check
```

The first `check` sets up a small shop in the namespace `exam`: a Deployment and a Service called `shop`, and a
Deployment called `buyer` that you can use as a client. Then, for each scenario from 1 to 10:

```sh
pixi run python work/i11-lab1/exam.py start 1
# investigate and repair
pixi run python work/i11-lab1/exam.py check
```

| Command | What it does |
| --- | --- |
| `start N` | Breaks the cluster in one way and prints the complaint |
| `check` | Tests the whole chain. It says what fails, not why |
| `reset N` | Undoes the fault. Use it to give up, or to start again |
| `status` | Shows the active scenario |
| `reveal N` | Prints the exact commands that a scenario runs. **This is the answer** |

`scenarios.dat` is ordinary text, encoded so that you don't read the answers by accident. Every command in it is a
`docker exec` into an `internals` node or a `kubectl` call to the `kind-internals` context, and `exam.py` refuses to
run anything else.

Rules worth keeping: prove the cause before you change anything, change one thing at a time, and don't recreate the
cluster unless you've given up.

## Specification: `answers.toml`

Each scenario has two entries:

- `component`: the part whose configuration or state was wrong. Choose from: `admission`, `cni`, `containerd`,
  `coredns`, `etcd`, `kube-apiserver`, `kube-controller-manager`, `kube-proxy`, `kube-scheduler`, `kubelet`, `service`.
  Each scenario has one right answer, and one name in the list is never the answer. If a component fails because its
  *own* settings are wrong, name that component, not the one it can't reach.
- `evidence`: at least 20 characters. Quote the line, condition, or comparison that convinced you.

The checks compare your answers with stored fingerprints, so the test file doesn't give anything away either.

## Live check (optional)

`pixi run grade-live i11-lab1` confirms that your cluster is healthy again after the last scenario.

## Done when

`pixi run grade i11-lab1` passes. Then you can honestly say that you know how a cluster works.

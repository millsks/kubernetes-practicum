# i05-lab1 · Write a real controller

Invent a kind called `Greeting`. For each one, your controller keeps a ConfigMap that holds the finished text.

```sh
pixi run start i05-lab1
# edit work/i05-lab1/crd.yaml and work/i05-lab1/controller.py
pixi run grade i05-lab1
```

`runner.py` is provided. It lists and watches your cluster, calls your `reconcile`, and sends the result to the API
server. Read it: it's the informer, queue, and retry loop from the module in about a hundred lines.

## Specification: `crd.yaml`

A CustomResourceDefinition named `greetings.practicum.dev`:

| Requirement | Value |
| --- | --- |
| Group, version, scope | `practicum.dev`, `v1` (served and stored), `Namespaced` |
| Names | kind `Greeting`, plural `greetings`, singular `greeting` |
| `spec.message` | A string of at least 1 character. **Required**, and so is `spec` itself |
| `spec.loud` | A boolean that defaults to `false` |

## Specification: `controller.py`

### `desired(greeting)`

Return the ConfigMap that should exist, as a dict:

| Field | Value |
| --- | --- |
| `apiVersion`, `kind` | `v1`, `ConfigMap` |
| `metadata.name` | `<greeting name>-greeting` |
| `metadata.namespace` | The Greeting's namespace |
| `metadata.labels` | `app.kubernetes.io/managed-by: greeting-controller` |
| `metadata.ownerReferences` | One entry for the Greeting: `apiVersion`, `kind`, `name`, `uid`, and `controller: true` |
| `data.text` | The message, in capitals when `loud` is true |

### `reconcile(greeting, configmap)`

`configmap` is the existing ConfigMap with that name, or `None`. Return a tuple `(action, object)`:

| Situation | Return |
| --- | --- |
| The Greeting has a `metadata.deletionTimestamp` | `("none", None)`. Garbage collection does the rest |
| No ConfigMap | `("create", desired)` |
| It exists, but none of its `ownerReferences` has this Greeting's `uid` | `("refuse", None)`. Never overwrite something that isn't yours |
| It's yours, and its `data` and your label are right | `("none", None)` |
| It's yours, and something differs | `("update", fixed)` |

`fixed` starts from the **existing** ConfigMap: keep its `metadata`, including `resourceVersion` and any labels that
other people added, set your label, and replace `data`. Don't change the objects you were given.

## Try it

```sh
kubectl apply -f work/i05-lab1/crd.yaml
pixi run python work/i05-lab1/runner.py
```

In a second terminal with your settings loaded, create a Greeting, edit it, damage its ConfigMap, and delete it. Watch
your controller react each time.

## Live check (optional)

`pixi run grade-live i05-lab1` installs your CRD, runs your controller once per step in a throwaway namespace, and then
removes the CRD, which also deletes every Greeting.

## Done when

`pixi run grade i05-lab1` passes, and a deleted ConfigMap comes back while your controller runs.

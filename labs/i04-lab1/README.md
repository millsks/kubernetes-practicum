# i04-lab1 · Know your registry

Write a tool that turns etcd's list of keys into answers an operator needs, and record your own restore.

```sh
pixi run start i04-lab1
# edit work/i04-lab1/registry.py and work/i04-lab1/answers.toml
pixi run grade i04-lab1
```

Use only the standard library. To see real input, on the control-plane node with `/root/etcd.env` loaded:

```sh
etcdctl get / --prefix --keys-only
```

## Specification: `registry.py`

### `parse_key(key)`

Return `{"type": ..., "namespace": ..., "name": ...}`, or `None` for a line that isn't a key under `/registry/`, such
as the blank lines `etcdctl` prints.

| Key | Type | Namespace | Name |
| --- | --- | --- | --- |
| `/registry/pods/default/web-1` | `pods` | `default` | `web-1` |
| `/registry/minions/internals-worker` | `minions` | `None` | `internals-worker` |
| `/registry/services/specs/default/web` | `services/specs` | `default` | `web` |
| `/registry/services/endpoints/default/web` | `services/endpoints` | `default` | `web` |
| `/registry/apiregistration.k8s.io/apiservices/v1.apps` | `apiregistration.k8s.io/apiservices` | `None` | `v1.apps` |
| `/registry/example.com/greetings/default/hi` | `example.com/greetings` | `default` | `hi` |

The rule: the type is one path segment, or **two** when the first is `services` or contains a dot. After the type come
the name alone, or the namespace and the name.

### `count_by_type(keys)`

Return a list of `(type, count)`, largest count first, and by type name when counts are equal. Skip lines that aren't
keys.

### `compare(snapshot, live)`

Given two lists of keys, say what restoring the snapshot would do:
`{"returns": [...], "lost": [...]}`. `returns` has the keys that are only in the snapshot, and `lost` has the keys that
are only in the live cluster. Both are sorted. **Ignore events and leases**, meaning the types `events` and `leases`:
they come and go all the time.

### `backup_ok(info, now, max_age)`

Decide whether a backup is good enough to rely on. `info` is a dict with `taken_at` (seconds), `total_keys`, and
`verified` (whether `etcdutl snapshot status` could read it). Return a **sorted** list of problems, empty when it's
fine: `"empty"` when there are no keys, `"too old"` when it's older than `max_age` seconds, `"unverified"` when it
wasn't checked, and `"from the future"` when `taken_at` is later than `now`.

## Specification: `answers.toml`

Do the module's backup and restore, then answer from what you saw.

## Live check (optional)

`pixi run grade-live i04-lab1` reads the real keys from your cluster's etcd, and checks that your parser agrees with
the API server about every Pod and Node. It changes nothing.

## Done when

`pixi run grade i04-lab1` passes, and you've restored a cluster with your own hands.

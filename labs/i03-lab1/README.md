# i03-lab1 · A guarded namespace

Give a program exactly the access it needs in the namespace `team-a`, and stop anyone from creating a Deployment there
without saying who owns it.

```sh
pixi run start i03-lab1
# edit work/i03-lab1/access.yaml and work/i03-lab1/policy.yaml
pixi run grade i03-lab1
```

## Specification: `access.yaml`

| Object | Requirement |
| --- | --- |
| ServiceAccount `viewer` | In `team-a` |
| Role `pod-viewer` | In `team-a`. Allows `get`, `list`, and `watch` on `pods`, and `get` on `pods/log`. Nothing else, and no `*` |
| RoleBinding `viewer-can-view` | In `team-a`. Gives that Role to that ServiceAccount |

`pods/log` is a subresource with its own permission. Being able to `list` it means nothing, so don't grant that.

## Specification: `policy.yaml`

| Object | Requirement |
| --- | --- |
| ValidatingAdmissionPolicy `require-owner` | Checks `CREATE` and `UPDATE` of `deployments` in the group `apps`, version `v1`. Sets `failurePolicy: Fail` |
| Its validation | Passes only when the Deployment has a label `owner` that isn't empty. The `message` contains the word `owner` |
| ValidatingAdmissionPolicyBinding `require-owner` | Refers to the policy, with `validationActions: [Deny]`. Applies only to namespaces labelled `guard: owner` |

In CEL, reading a field that doesn't exist is an error, so check first with `has(object.metadata.labels)`. The test
`'owner' in object.metadata.labels` looks for a key.

## Live check (optional)

`pixi run grade-live i03-lab1` creates throwaway namespaces, applies your files to them, and tries to get past both.

## Done when

`pixi run grade i03-lab1` passes, and you can say which checkpoint refuses each request.

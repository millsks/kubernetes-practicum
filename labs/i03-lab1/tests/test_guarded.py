"""Checks for i03-lab1: least-privilege access, an admission policy, and (live) attempts to get past them."""

import time
import uuid
from pathlib import Path
from typing import Any

import yaml

import kubelab


def docs(workspace: Path, name: str) -> list[dict[str, Any]]:
    path = workspace / name
    assert path.is_file(), f"{name} is missing"
    return kubelab.load_manifests(path.read_text(encoding="utf-8"))


def one(items: list[dict[str, Any]], kind: str, name: str) -> dict[str, Any]:
    found = [d for d in items if d.get("kind") == kind and kubelab.dig(d, "metadata.name") == name]
    assert len(found) == 1, f"expected exactly one {kind} called {name}"
    return found[0]


def test_access_namespaces(workspace: Path) -> None:
    items = docs(workspace, "access.yaml")
    for kind, name in (("ServiceAccount", "viewer"), ("Role", "pod-viewer"), ("RoleBinding", "viewer-can-view")):
        assert kubelab.dig(one(items, kind, name), "metadata.namespace") == "team-a", f"{kind} belongs in team-a"


def test_role_is_exact(workspace: Path) -> None:
    role = one(docs(workspace, "access.yaml"), "Role", "pod-viewer")
    granted = {
        (group, resource, verb)
        for rule in role.get("rules") or []
        for group in rule.get("apiGroups", [])
        for resource in rule.get("resources", [])
        for verb in rule.get("verbs", [])
    }
    wanted = {("", "pods", v) for v in ("get", "list", "watch")} | {("", "pods/log", "get")}
    assert not wanted - granted, f"missing: {sorted(wanted - granted)}"
    assert not granted - wanted, f"too much: {sorted(granted - wanted)}"


def test_binding(workspace: Path) -> None:
    binding = one(docs(workspace, "access.yaml"), "RoleBinding", "viewer-can-view")
    ref = binding.get("roleRef", {})
    assert (ref.get("kind"), ref.get("name")) == ("Role", "pod-viewer")
    assert ref.get("apiGroup") == "rbac.authorization.k8s.io"
    subjects = [(s.get("kind"), s.get("name"), s.get("namespace")) for s in binding.get("subjects") or []]
    assert subjects == [("ServiceAccount", "viewer", "team-a")]


def test_policy_matches_deployments(workspace: Path) -> None:
    policy = one(docs(workspace, "policy.yaml"), "ValidatingAdmissionPolicy", "require-owner")
    assert kubelab.dig(policy, "spec.failurePolicy") == "Fail"
    rules = kubelab.dig(policy, "spec.matchConstraints.resourceRules") or []
    assert len(rules) == 1, "one resource rule is enough"
    rule = rules[0]
    assert (rule.get("apiGroups"), rule.get("apiVersions"), rule.get("resources")) == (
        ["apps"],
        ["v1"],
        ["deployments"],
    )
    assert sorted(rule.get("operations", [])) == ["CREATE", "UPDATE"]
    validations = kubelab.dig(policy, "spec.validations") or []
    assert validations, "add a validation"
    assert all(v.get("expression") for v in validations)
    assert any("owner" in v.get("message", "") for v in validations), "the message should mention owner"


def test_policy_binding(workspace: Path) -> None:
    binding = one(docs(workspace, "policy.yaml"), "ValidatingAdmissionPolicyBinding", "require-owner")
    assert kubelab.dig(binding, "spec.policyName") == "require-owner"
    assert kubelab.dig(binding, "spec.validationActions") == ["Deny"]
    labels = kubelab.dig(binding, "spec.matchResources.namespaceSelector.matchLabels")
    assert labels == {"guard": "owner"}, "apply only to namespaces labelled guard: owner"


def test_live_access(kube, namespace: str, workspace: Path) -> None:  # type: ignore[no-untyped-def]
    text = (workspace / "access.yaml").read_text(encoding="utf-8").replace("team-a", namespace)
    kube("apply", "-f", "-", stdin=text)
    who = f"--as=system:serviceaccount:{namespace}:viewer"
    for verb, resource, expected in (
        ("list", "pods", "yes"),
        ("get", "pods/log", "yes"),
        ("delete", "pods", "no"),
        ("get", "secrets", "no"),
        ("create", "pods/exec", "no"),
    ):
        answer = kube("auth", "can-i", verb, resource, who, "-n", namespace, check=False).stdout.strip()
        assert answer.startswith(expected), f"{verb} {resource}: expected {expected}, got {answer}"


def test_live_policy(kube, namespace: str, workspace: Path) -> None:  # type: ignore[no-untyped-def]
    # Unique names keep the check from touching a policy you've applied yourself.
    tag = uuid.uuid4().hex[:6]
    items = docs(workspace, "policy.yaml")
    for item in items:
        item["metadata"]["name"] = f"require-owner-{tag}"
        if item["kind"] == "ValidatingAdmissionPolicyBinding":
            item["spec"]["policyName"] = f"require-owner-{tag}"
            item["spec"]["matchResources"]["namespaceSelector"]["matchLabels"] = {"guard": tag}
    text = yaml.safe_dump_all(items)
    pod = {"containers": [{"name": "a", "image": "nginx:1.27-alpine"}]}

    def attempt(labels: dict[str, str] | None) -> tuple[bool, str]:
        meta: dict[str, Any] = {"name": "probe", "namespace": namespace}
        if labels is not None:
            meta["labels"] = labels
        template = {"metadata": {"labels": {"app": "a"}}, "spec": pod}
        spec = {"selector": {"matchLabels": {"app": "a"}}, "template": template}
        body = yaml.safe_dump({"apiVersion": "apps/v1", "kind": "Deployment", "metadata": meta, "spec": spec})
        done = kube("create", "--dry-run=server", "-f", "-", stdin=body, check=False)
        return done.returncode == 0, done.stderr

    try:
        kube("apply", "-f", "-", stdin=text)
        assert attempt(None)[0], "a namespace without the label must not be affected"
        kube("label", "namespace", namespace, f"guard={tag}")
        accepted, message = True, ""
        for _ in range(20):
            accepted, message = attempt(None)
            if not accepted:
                break
            time.sleep(1)
        assert not accepted, "a Deployment with no labels got through"
        assert "owner" in message
        assert not attempt({"app": "a"})[0], "a Deployment without an owner label got through"
        assert not attempt({"owner": ""})[0], "an empty owner got through"
        ok, message = attempt({"owner": "kim"})
        assert ok, f"a Deployment with an owner was refused: {message}"
    finally:
        kube("delete", "--ignore-not-found", "-f", "-", stdin=text, check=False)

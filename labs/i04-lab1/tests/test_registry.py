"""Checks for i04-lab1: reading the registry, judging backups, the restore answers, and (live) your cluster's keys."""

import importlib.util
import json
import tomllib
from pathlib import Path
from types import ModuleType

import pytest


def load(path: Path) -> ModuleType:
    """Import a learner's file by path, with its folder importable."""
    assert path.is_file(), f"{path.name} is missing"
    spec = importlib.util.spec_from_file_location(f"{path.stem}_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def lab(workspace: Path) -> ModuleType:
    return load(workspace / "registry.py")


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("/registry/pods/default/web-1", ("pods", "default", "web-1")),
        ("/registry/minions/internals-worker", ("minions", None, "internals-worker")),
        ("/registry/services/specs/default/web", ("services/specs", "default", "web")),
        ("/registry/services/endpoints/default/web", ("services/endpoints", "default", "web")),
        (
            "/registry/apiregistration.k8s.io/apiservices/v1.apps",
            ("apiregistration.k8s.io/apiservices", None, "v1.apps"),
        ),
        ("/registry/example.com/greetings/default/hi", ("example.com/greetings", "default", "hi")),
        ("/registry/clusterroles/system:node", ("clusterroles", None, "system:node")),
    ],
)
def test_parse_key(lab: ModuleType, key: str, expected: tuple[str, str | None, str]) -> None:
    kind, namespace, name = expected
    assert lab.parse_key(key) == {"type": kind, "namespace": namespace, "name": name}


@pytest.mark.parametrize("line", ["", "compact_rev_key", "   "])
def test_parse_key_ignores_other_lines(lab: ModuleType, line: str) -> None:
    assert lab.parse_key(line) is None


def test_count_by_type(lab: ModuleType) -> None:
    keys = ["/registry/pods/a/1", "", "/registry/secrets/a/1", "/registry/pods/b/1", "/registry/minions/n"]
    assert lab.count_by_type(keys) == [("pods", 2), ("minions", 1), ("secrets", 1)]


def test_compare(lab: ModuleType) -> None:
    snapshot = ["/registry/configmaps/default/before", "/registry/pods/default/web", "/registry/events/default/x.1"]
    live = [
        "/registry/pods/default/web",
        "/registry/configmaps/default/after",
        "/registry/leases/kube-node-lease/n",
        "",
    ]
    assert lab.compare(snapshot, live) == {
        "returns": ["/registry/configmaps/default/before"],
        "lost": ["/registry/configmaps/default/after"],
    }


@pytest.mark.parametrize(
    ("info", "expected"),
    [
        ({"taken_at": 900, "total_keys": 400, "verified": True}, []),
        ({"taken_at": 899, "total_keys": 400, "verified": True}, ["too old"]),
        ({"taken_at": 100, "total_keys": 0, "verified": False}, ["empty", "too old", "unverified"]),
        ({"taken_at": 1001, "total_keys": 400, "verified": True}, ["from the future"]),
    ],
)
def test_backup_ok(lab: ModuleType, info: dict[str, object], expected: list[str]) -> None:
    assert lab.backup_ok(info, 1000, 100) == expected


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("deleted_after_snapshot_returned", {"yes"}),
        ("created_after_snapshot_survived", {"no"}),
        ("running_containers_stopped", {"no"}),
        ("revision_field", {"resourceversion", "metadata.resourceversion"}),
        ("secret_readable", {"yes"}),
    ],
)
def test_answers(workspace: Path, key: str, expected: set[str]) -> None:
    data = tomllib.loads((workspace / "answers.toml").read_text(encoding="utf-8"))
    assert " ".join(str(data.get(key, "")).lower().split()) in expected, f"{key}: repeat that step and look again"


def test_live_keys(kube, lab: ModuleType) -> None:  # type: ignore[no-untyped-def]
    found = kube("-n", "kube-system", "get", "pods", "-l", "component=etcd", "-o", "name").stdout.split()
    assert found, "no etcd Pod found"
    pki = "/etc/kubernetes/pki/etcd"
    listing = kube(
        "-n", "kube-system", "exec", found[0], "--",
        "etcdctl", "--endpoints=https://127.0.0.1:2379", f"--cacert={pki}/ca.crt", f"--cert={pki}/server.crt",
        f"--key={pki}/server.key", "get", "/registry/", "--prefix", "--keys-only",
    ).stdout  # fmt: skip
    parsed = [p for p in map(lab.parse_key, listing.splitlines()) if p]
    nodes = {n["metadata"]["name"] for n in json.loads(kube("get", "nodes", "-o", "json").stdout)["items"]}
    assert {p["name"] for p in parsed if p["type"] == "minions"} == nodes
    pods = json.loads(kube("-n", "kube-system", "get", "pods", "-o", "json").stdout)["items"]
    names = {p["metadata"]["name"] for p in pods}
    assert {p["name"] for p in parsed if p["type"] == "pods" and p["namespace"] == "kube-system"} == names

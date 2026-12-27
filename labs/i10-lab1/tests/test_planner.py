"""Checks for i10-lab1: the HA config, quorum planning, and (live) a three-member control plane."""

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

import kubelab

REPLACE = "remove the dead member, then add a new one"
RESTORE = "restore a snapshot to one member, then add others"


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
    return load(workspace / "planner.py")


def test_config(workspace: Path) -> None:
    docs = kubelab.load_manifests((workspace / "kind-ha.yaml").read_text(encoding="utf-8"))
    assert len(docs) == 1
    assert kubelab.check_kind_config(docs[0]) == []
    assert docs[0].get("name") == "internals-ha"
    assert kubelab.node_roles(docs[0]) == ["control-plane"] * 3
    assert kubelab.port_mappings(docs[0]) == []


@pytest.mark.parametrize(
    ("total", "alive", "expected"),
    [
        (1, 1, True),
        (2, 1, False),
        (3, 2, True),
        (3, 1, False),
        (4, 2, False),
        (4, 3, True),
        (5, 3, True),
        (3, 0, False),
    ],
)
def test_can_write(lab: ModuleType, total: int, alive: int, expected: bool) -> None:
    assert lab.can_write(total, alive) is expected


@pytest.mark.parametrize(
    ("groups", "expected"), [([1, 2], 1), ([2, 2], None), ([3, 1, 1], 0), ([1, 1, 1], None), ([5], 0), ([0, 3], 1)]
)
def test_after_split(lab: ModuleType, groups: list[int], expected: int | None) -> None:
    assert lab.after_split(groups) == expected, "two groups must never both be able to write"


@pytest.mark.parametrize(
    ("layout", "expected"),
    [
        ({"a": 1, "b": 1, "c": 1}, True),
        ({"a": 2, "b": 1}, False),
        ({"a": 3}, False),
        ({"a": 3, "b": 2}, False),
        ({"a": 2, "b": 2, "c": 1}, True),
        ({"a": 1, "b": 1}, False),
    ],
)
def test_zones(lab: ModuleType, layout: dict[str, int], expected: bool) -> None:
    assert lab.survives_zone_loss(layout) is expected


@pytest.mark.parametrize(
    ("total", "alive", "coming_back", "expected"),
    [
        (3, 3, 0, "nothing to do"),
        (3, 2, 1, "repair"),
        (3, 2, 0, REPLACE),
        (3, 1, 1, "repair"),
        (3, 1, 0, RESTORE),
        (5, 1, 1, RESTORE),
        (5, 1, 2, "repair"),
        (5, 3, 0, REPLACE),
    ],
)
def test_next_step(lab: ModuleType, total: int, alive: int, coming_back: int, expected: str) -> None:
    assert lab.next_step(total, alive, coming_back) == expected


def test_live_members(kube) -> None:  # type: ignore[no-untyped-def]
    nodes = json.loads(kube("get", "nodes", "-o", "json").stdout)["items"]
    assert len(nodes) == 3, "is PRACTICUM_CONTEXT set to kind-internals-ha?"
    for node in nodes:
        assert "node-role.kubernetes.io/control-plane" in node["metadata"]["labels"]
        assert [c["status"] for c in node["status"]["conditions"] if c["type"] == "Ready"] == ["True"]
    listing = kube("-n", "kube-system", "get", "pods", "-l", "component=etcd", "-o", "json").stdout
    pods = json.loads(listing)["items"]
    assert len({p["spec"]["nodeName"] for p in pods}) == 3, "expected one etcd member on each node"

"""Checks for i07-lab1: node diagnosis, a static Pod, and (live) your own nodes."""

import importlib.util
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

import kubelab

NOW = datetime(2026, 12, 26, 23, 12, 30, tzinfo=UTC)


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
    return load(workspace / "doctor.py")


def lease(age: float = 5.0) -> dict[str, Any]:
    renewed = (NOW - timedelta(seconds=age)).isoformat(timespec="microseconds").replace("+00:00", "Z")
    return {"spec": {"holderIdentity": "n", "leaseDurationSeconds": 40, "renewTime": renewed}}


def node(
    ready: str | None = "True",
    message: str = "kubelet is posting ready status",
    pressure: tuple[str, ...] = (),
    **spec: Any,
):  # type: ignore[no-untyped-def]
    conditions = [
        {"type": t, "status": "True" if t in pressure else "False", "message": ""}
        for t in ("MemoryPressure", "DiskPressure", "PIDPressure")
    ]
    if ready is not None:
        conditions.append({"type": "Ready", "status": ready, "message": message})
    return {"metadata": {"name": "n"}, "spec": spec, "status": {"conditions": conditions}}


def test_lease_age(lab: ModuleType) -> None:
    assert lab.lease_age(lease(12.5), NOW) == pytest.approx(12.5)


def test_healthy(lab: ModuleType) -> None:
    assert lab.diagnose(node(), lease(), NOW) == "healthy"


def test_silent(lab: ModuleType) -> None:
    assert lab.diagnose(node("Unknown", "Kubelet stopped posting node status."), lease(90), NOW) == "kubelet silent"
    assert lab.diagnose(node(), lease(41), NOW) == "kubelet silent", "the Lease knows before the condition changes"
    assert lab.diagnose(node(), lease(39), NOW) == "healthy"
    assert lab.diagnose(node(), None, NOW) == "kubelet silent"
    assert lab.diagnose(node(None), lease(), NOW) == "kubelet silent"


def test_silence_beats_old_news(lab: ModuleType) -> None:
    assert lab.diagnose(node("False", "container runtime is down"), lease(300), NOW) == "kubelet silent"


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("container runtime is down", "runtime down"),
        ("PLEG is not healthy: pleg was last seen active 3m5s ago", "runtime down"),
        (
            "container runtime network not ready: NetworkReady=false reason:NetworkPluginNotReady message:Network plugin "
            "returns error: cni plugin not initialized",
            "network not ready",
        ),
        ("node is shutting down", "not ready: node is shutting down"),
    ],
)
def test_reported_problems(lab: ModuleType, message: str, expected: str) -> None:
    assert lab.diagnose(node("False", message), lease(), NOW) == expected


def test_pressure(lab: ModuleType) -> None:
    sick = node(pressure=("MemoryPressure", "DiskPressure"), unschedulable=True)
    assert lab.diagnose(sick, lease(), NOW) == "pressure: DiskPressure, MemoryPressure"


def test_cordoned(lab: ModuleType) -> None:
    assert lab.diagnose(node(unschedulable=True), lease(), NOW) == "cordoned"


def test_static_pod(workspace: Path) -> None:
    docs = kubelab.load_manifests((workspace / "hello.yaml").read_text(encoding="utf-8"))
    assert len(docs) == 1
    pod = docs[0]
    assert kubelab.check_object(pod) == []
    assert kubelab.dig(pod, "metadata.name") == "doctor-visit"
    assert kubelab.dig(pod, "metadata.labels.app") == "doctor-visit"
    assert kubelab.dig(pod, "metadata.namespace") in (None, "default")
    assert kubelab.dig(pod, "spec.nodeName") is None, "a static Pod's place on disk decides its node"
    containers = kubelab.dig(pod, "spec.containers")
    assert [(c.get("name"), c.get("image")) for c in containers] == [("web", "nginx:1.27-alpine")]
    for part in ("requests", "limits"):
        assert set(kubelab.dig(containers[0], f"resources.{part}") or {}) >= {"cpu", "memory"}, f"set {part}"


def test_live_doctor(kube, lab: ModuleType) -> None:  # type: ignore[no-untyped-def]
    for item in json.loads(kube("get", "nodes", "-o", "json").stdout)["items"]:
        name = item["metadata"]["name"]
        heartbeat = json.loads(kube("-n", "kube-node-lease", "get", "lease", name, "-o", "json").stdout)
        assert lab.diagnose(item, heartbeat, datetime.now(UTC)) == "healthy", name


def test_live_static_pod(kube) -> None:  # type: ignore[no-untyped-def]
    pod = json.loads(kube("-n", "default", "get", "pod", "doctor-visit-internals-worker", "-o", "json").stdout)
    assert pod["metadata"]["ownerReferences"][0]["kind"] == "Node", "this Pod didn't come from a file on the node"
    assert pod["status"]["phase"] == "Running"

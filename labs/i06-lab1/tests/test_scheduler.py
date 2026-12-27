"""Checks for i06-lab1: filtering, scoring, choosing, and (live) placing real Pods."""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

GI = 1024**3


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
    return load(workspace / "scheduler.py")


def pod(
    cpu: str | None = None, memory: str | None = None, node: str | None = None, phase: str = "Pending", **spec: Any
):  # type: ignore[no-untyped-def]
    requests = {k: v for k, v in (("cpu", cpu), ("memory", memory)) if v}
    container: dict[str, Any] = {"name": "a", "image": "x"}
    if requests:
        container["resources"] = {"requests": requests}
    body: dict[str, Any] = {"containers": [container], **spec}
    if node:
        body["nodeName"] = node
    return {"metadata": {"name": "p", "namespace": "d"}, "spec": body, "status": {"phase": phase}}


def node(name: str, cpu: str = "4", memory: str = "8Gi", labels: dict[str, str] | None = None, **spec: Any):  # type: ignore[no-untyped-def]
    return {
        "metadata": {"name": name, "labels": labels or {}},
        "spec": spec,
        "status": {"allocatable": {"cpu": cpu, "memory": memory}},
    }


def test_requested(lab: ModuleType) -> None:
    two = pod("250m", "1Gi")
    two["spec"]["containers"].append({"name": "b", "image": "x", "resources": {"requests": {"cpu": "1"}}})
    assert lab.requested(two) == (pytest.approx(1.25), GI)
    assert lab.requested(pod()) == (0, 0), "requests may be missing"


def test_used(lab: ModuleType) -> None:
    pods = [
        pod("1", "1Gi", "n1", "Running"),
        pod("1", "1Gi", "n2", "Running"),
        pod("2", "1Gi", "n1", "Succeeded"),
        pod("500m", None, "n1", "Pending"),
        pod("3", "1Gi"),
    ]
    assert lab.used("n1", pods) == (pytest.approx(1.5), GI)


def test_reasons_fit(lab: ModuleType) -> None:
    assert lab.reasons(pod("4", "8Gi"), node("n"), []) == [], "an exact fit is a fit"


def test_reasons_resources(lab: ModuleType) -> None:
    busy = [pod("3", "7Gi", "n", "Running")]
    assert lab.reasons(pod("2", "2Gi"), node("n"), busy) == ["cpu", "memory"]
    assert lab.reasons(pod("1", "2Gi"), node("n"), busy) == ["memory"]


def test_reasons_node(lab: ModuleType) -> None:
    taint = {"key": "gpu", "value": "yes", "effect": "NoSchedule"}
    closed = node("n", unschedulable=True, taints=[taint])
    assert lab.reasons(pod(nodeSelector={"disk": "ssd"}), closed, []) == ["cordoned", "taint", "selector"]
    assert lab.reasons(pod(nodeSelector={"disk": "ssd"}), node("n", labels={"disk": "ssd"}), []) == []


@pytest.mark.parametrize(
    ("toleration", "ok"),
    [
        ({"key": "gpu", "value": "yes", "effect": "NoSchedule"}, True),
        ({"key": "gpu", "value": "no"}, False),
        ({"key": "gpu", "operator": "Exists"}, True),
        ({"operator": "Exists"}, True),
        ({"key": "gpu", "operator": "Exists", "effect": "NoExecute"}, False),
    ],
)
def test_tolerations(lab: ModuleType, toleration: dict[str, str], ok: bool) -> None:
    tainted = node("n", taints=[{"key": "gpu", "value": "yes", "effect": "NoSchedule"}])
    assert lab.reasons(pod(tolerations=[toleration]), tainted, []) == ([] if ok else ["taint"])


def test_soft_taint_is_not_a_reason(lab: ModuleType) -> None:
    assert lab.reasons(pod(), node("n", taints=[{"key": "x", "effect": "PreferNoSchedule"}]), []) == []


def test_score(lab: ModuleType) -> None:
    assert lab.score(pod("1", "2Gi"), node("n"), []) == pytest.approx(75)
    assert lab.score(pod("1", "2Gi"), node("n"), [pod("1", "4Gi", "n", "Running")]) == pytest.approx(37.5)


def test_choose(lab: ModuleType) -> None:
    nodes = [node("b"), node("a"), node("full", unschedulable=True)]
    assert lab.choose(pod("1", "1Gi"), nodes, []) == "a", "break ties by name"
    assert lab.choose(pod("1", "1Gi"), nodes, [pod("2", "2Gi", "a", "Running")]) == "b", "prefer the emptier node"
    assert lab.choose(pod("64"), nodes, []) is None


def test_live_scheduler(kube, namespace: str, workspace: Path) -> None:  # type: ignore[no-untyped-def]
    def make(name: str, cpu: str) -> None:
        resources = {"requests": {"cpu": cpu, "memory": "16Mi"}}
        body = {
            "apiVersion": "v1",
            "kind": "Pod",
            "metadata": {"name": name, "namespace": namespace},
            "spec": {
                "schedulerName": "tiny-scheduler",
                "terminationGracePeriodSeconds": 0,
                "containers": [
                    {"name": "a", "image": "busybox:1.36", "command": ["sleep", "3600"], "resources": resources}
                ],
            },
        }
        kube("create", "-f", "-", stdin=json.dumps(body))

    make("fits", "10m")
    make("huge", "9999")
    done = subprocess.run(
        [sys.executable, "runner.py", "--once", "-n", namespace],
        cwd=workspace, env=os.environ, capture_output=True, text=True, timeout=60, check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr[-1500:]

    def assigned(name: str) -> str:
        return kube("-n", namespace, "get", "pod", name, "-o", "jsonpath={.spec.nodeName}").stdout

    assert assigned("fits") != "", f"the Pod wasn't placed: {done.stdout}"
    assert assigned("huge") == "", "no node has 9999 CPUs"
    kube("-n", namespace, "wait", "--for=condition=Ready", "pod/fits", "--timeout=120s")

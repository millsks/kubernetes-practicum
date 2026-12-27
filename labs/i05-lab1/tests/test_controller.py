"""Checks for i05-lab1: the Greeting CRD, the reconcile decisions, and (live) a full round trip."""

import copy
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

import kubelab

LABEL = "app.kubernetes.io/managed-by"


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
    return load(workspace / "controller.py")


def greeting(message: str = "hello", loud: bool = False, **meta: Any) -> dict[str, Any]:
    return {
        "apiVersion": "practicum.dev/v1",
        "kind": "Greeting",
        "metadata": {"name": "hi", "namespace": "team-a", "uid": "u-1", **meta},
        "spec": {"message": message, "loud": loud},
    }


def stored(lab: ModuleType, source: dict[str, Any]) -> dict[str, Any]:
    """What the API server would hold after a create."""
    obj = copy.deepcopy(lab.desired(source))
    obj["metadata"].update(resourceVersion="7", uid="cm-1")
    return obj


def test_crd(workspace: Path) -> None:
    docs = kubelab.load_manifests((workspace / "crd.yaml").read_text(encoding="utf-8"))
    assert len(docs) == 1
    spec = docs[0].get("spec") or {}
    assert (spec.get("group"), spec.get("scope")) == ("practicum.dev", "Namespaced")
    names = spec.get("names", {})
    assert (names.get("kind"), names.get("plural"), names.get("singular")) == ("Greeting", "greetings", "greeting")
    versions = spec.get("versions") or []
    assert [(v.get("name"), v.get("served"), v.get("storage")) for v in versions] == [("v1", True, True)]
    schema = versions[0]["schema"]["openAPIV3Schema"]
    assert "spec" in schema.get("required", []), "a Greeting without a spec should be refused"
    inner = schema["properties"]["spec"]
    assert "message" in inner.get("required", [])
    assert inner["properties"]["message"].get("type") == "string"
    assert inner["properties"]["message"].get("minLength") == 1
    loud = inner["properties"]["loud"]
    assert (loud.get("type"), loud.get("default")) == ("boolean", False)


def test_desired(lab: ModuleType) -> None:
    obj = lab.desired(greeting())
    assert (obj["apiVersion"], obj["kind"]) == ("v1", "ConfigMap")
    assert (obj["metadata"]["name"], obj["metadata"]["namespace"]) == ("hi-greeting", "team-a")
    assert obj["metadata"]["labels"] == {LABEL: "greeting-controller"}
    owner = {"apiVersion": "practicum.dev/v1", "kind": "Greeting", "name": "hi", "uid": "u-1", "controller": True}
    assert obj["metadata"]["ownerReferences"] == [owner]
    assert obj["data"] == {"text": "hello"}


def test_loud(lab: ModuleType) -> None:
    assert lab.desired(greeting(loud=True))["data"] == {"text": "HELLO"}
    quiet = greeting()
    del quiet["spec"]["loud"]
    assert lab.desired(quiet)["data"] == {"text": "hello"}, "loud may be missing"


def test_create(lab: ModuleType) -> None:
    assert lab.reconcile(greeting(), None) == ("create", lab.desired(greeting()))


def test_idempotent(lab: ModuleType) -> None:
    assert lab.reconcile(greeting(), stored(lab, greeting())) == ("none", None)


def test_update_keeps_what_others_wrote(lab: ModuleType) -> None:
    existing = stored(lab, greeting())
    existing["metadata"]["labels"]["team"] = "blue"
    existing["data"] = {"text": "damaged", "extra": "x"}
    before = copy.deepcopy(existing)
    action, fixed = lab.reconcile(greeting(), existing)
    assert action == "update"
    assert fixed["data"] == {"text": "hello"}
    assert fixed["metadata"]["resourceVersion"] == "7", "keep resourceVersion, so a stale update is refused"
    assert fixed["metadata"]["labels"] == {"team": "blue", LABEL: "greeting-controller"}
    assert existing == before, "don't change the object you were given"
    assert lab.reconcile(greeting(), fixed) == ("none", None), "your own fix should satisfy you"


def test_label_repair(lab: ModuleType) -> None:
    existing = stored(lab, greeting())
    del existing["metadata"]["labels"]
    action, fixed = lab.reconcile(greeting(), existing)
    assert action == "update"
    assert fixed["metadata"]["labels"] == {LABEL: "greeting-controller"}


def test_refuse_foreign(lab: ModuleType) -> None:
    foreign = {"metadata": {"name": "hi-greeting", "namespace": "team-a"}, "data": {"text": "mine"}}
    assert lab.reconcile(greeting(), foreign) == ("refuse", None)
    other = stored(lab, greeting())
    other["metadata"]["ownerReferences"][0]["uid"] = "u-2"
    assert lab.reconcile(greeting(), other) == ("refuse", None), "same name, different object: compare the uid"


def test_deleting(lab: ModuleType) -> None:
    assert lab.reconcile(greeting(deletionTimestamp="2027-01-01T00:00:00Z"), None) == ("none", None)


def test_live_round_trip(kube, namespace: str, workspace: Path) -> None:  # type: ignore[no-untyped-def]
    crd = str(workspace / "crd.yaml")

    def run() -> str:
        done = subprocess.run(
            [sys.executable, "runner.py", "--once", "-n", namespace],
            cwd=workspace, env=os.environ, capture_output=True, text=True, timeout=60, check=False,
        )  # fmt: skip
        assert done.returncode == 0, done.stderr[-1500:]
        return done.stdout

    def text() -> str:
        return kube("-n", namespace, "get", "configmap", "hi-greeting", "-o", "jsonpath={.data.text}").stdout

    def make(spec: dict[str, Any], check: bool = True) -> Any:
        body = {
            "apiVersion": "practicum.dev/v1",
            "kind": "Greeting",
            "metadata": {"name": "hi", "namespace": namespace},
            "spec": spec,
        }
        return kube("apply", "-f", "-", stdin=json.dumps(body), check=check)

    kube("apply", "-f", crd)
    try:
        kube("wait", "--for=condition=Established", "crd/greetings.practicum.dev", "--timeout=60s")
        for _ in range(20):
            if kube("-n", namespace, "get", "greetings.practicum.dev", check=False).returncode == 0:
                break
            time.sleep(1)
        assert make({"loud": True}, check=False).returncode != 0, "a Greeting without a message was accepted"
        make({"message": "hello"})
        run()
        assert text() == "hello"
        assert run().strip() == "", "a second pass should change nothing"
        make({"message": "hello", "loud": True})
        run()
        assert text() == "HELLO"
        kube("-n", namespace, "delete", "greeting", "hi")
        for _ in range(40):
            left = kube("-n", namespace, "get", "configmap", "hi-greeting", "--ignore-not-found", "-o", "name").stdout
            if not left.strip():
                break
            time.sleep(1)
        assert not left.strip(), "the ConfigMap should be garbage collected: check ownerReferences"
    finally:
        kube("delete", "-f", crd, "--ignore-not-found", check=False)

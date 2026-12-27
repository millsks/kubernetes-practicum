"""Checks for i11-lab1: the ten diagnoses with their evidence, and (live) a healthy cluster."""

import hashlib
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

COMPONENTS = {
    "admission",
    "cni",
    "containerd",
    "coredns",
    "etcd",
    "kube-apiserver",
    "kube-controller-manager",
    "kube-proxy",
    "kube-scheduler",
    "kubelet",
    "service",
}
FINGERPRINTS = [
    "7c9dc83ffe713458",
    "2af886ff3e84ef5a",
    "8526c14c4b2f2e0e",
    "21e07ee12e208825",
    "73b3ab9f3d43dd21",
    "4d699345d6f758c8",
    "d089be1449a4fef2",
    "e9e477b125049c51",
    "2932b149401f73d1",
    "9cd406a41aac0fcd",
]


@pytest.mark.parametrize("number", range(1, 11))
def test_scenario(workspace: Path, number: int) -> None:
    data = tomllib.loads((workspace / "answers.toml").read_text(encoding="utf-8"))
    entry = data.get(f"scenario-{number}", {})
    component = str(entry.get("component", "")).strip().lower()
    assert component in COMPONENTS, f"scenario {number}: choose a component from the README's list"
    found = hashlib.sha256(f"i11-lab1:{number}:{component}".encode()).hexdigest()[:16]
    assert found == FINGERPRINTS[number - 1], f"scenario {number}: {component} isn't it. What was the last good step?"
    evidence = str(entry.get("evidence", "")).strip()
    assert len(evidence) >= 20, f"scenario {number}: write down the evidence that convinced you"


def test_live_healthy(kube, workspace: Path) -> None:  # type: ignore[no-untyped-def]
    done = subprocess.run(
        [sys.executable, str(workspace / "exam.py"), "check"], capture_output=True, text=True, timeout=600, check=False
    )
    assert done.returncode == 0, done.stdout + done.stderr

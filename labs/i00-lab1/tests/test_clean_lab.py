"""Checks for i00-lab1: the variables file, the kind config, and (live) an isolated two-node cluster."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

import kubelab

NAMES = ("COLIMA_PROFILE", "DOCKER_CONTEXT", "DOCKER_HOST", "KUBECONFIG", "PRACTICUM_CONTEXT")


def load_env(workspace: Path) -> dict[str, str]:
    """Source the learner's file in a clean shell where DOCKER_HOST is set, and return what a child process sees."""
    path = workspace / "internals.env"
    assert path.is_file(), "internals.env is missing"
    shell = shutil.which("bash")
    if shell is None:
        pytest.skip("bash is needed to check internals.env")
    done = subprocess.run(
        [shell, "--noprofile", "--norc", "-c", 'set -e; source "$1"; env -0', "bash", str(path)],
        env={"PATH": "/usr/bin:/bin", "HOME": "/home/learner", "DOCKER_HOST": "unix:///somewhere-else.sock"},
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert done.returncode == 0, f"sourcing internals.env failed: {done.stderr.strip()}"
    pairs = (item.split("=", 1) for item in done.stdout.split("\0") if "=" in item)
    return {name: value for name, value in pairs if name in NAMES}


def config(workspace: Path) -> dict[str, Any]:
    path = workspace / "kind-internals.yaml"
    assert path.is_file(), "kind-internals.yaml is missing"
    docs = kubelab.load_manifests(path.read_text(encoding="utf-8"))
    assert len(docs) == 1, "kind-internals.yaml should hold exactly one document"
    return docs[0]


def test_colima_profile(workspace: Path) -> None:
    assert load_env(workspace).get("COLIMA_PROFILE") == "internals", "export COLIMA_PROFILE as internals"


def test_docker_context(workspace: Path) -> None:
    value = load_env(workspace).get("DOCKER_CONTEXT")
    assert value == "colima-internals", "export DOCKER_CONTEXT: Colima puts its own name and a dash before the profile"


def test_docker_host_is_unset(workspace: Path) -> None:
    assert "DOCKER_HOST" not in load_env(workspace), "unset DOCKER_HOST, or it will override DOCKER_CONTEXT"


def test_kubeconfig(workspace: Path) -> None:
    value = load_env(workspace).get("KUBECONFIG", "")
    assert "~" not in value, "use $HOME: a quoted ~ isn't expanded"
    assert value == "/home/learner/.kube/internals.config", "export KUBECONFIG as $HOME/.kube/internals.config"


def test_practicum_context(workspace: Path) -> None:
    value = load_env(workspace).get("PRACTICUM_CONTEXT")
    assert value == "kind-internals", "export PRACTICUM_CONTEXT: kind puts its own name and a dash before the cluster"


def test_kind_config(workspace: Path) -> None:
    cfg = config(workspace)
    problems = kubelab.check_kind_config(cfg)
    assert problems == [], "; ".join(problems)
    assert cfg.get("name") == "internals", "name the cluster internals"
    assert kubelab.node_roles(cfg) == ["control-plane", "worker"], "one control-plane node, then one worker"
    assert kubelab.port_mappings(cfg) == [], "this cluster needs no port mappings"


def test_live_isolated_cluster(kube) -> None:  # type: ignore[no-untyped-def]
    contexts = kube("config", "get-contexts", "-o", "name").stdout.split()
    assert contexts == ["kind-internals"], f"kubectl sees {contexts}; load internals.env in this terminal first"
    nodes = json.loads(kube("get", "nodes", "-o", "json").stdout)["items"]
    assert sorted(n["metadata"]["name"] for n in nodes) == ["internals-control-plane", "internals-worker"]
    for node in nodes:
        ready = [c["status"] for c in node["status"]["conditions"] if c["type"] == "Ready"]
        assert ready == ["True"], f"{node['metadata']['name']} is not Ready"

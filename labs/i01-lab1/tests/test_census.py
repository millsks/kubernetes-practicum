"""Checks for i01-lab1: parsing ss output, classifying Pods, the experiment answers, and (live) the real cluster."""

import importlib.util
import json
import tomllib
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

SS = """\
State  Recv-Q Send-Q Local Address:Port  Peer Address:PortProcess
LISTEN 0      4096      127.0.0.11:43157      0.0.0.0:*
LISTEN 0      4096         0.0.0.0:6443       0.0.0.0:*    users:(("kube-apiserver",pid=697,fd=5))
LISTEN 0      4096         0.0.0.0:10250      0.0.0.0:*    users:(("kubelet",pid=827,fd=11))
LISTEN 0      4096      172.18.0.3:2379       0.0.0.0:*    users:(("etcd",pid=776,fd=9))
LISTEN 0      4096       127.0.0.1:10259      0.0.0.0:*    users:(("kube-scheduler",pid=703,fd=5))
LISTEN 0      4096       127.0.0.1:2379       0.0.0.0:*    users:(("etcd",pid=776,fd=8))
"""


def pod(name: str, owner: str | None = None, namespace: str = "kube-system") -> dict[str, Any]:
    meta: dict[str, Any] = {"name": name, "namespace": namespace}
    if owner:
        meta["ownerReferences"] = [{"kind": owner, "name": "x"}]
    return {"metadata": meta, "spec": {}}


@pytest.fixture
def lab(workspace: Path) -> ModuleType:
    path = workspace / "census.py"
    assert path.is_file(), "census.py is missing"
    spec = importlib.util.spec_from_file_location("census_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_listeners(lab: ModuleType) -> None:
    assert lab.listeners(SS) == [
        {"process": "etcd", "address": "127.0.0.1", "port": 2379, "local": True},
        {"process": "etcd", "address": "172.18.0.3", "port": 2379, "local": False},
        {"process": "kube-apiserver", "address": "0.0.0.0", "port": 6443, "local": False},
        {"process": "kubelet", "address": "0.0.0.0", "port": 10250, "local": False},
        {"process": "kube-scheduler", "address": "127.0.0.1", "port": 10259, "local": True},
    ]


def test_listeners_without_header(lab: ModuleType) -> None:
    body = SS.split("\n", 1)[1]
    assert lab.listeners(body) == lab.listeners(SS), "the header line is optional"


def test_listeners_ports_sort_as_numbers(lab: ModuleType) -> None:
    ports = [e["port"] for e in lab.listeners(SS)]
    assert ports == sorted(ports), "sort ports as numbers, so 6443 comes before 10250"


def test_listeners_ipv6(lab: ModuleType) -> None:
    text = (
        'LISTEN 0 4096 [::1]:2381 [::]:* users:(("etcd",pid=1,fd=3))\n'
        'LISTEN 0 4096 *:6443 *:* users:(("kube-apiserver",pid=2,fd=3))\n'
    )
    assert lab.listeners(text) == [
        {"process": "etcd", "address": "::1", "port": 2381, "local": True},
        {"process": "kube-apiserver", "address": "*", "port": 6443, "local": False},
    ]


def test_listeners_removes_duplicates(lab: ModuleType) -> None:
    line = 'LISTEN 0 4096 0.0.0.0:6443 0.0.0.0:* users:(("kube-apiserver",pid=2,fd=3))\n'
    assert len(lab.listeners(line * 2)) == 1


def test_exposed(lab: ModuleType) -> None:
    entries = [
        {"process": "kubelet", "address": "0.0.0.0", "port": 10250, "local": False},
        {"process": "etcd", "address": "127.0.0.1", "port": 2379, "local": True},
        {"process": "etcd", "address": "172.18.0.3", "port": 2379, "local": False},
        {"process": "kube-scheduler", "address": "127.0.0.1", "port": 10259, "local": True},
        {"process": "kubelet", "address": "172.18.0.3", "port": 10250, "local": False},
    ]
    assert lab.exposed(entries) == [2379, 10250], "2379 is exposed because one of its two addresses isn't local"


@pytest.mark.parametrize(
    ("owner", "expected"),
    [("Node", "kubelet"), ("DaemonSet", "daemonset"), ("ReplicaSet", "replicaset"), (None, "nothing"), ("Job", "job")],
)
def test_keeper(lab: ModuleType, owner: str | None, expected: str) -> None:
    assert lab.keeper(pod("p", owner)) == expected


def test_census(lab: ModuleType) -> None:
    pods = [
        pod("kube-proxy-b", "DaemonSet"),
        pod("etcd-internals-control-plane", "Node"),
        pod("kube-proxy-a", "DaemonSet"),
        pod("traced", None, "default"),
    ]
    assert lab.census(pods) == {
        "daemonset": ["kube-system/kube-proxy-a", "kube-system/kube-proxy-b"],
        "kubelet": ["kube-system/etcd-internals-control-plane"],
        "nothing": ["default/traced"],
    }


@pytest.mark.parametrize(
    ("key", "expected", "hint"),
    [
        ("static_pod_folder", {"/etc/kubernetes/manifests"}, "look for staticPodPath in the kubelet's config"),
        ("starts_the_kubelet", {"systemd"}, "find the kubelet's parent with ps"),
        ("etcd_client", {"kube-apiserver", "api server", "apiserver"}, "who has a certificate from etcd's CA?"),
        ("mirror_delete_new_container", {"no"}, "compare the container ID in crictl ps before and after"),
        ("no_scheduler_status", {"pending"}, "read the STATUS column in experiment 1"),
        ("no_apiserver_containers_running", {"yes"}, "run crictl ps on the worker in experiment 3"),
        ("no_kubelet_node_status", {"notready"}, "watch the nodes for about a minute in experiment 4"),
    ],
)
def test_answers(workspace: Path, key: str, expected: set[str], hint: str) -> None:
    data = tomllib.loads((workspace / "answers.toml").read_text(encoding="utf-8"))
    value = " ".join(str(data.get(key, "")).lower().split()).rstrip("/")
    assert value in expected, f"{key}: {hint}"


def test_controller_answer(workspace: Path) -> None:
    data = tomllib.loads((workspace / "answers.toml").read_text(encoding="utf-8"))
    assert data.get("no_controller_replicasets") == 0, "no_controller_replicasets: who creates ReplicaSets?"


def test_live_census(kube, lab: ModuleType) -> None:  # type: ignore[no-untyped-def]
    pods = json.loads(kube("get", "pods", "-A", "-o", "json").stdout)["items"]
    found = lab.census(pods)
    parts = ("etcd", "kube-apiserver", "kube-controller-manager", "kube-scheduler")
    static = found.get("kubelet", [])
    missing = [p for p in parts if not any(name.startswith(f"kube-system/{p}-") for name in static)]
    assert missing == [], f"not found as static Pods: {missing}. Did you move every manifest back?"
    assert any("/kube-proxy-" in name for name in found.get("daemonset", [])), "kube-proxy should be a DaemonSet"

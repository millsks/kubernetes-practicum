"""Checks for i08-lab1: routes, paths, missing routes, and (live) every Pod in your cluster."""

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

ROUTES = """\
default via 172.18.0.1 dev eth0
10.244.0.0/24 via 172.18.0.2 dev eth0
10.244.1.16 dev veth91bb0215 scope host
10.244.1.17 dev veth622789a9 scope host

172.18.0.0/16 dev eth0 proto kernel scope link src 172.18.0.3
"""
CP = {"name": "cp", "cidr": "10.244.0.0/24", "ip": "172.18.0.2"}
WORKER = {"name": "w", "cidr": "10.244.1.0/24", "ip": "172.18.0.3"}
NODES = [CP, WORKER]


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
    return load(workspace / "netmap.py")


def test_parse_routes(lab: ModuleType) -> None:
    assert lab.parse_routes(ROUTES) == [
        {"to": "0.0.0.0/0", "via": "172.18.0.1", "dev": "eth0"},
        {"to": "10.244.0.0/24", "via": "172.18.0.2", "dev": "eth0"},
        {"to": "10.244.1.16/32", "via": None, "dev": "veth91bb0215"},
        {"to": "10.244.1.17/32", "via": None, "dev": "veth622789a9"},
        {"to": "172.18.0.0/16", "via": None, "dev": "eth0"},
    ]


def test_lookup(lab: ModuleType) -> None:
    routes = lab.parse_routes(ROUTES)
    assert lab.lookup(routes, "10.244.1.17")["dev"] == "veth622789a9"
    assert lab.lookup(routes, "10.244.0.9")["via"] == "172.18.0.2"
    assert lab.lookup(routes, "10.96.0.10")["to"] == "0.0.0.0/0"
    assert lab.lookup(list(reversed(routes)), "10.244.0.9")["via"] == "172.18.0.2", "the order doesn't matter"
    assert lab.lookup(routes[1:], "8.8.8.8") is None


def test_path(lab: ModuleType) -> None:
    assert lab.path("10.244.1.16", "10.244.1.16", NODES) == ["loopback"]
    assert lab.path("10.244.1.16", "10.244.1.17", NODES) == ["veth on w", "veth on w"]
    assert lab.path("10.244.1.16", "10.244.0.9", NODES) == ["veth on w", "w to cp", "veth on cp"]


def test_path_unknown(lab: ModuleType) -> None:
    with pytest.raises(ValueError):
        lab.path("10.244.1.16", "10.96.0.10", NODES)


def test_missing_routes(lab: ModuleType) -> None:
    routes = lab.parse_routes(ROUTES)
    assert lab.missing_routes(WORKER, NODES, routes) == []
    broken = [r for r in routes if r["to"] != "10.244.0.0/24"]
    assert lab.missing_routes(WORKER, NODES, broken) == ["cp"], "the default route sends it the wrong way"
    third = {"name": "a", "cidr": "10.244.2.0/24", "ip": "172.18.0.4"}
    assert lab.missing_routes(WORKER, [*NODES, third], broken) == ["a", "cp"]


def test_missing_routes_wrong_target(lab: ModuleType) -> None:
    text = ROUTES.replace("via 172.18.0.2", "via 172.18.0.9")
    assert lab.missing_routes(WORKER, NODES, lab.parse_routes(text)) == ["cp"]


def test_live_pods(kube, lab: ModuleType) -> None:  # type: ignore[no-untyped-def]
    nodes = []
    for item in json.loads(kube("get", "nodes", "-o", "json").stdout)["items"]:
        address = next(a["address"] for a in item["status"]["addresses"] if a["type"] == "InternalIP")
        nodes.append({"name": item["metadata"]["name"], "cidr": item["spec"]["podCIDR"], "ip": address})
    pods = json.loads(kube("get", "pods", "-A", "-o", "json").stdout)["items"]
    own_ip = [p for p in pods if not p["spec"].get("hostNetwork") and p["status"].get("podIP")]
    assert len(own_ip) >= 2, "no Pods with their own IP found"
    for pod in own_ip:
        ip, node = pod["status"]["podIP"], pod["spec"]["nodeName"]
        target = next(p for p in own_ip if p is not pod)["status"]["podIP"]
        assert lab.path(ip, target, nodes)[0] == f"veth on {node}", pod["metadata"]["name"]

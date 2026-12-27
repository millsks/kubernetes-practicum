"""Checks for i09-lab1: following Service rules, spotting stale ones, and (live) your cluster's DNS Service."""

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

RULES = """\
*nat
:KUBE-SERVICES - [0:0]
-A KUBE-SERVICES -d 10.96.0.20/32 -p tcp -m comment --comment "default/web:alt cluster IP" -m tcp --dport 8080 -j KUBE-SVC-ALT
-A KUBE-SERVICES -d 10.96.0.20/32 -p tcp -m comment --comment "default/web cluster IP" -m tcp --dport 80 -j KUBE-SVC-WEB
-A KUBE-SERVICES -d 10.96.0.21/32 -p udp -m comment --comment "default/dns cluster IP" -m udp --dport 80 -j KUBE-SVC-UDP
-A KUBE-SVC-WEB ! -s 10.244.0.0/16 -d 10.96.0.20/32 -p tcp -m comment --comment "default/web cluster IP" -m tcp --dport 80 -j KUBE-MARK-MASQ
-A KUBE-SVC-WEB -m comment --comment "default/web -> 10.244.0.9:80" -m statistic --mode random --probability 0.33333333349 -j KUBE-SEP-A
-A KUBE-SVC-WEB -m comment --comment "default/web -> 10.244.1.7:80" -m statistic --mode random --probability 0.50000000000 -j KUBE-SEP-B
-A KUBE-SVC-WEB -m comment --comment "default/web -> 10.244.1.8:80" -j KUBE-SEP-C
-A KUBE-SVC-ALT -m comment --comment "default/web:alt -> 10.244.0.9:9090" -j KUBE-SEP-D
-A KUBE-SEP-A -s 10.244.0.9/32 -m comment --comment "default/web" -j KUBE-MARK-MASQ
-A KUBE-SEP-A -p tcp -m comment --comment "default/web" -m tcp -j DNAT --to-destination 10.244.0.9:80
-A KUBE-SEP-B -p tcp -m comment --comment "default/web" -m tcp -j DNAT --to-destination 10.244.1.7:80
-A KUBE-SEP-C -p tcp -m comment --comment "default/web" -m tcp -j DNAT --to-destination 10.244.1.8:80
-A KUBE-SEP-D -p tcp -m comment --comment "default/web:alt" -m tcp -j DNAT --to-destination 10.244.0.9:9090
COMMIT
"""
WEB = ["10.244.0.9:80", "10.244.1.7:80", "10.244.1.8:80"]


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
    return load(workspace / "tracer.py")


def test_trace_equal_shares(lab: ModuleType) -> None:
    assert lab.trace(RULES, "10.96.0.20", 80) == dict.fromkeys(WEB, 0.333)


def test_trace_exact_port(lab: ModuleType) -> None:
    assert lab.trace(RULES, "10.96.0.20", 8080) == {"10.244.0.9:9090": 1.0}


def test_trace_uneven(lab: ModuleType) -> None:
    text = RULES.replace("0.33333333349", "0.20000000000")
    assert lab.trace(text, "10.96.0.20", 80) == {"10.244.0.9:80": 0.2, "10.244.1.7:80": 0.4, "10.244.1.8:80": 0.4}


def test_trace_nothing(lab: ModuleType) -> None:
    assert lab.trace(RULES, "10.96.0.99", 80) == {}
    assert lab.trace(RULES, "10.96.0.21", 80) == {}, "that Service is UDP"


def test_verdict_ok(lab: ModuleType) -> None:
    assert lab.verdict(RULES, "10.96.0.20", 80, list(reversed(WEB))) == "ok"


def test_verdict_no_endpoints(lab: ModuleType) -> None:
    reject = (
        '-A KUBE-SERVICES -d 10.96.0.30/32 -p tcp -m comment --comment "default/x has no endpoints" '
        "-m tcp --dport 80 -j REJECT --reject-with icmp-port-unreachable\n"
    )
    assert lab.verdict(RULES + reject, "10.96.0.30", 80, []) == "no endpoints"
    late = lab.verdict(RULES + reject, "10.96.0.30", 80, ["10.244.1.9:80"])
    assert late == "stale: missing 10.244.1.9:80; dead none", "the rules still reject, but a Pod exists now"


def test_verdict_unknown(lab: ModuleType) -> None:
    assert lab.verdict(RULES, "10.96.0.99", 80, ["10.244.1.9:80"]) == "unknown service"


def test_verdict_stale(lab: ModuleType) -> None:
    now = ["10.244.1.8:80", "10.244.1.20:80", "10.244.1.19:80"]
    assert lab.verdict(RULES, "10.96.0.20", 80, now) == (
        "stale: missing 10.244.1.19:80, 10.244.1.20:80; dead 10.244.0.9:80, 10.244.1.7:80"
    )


def test_live_dns_service(kube, lab: ModuleType) -> None:  # type: ignore[no-untyped-def]
    system = ("-n", "kube-system")
    rules = kube(*system, "exec", "daemonset/kube-proxy", "--", "iptables-save").stdout
    if "KUBE-SVC-" not in rules:
        pytest.skip("kube-proxy isn't in iptables mode")
    address = kube(*system, "get", "service", "kube-dns", "-o", "jsonpath={.spec.clusterIP}").stdout
    slices = kube(*system, "get", "endpointslice", "-l", "kubernetes.io/service-name=kube-dns", "-o", "json").stdout
    ready = [
        f"{ip}:53"
        for item in json.loads(slices)["items"]
        for endpoint in item["endpoints"] or []
        if endpoint["conditions"].get("ready")
        for ip in endpoint["addresses"]
    ]
    assert ready, "CoreDNS has no ready endpoints"
    shares = lab.trace(rules, address, 53)
    assert set(shares) == set(ready)
    assert sum(shares.values()) == pytest.approx(1, abs=0.01)
    assert lab.verdict(rules, address, 53, ready) == "ok"

"""Checks for i02-lab1: a hardened, resource-limited OCI runtime config."""

import json
from pathlib import Path
from typing import Any

import pytest

NAMESPACES = {"pid", "network", "ipc", "uts", "mount"}


@pytest.fixture
def config(workspace: Path) -> dict[str, Any]:
    path = workspace / "config.json"
    assert path.is_file(), "config.json is missing"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        pytest.fail(f"config.json isn't valid JSON: {exc}")
    assert isinstance(data, dict), "config.json must hold one object"
    return data


def test_command(config: dict[str, Any]) -> None:
    process = config["process"]
    assert process.get("args") == ["sleep", "600"], "run sleep 600, with each word as its own list item"
    assert process.get("terminal", False) is False, "turn the terminal off"


def test_user(config: dict[str, Any]) -> None:
    user = config["process"].get("user", {})
    assert (user.get("uid"), user.get("gid")) == (1000, 1000), "run as user 1000 and group 1000"


def test_no_capabilities(config: dict[str, Any]) -> None:
    sets = config["process"].get("capabilities") or {}
    left = {name: caps for name, caps in sets.items() if caps}
    assert left == {}, f"these sets still have capabilities: {sorted(left)}"


def test_no_new_privileges(config: dict[str, Any]) -> None:
    assert config["process"].get("noNewPrivileges") is True, "keep noNewPrivileges on"


def test_root(config: dict[str, Any]) -> None:
    assert config.get("root") == {"path": "rootfs", "readonly": True}, "a read-only root filesystem at rootfs"


def test_hostname(config: dict[str, Any]) -> None:
    assert config.get("hostname") == "handmade"


def test_namespaces(config: dict[str, Any]) -> None:
    entries = config["linux"]["namespaces"]
    missing = NAMESPACES - {e.get("type") for e in entries}
    assert missing == set(), f"missing namespaces: {sorted(missing)}"
    joined = [e["type"] for e in entries if e.get("path")]
    assert joined == [], f"these join an existing namespace instead of making a new one: {joined}"


def test_memory(config: dict[str, Any]) -> None:
    limit = config["linux"].get("resources", {}).get("memory", {}).get("limit")
    assert limit == 64 * 1024 * 1024, "64 MiB, written in bytes"


def test_cpu(config: dict[str, Any]) -> None:
    cpu = config["linux"].get("resources", {}).get("cpu", {})
    assert cpu.get("period") == 100_000, "set the period to 100000 microseconds"
    assert cpu.get("quota") == 50_000, "half a CPU is half of the period"


def test_pids(config: dict[str, Any]) -> None:
    assert config["linux"].get("resources", {}).get("pids", {}).get("limit") == 32, "at most 32 processes"


def test_cgroup_path(config: dict[str, Any]) -> None:
    assert config["linux"].get("cgroupsPath") == "/handmade", "name the cgroup so you can find it"


def test_kernel_files_stay_hidden(config: dict[str, Any]) -> None:
    destinations = {m.get("destination") for m in config.get("mounts", [])}
    assert {"/proc", "/dev", "/sys"} <= destinations, "keep the mounts that runc spec wrote"
    assert "/proc/kcore" in config["linux"].get("maskedPaths", []), "keep maskedPaths as runc spec wrote it"
    assert "/proc/sys" in config["linux"].get("readonlyPaths", []), "keep readonlyPaths as runc spec wrote it"

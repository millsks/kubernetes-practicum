"""Break a practice cluster on purpose, and check whether it's healthy. Provided; you don't edit this.

Usage: python exam.py start N | check | reset N | status | reveal N

It only ever touches the kind cluster called "internals". Reading scenarios.dat, or running "reveal", spoils the exam.
"""

import base64
import json
import subprocess
import sys
import time
from pathlib import Path

CONTEXT = "kind-internals"
NODES = ("internals-control-plane", "internals-worker")
HERE = Path(__file__).resolve().parent
ACTIVE = HERE / ".active"
APP = """
apiVersion: v1
kind: Namespace
metadata: {name: exam}
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: shop, namespace: exam}
spec:
  replicas: 2
  selector: {matchLabels: {app: shop}}
  template:
    metadata: {labels: {app: shop}}
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          readinessProbe: {httpGet: {path: /, port: 80}}
---
apiVersion: v1
kind: Service
metadata: {name: shop, namespace: exam}
spec:
  selector: {app: shop}
  ports: [{port: 80, targetPort: 80}]
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: buyer, namespace: exam}
spec:
  replicas: 1
  selector: {matchLabels: {app: buyer}}
  template:
    metadata: {labels: {app: buyer}}
    spec:
      terminationGracePeriodSeconds: 1
      containers:
        - {name: sh, image: "busybox:1.36", command: [sleep, "360000"]}
"""
PROBE = """
apiVersion: apps/v1
kind: Deployment
metadata: {name: NAME, namespace: exam}
spec:
  replicas: 1
  selector: {matchLabels: {app: NAME}}
  template:
    metadata: {labels: {app: NAME, probe: "true"}}
    spec:
      terminationGracePeriodSeconds: 1
      containers:
        - name: web
          image: nginx:1.27-alpine
        - {name: sh, image: "busybox:1.36", command: [sleep, "3600"]}
---
apiVersion: v1
kind: Service
metadata: {name: NAME, namespace: exam, labels: {probe: "true"}}
spec:
  selector: {app: NAME}
  ports: [{port: 80, targetPort: 80}]
"""


class Unhealthy(Exception):
    """A check failed. The message says what, not why."""


def run(command, stdin=None, timeout=150):
    """Run one allowed command and return the finished process."""
    if command[0] == "kubectl":
        command = ["kubectl", "--context", CONTEXT, *command[1:]]
    elif command[:2] != ["docker", "exec"] or command[2] not in NODES:
        raise SystemExit(f"refusing to run: {' '.join(command)}")
    try:
        return subprocess.run(command, input=stdin, capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(command, 124, "", "timed out")


def kubectl(*args, stdin=None, timeout=30):
    return run(["kubectl", *args], stdin=stdin, timeout=timeout)


def guard():
    """Refuse to run unless kubectl points at the practice cluster."""
    done = subprocess.run(["kubectl", "config", "current-context"], capture_output=True, text=True, check=False)
    found = done.stdout.strip()
    if found != CONTEXT:
        raise SystemExit(f"kubectl points at {found or 'nothing'}, not {CONTEXT}. Load internals.env first.")


def scenarios():
    return json.loads(base64.b64decode((HERE / "scenarios.dat").read_text(encoding="utf-8")))


def pick(argv):
    found = scenarios()
    try:
        number = int(argv[0])
        assert 1 <= number <= len(found)
    except (IndexError, ValueError, AssertionError):
        raise SystemExit(f"choose a scenario from 1 to {len(found)}") from None
    return number, found[number - 1]


def until(seconds, attempt):
    """Repeat attempt() until it returns something true, or time runs out."""
    deadline = time.monotonic() + seconds
    while True:
        result = attempt()
        if result or time.monotonic() > deadline:
            return result
        time.sleep(2)


def setup():
    """Create the shop once. Never change it afterwards, or a check could repair a fault."""
    if kubectl("get", "namespace", "exam").returncode == 0:
        return
    print("setting up the shop in the namespace exam...")
    done = kubectl("apply", "-f", "-", stdin=APP)
    if done.returncode != 0:
        raise Unhealthy(f"couldn't create the shop: {done.stderr.strip()}")
    for name in ("shop", "buyer"):
        done = kubectl("-n", "exam", "rollout", "status", f"deployment/{name}", "--timeout=180s", timeout=200)
        if done.returncode != 0:
            raise Unhealthy(f"the {name} Deployment didn't become ready")


def fetch(target, url):
    """Fetch a page from inside a Pod and tell whether it worked."""
    done = kubectl("-n", "exam", "exec", target, "-c", "sh", "--", "wget", "-qO-", "-T", "3", url)
    return "nginx" in done.stdout


def verify():
    """Walk the whole chain, from the API server to a name lookup in a brand-new Pod."""
    if not until(60, lambda: kubectl("get", "--raw", "/readyz", timeout=10).stdout.strip() == "ok"):
        raise Unhealthy("the API server doesn't answer")
    setup()

    def ready():
        done = kubectl("get", "nodes", "-o", "json")
        items = json.loads(done.stdout)["items"] if done.returncode == 0 else []
        states = [c["status"] for n in items for c in n["status"]["conditions"] if c["type"] == "Ready"]
        return states == ["True"] * len(NODES)

    if not until(60, ready):
        raise Unhealthy("not every node is Ready")
    print("nodes are Ready; starting something new...")
    name = f"probe-{int(time.time()) % 100000}"
    try:
        done = kubectl("apply", "-f", "-", stdin=PROBE.replace("NAME", name))
        if done.returncode != 0:
            raise Unhealthy("a new Deployment and Service weren't accepted")
        done = kubectl("-n", "exam", "rollout", "status", f"deployment/{name}", "--timeout=90s", timeout=100)
        if done.returncode != 0:
            raise Unhealthy("a new Deployment didn't get a running Pod within 90 seconds")
        print("a new Pod runs; trying the network...")
        probe = f"deployment/{name}"
        address = kubectl("-n", "exam", "get", "service", name, "-o", "jsonpath={.spec.clusterIP}").stdout
        if not until(30, lambda: fetch(probe, f"http://{address}")):
            raise Unhealthy("a new Service doesn't answer on its ClusterIP")
        if not until(90, lambda: fetch(probe, f"http://{name}")):
            raise Unhealthy("a new Pod can't reach a new Service by name")
        for client in (probe, "deployment/buyer"):
            if not until(20, lambda c=client: fetch(c, "http://shop")):
                raise Unhealthy(f"{client.split('/')[1]} can't reach the shop at http://shop")
    finally:
        kubectl("-n", "exam", "delete", "deployment,service", "-l", "probe=true", "--wait=false")
        kubectl("-n", "exam", "delete", "deployment", name, "--ignore-not-found", "--wait=false")


def apply_steps(steps):
    for step in steps:
        done = run(step["cmd"], step.get("stdin"))
        if done.returncode != 0:
            raise SystemExit(f"a step failed, so the cluster may be in an unexpected state:\n{done.stderr.strip()}")


def main(argv):
    command = argv[0] if argv else ""
    active = ACTIVE.read_text(encoding="utf-8").strip() if ACTIVE.exists() else ""
    if command == "status":
        print(f"scenario {active} is active" if active else "no scenario is active")
    elif command == "reveal":
        print(json.dumps(pick(argv[1:])[1], indent=2))
    elif command == "check":
        guard()
        try:
            verify()
        except Unhealthy as exc:
            print(f"NOT HEALTHY: {exc}")
            return 1
        ACTIVE.unlink(missing_ok=True)
        print("HEALTHY: the whole chain works" + (f". Write down scenario {active}." if active else ""))
    elif command == "start":
        number, scenario = pick(argv[1:])
        guard()
        if active:
            raise SystemExit(f"scenario {active} is still active: repair it and run check, or run reset {active}")
        try:
            setup()
        except Unhealthy as exc:
            raise SystemExit(f"the cluster isn't healthy yet: {exc}") from None
        ACTIVE.write_text(str(number), encoding="utf-8")
        apply_steps(scenario["break"])
        print("giving the fault time to take hold...")
        time.sleep(30)
        print(f'\nScenario {number}. The complaint:\n\n  "{scenario["complaint"]}"\n')
    elif command == "reset":
        number, scenario = pick(argv[1:])
        guard()
        if active != str(number):
            raise SystemExit(f"scenario {number} isn't active")
        apply_steps(scenario["fix"])
        ACTIVE.unlink(missing_ok=True)
        print("undone. Give it a minute, then run check.")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

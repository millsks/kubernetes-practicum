"""Run scheduler.py against a cluster, for Pods with schedulerName: tiny-scheduler. Provided; you don't edit this.

Usage: python runner.py [--once] [--namespace NS]
"""

import argparse
import json
import subprocess
import time

from scheduler import choose, reasons

NAME = "tiny-scheduler"


def kubectl(*args, body=None):
    """Run kubectl and return its output, or raise with its error message."""
    text = None if body is None else json.dumps(body)
    done = subprocess.run(["kubectl", *args], input=text, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip())
    return done.stdout


def items(*args):
    return json.loads(kubectl("get", *args, "-o", "json"))["items"]


def bind(pod, node):
    """Send the one API call that places a Pod."""
    meta = pod["metadata"]
    body = {
        "apiVersion": "v1",
        "kind": "Binding",
        "metadata": {"name": meta["name"], "namespace": meta["namespace"]},
        "target": {"apiVersion": "v1", "kind": "Node", "name": node},
    }
    kubectl("create", "--raw", f"/api/v1/namespaces/{meta['namespace']}/pods/{meta['name']}/binding", "-f", "-", body=body)


def one_pass(namespace):
    nodes, pods = items("nodes"), items("pods", "-A")
    for pod in pods:
        meta, spec = pod["metadata"], pod["spec"]
        mine = spec.get("schedulerName") == NAME and not spec.get("nodeName") and not meta.get("deletionTimestamp")
        if not mine or (namespace and meta["namespace"] != namespace):
            continue
        label = f"{meta['namespace']}/{meta['name']}"
        node = choose(pod, nodes, pods)
        if node is None:
            why = "; ".join(f"{n['metadata']['name']}: {', '.join(reasons(pod, n, pods))}" for n in nodes)
            print(f"{label}: no node fits ({why})", flush=True)
            continue
        bind(pod, node)
        spec["nodeName"] = node  # count it for the next Pod in this pass
        print(f"{label}: placed on {node}", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="make one pass and exit")
    parser.add_argument("--namespace", "-n", help="only this namespace (default: all)")
    args = parser.parse_args()
    while True:
        try:
            one_pass(args.namespace)
        except RuntimeError as exc:
            if args.once:
                raise
            print(f"will retry: {exc}", flush=True)
        if args.once:
            return
        time.sleep(3)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass

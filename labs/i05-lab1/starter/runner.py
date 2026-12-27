"""Connect controller.py to a cluster: list, watch, queue names, reconcile, retry. Provided; you don't edit this.

Usage: python runner.py [--once] [--namespace NS]
"""

import argparse
import json
import queue
import subprocess
import threading
import time

from controller import reconcile


def kubectl(*args, body=None):
    """Run kubectl and return the finished process."""
    text = None if body is None else json.dumps(body)
    return subprocess.run(["kubectl", *args], input=text, capture_output=True, text=True, check=False)


def fetch(kind, namespace, name):
    """Return one object, or None if it doesn't exist."""
    done = kubectl("get", kind, name, "-n", namespace, "--ignore-not-found", "-o", "json")
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip())
    return json.loads(done.stdout) if done.stdout.strip() else None


def handle(namespace, name):
    """Bring one Greeting's ConfigMap into line. Raises on failure, so the caller can retry."""
    greeting = fetch("greetings.practicum.dev", namespace, name)
    if greeting is None:
        return
    action, obj = reconcile(greeting, fetch("configmap", namespace, f"{name}-greeting"))
    if action == "refuse":
        print(f"{namespace}/{name}: {name}-greeting belongs to someone else, leaving it alone", flush=True)
    if action not in ("create", "update"):
        return
    # "replace" sends the resourceVersion, so a stale copy is refused with a 409 and we try again.
    done = kubectl("create" if action == "create" else "replace", "-f", "-", body=obj)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip())
    print(f"{namespace}/{name}: {action}d {name}-greeting", flush=True)


def scope(namespace):
    return ["-n", namespace] if namespace else ["-A"]


def list_greetings(namespace):
    """Return (namespace, name) for every Greeting."""
    done = kubectl("get", "greetings.practicum.dev", *scope(namespace), "-o", "json")
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip())
    return [(g["metadata"]["namespace"], g["metadata"]["name"]) for g in json.loads(done.stdout)["items"]]


def watch(kind, namespace, wake):
    """Wake the main loop for every change to one kind, and reconnect when the watch ends."""
    while True:
        command = ["kubectl", "get", kind, *scope(namespace), "--watch-only", "-o", "name"]
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) as process:
            for _ in process.stdout:
                wake.put(True)
        time.sleep(2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="reconcile everything once and exit")
    parser.add_argument("--namespace", "-n", help="only this namespace (default: all)")
    args = parser.parse_args()
    if args.once:
        for item in list_greetings(args.namespace):
            handle(*item)
        return
    wake = queue.Queue()
    for kind in ("greetings.practicum.dev", "configmaps"):
        threading.Thread(target=watch, args=(kind, args.namespace, wake), daemon=True).start()
    print("watching; press Ctrl-C to stop", flush=True)
    delay = 1
    while True:
        try:
            for item in list_greetings(args.namespace):
                handle(*item)
            delay = 1
            wait = 30  # look again regularly, even if no event arrives
        except RuntimeError as exc:
            print(f"retrying in {delay}s: {exc}", flush=True)
            wait, delay = delay, min(delay * 2, 60)
        try:
            wake.get(timeout=wait)
            while True:  # many events become one pass
                wake.get(timeout=0.2)
        except queue.Empty:
            pass


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass

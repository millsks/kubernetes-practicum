"""The decisions of tiny-scheduler. No network calls here: runner.py makes them."""


def requested(pod):
    """Return the (cpu, memory) that a Pod requests."""
    raise NotImplementedError


def used(node_name, pods):
    """Return the (cpu, memory) requested by the Pods on one node."""
    raise NotImplementedError


def reasons(pod, node, pods):
    """Return why this node can't run the Pod. An empty list means that it can."""
    raise NotImplementedError


def score(pod, node, pods):
    """Return 0 to 100. Higher is better."""
    raise NotImplementedError


def choose(pod, nodes, pods):
    """Return the best node's name, or None."""
    raise NotImplementedError

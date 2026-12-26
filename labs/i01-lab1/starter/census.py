"""Turn raw output from ss and kubectl into a map of the cluster."""


def listeners(ss_text):
    """Return listening sockets from ``ss -tlnp`` output, sorted by port and then address."""
    raise NotImplementedError


def exposed(entries):
    """Return the sorted, unique ports that other machines can reach."""
    raise NotImplementedError


def keeper(pod):
    """Return what keeps a Pod alive: kubelet, daemonset, replicaset, nothing, or another kind in lowercase."""
    raise NotImplementedError


def census(pods):
    """Return a dict from each keeper to a sorted list of namespace/name."""
    raise NotImplementedError

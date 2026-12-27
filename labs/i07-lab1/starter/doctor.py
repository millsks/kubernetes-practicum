"""Name the most likely problem with a node."""


def lease_age(lease, now):
    """Return the seconds since the Lease was renewed."""
    raise NotImplementedError


def diagnose(node, lease, now):
    """Return the first problem that matches, or "healthy"."""
    raise NotImplementedError

"""Answer operator questions from etcd's list of keys."""


def parse_key(key):
    """Split a /registry/ key into type, namespace, and name, or return None."""
    raise NotImplementedError


def count_by_type(keys):
    """Return (type, count) pairs, largest first."""
    raise NotImplementedError


def compare(snapshot, live):
    """Say which keys a restore brings back, and which it loses."""
    raise NotImplementedError


def backup_ok(info, now, max_age):
    """Return the sorted list of problems with a backup."""
    raise NotImplementedError

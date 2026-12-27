"""Explain the path between two Pods from node ranges and routing tables."""


def parse_routes(text):
    """Parse the output of ``ip route``."""
    raise NotImplementedError


def lookup(routes, ip):
    """Return the most specific matching route, or None."""
    raise NotImplementedError


def path(src, dst, nodes):
    """Return the steps between two Pod IPs."""
    raise NotImplementedError


def missing_routes(node, nodes, routes):
    """Return the names of nodes whose Pods this node can't reach."""
    raise NotImplementedError

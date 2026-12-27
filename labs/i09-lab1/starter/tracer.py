"""Follow a Service through the rules that kube-proxy wrote."""


def trace(rules, cluster_ip, port):
    """Return each Pod's share of new connections."""
    raise NotImplementedError


def verdict(rules, cluster_ip, port, endpoints):
    """Compare the rules with the EndpointSlices."""
    raise NotImplementedError

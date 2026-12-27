"""The decisions of the Greeting controller. No network calls here: runner.py makes them."""

LABEL = "app.kubernetes.io/managed-by"
MANAGER = "greeting-controller"


def desired(greeting):
    """Return the ConfigMap that should exist for this Greeting."""
    raise NotImplementedError


def reconcile(greeting, configmap):
    """Return (action, object), where action is create, update, refuse, or none."""
    raise NotImplementedError

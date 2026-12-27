"""What can this cluster survive, and what should you do next?"""


def can_write(total, alive):
    """Tell whether the members that are alive have quorum."""
    raise NotImplementedError


def after_split(groups):
    """Return the index of the group that can still write, or None."""
    raise NotImplementedError


def survives_zone_loss(layout):
    """Tell whether any single zone can be lost."""
    raise NotImplementedError


def next_step(total, alive, coming_back):
    """Return the right recovery."""
    raise NotImplementedError

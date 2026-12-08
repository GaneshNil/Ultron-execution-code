class Denied(PermissionError):
    """A request failed an application authority or scope check."""


class CapabilityUnavailable(Denied):
    """A registered action is unavailable in the current environment."""

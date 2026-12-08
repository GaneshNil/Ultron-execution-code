"""Compatibility hook for the previous runtime installer."""


def install_for_config(config, log=None):
    if log:
        log("Dependency changes require the separate local SETUP.bat workflow.")
    raise PermissionError("Runtime package installation is disabled.")

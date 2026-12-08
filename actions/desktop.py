"""Legacy entry point. The Live tool registry provides scoped replacements."""


def desktop_control(parameters, *args, **kwargs):
    raise PermissionError("Use the registered desktop or workspace operation. Host execution is disabled.")

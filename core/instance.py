"""Windows session-local instance guards scoped to the current account SID."""
import sys
from contextlib import contextmanager


def mutex_name(*, wake=False):
    import win32api
    import win32con
    import win32security
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    sid = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    prefix = "Local\\ULTRON-Wake-" if wake else "Local\\ULTRON-"
    return prefix + win32security.ConvertSidToStringSid(sid)


def acquire(*, wake=False):
    import win32api
    import win32event
    import winerror
    handle = win32event.CreateMutex(None, False, mutex_name(wake=True) if wake else mutex_name())
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        handle.Close()
        return None
    return handle



@contextmanager
def microphone_slot():
    if sys.platform != "win32":
        yield True
        return
    handle = acquire(wake=True)
    try:
        yield handle is not None
    finally:
        if handle is not None:
            handle.Close()

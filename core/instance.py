"""Windows session-local single instance, scoped to the current account SID."""
def mutex_name():
    import win32api
    import win32con
    import win32security
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    sid = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    return "Local\\ULTRON-" + win32security.ConvertSidToStringSid(sid)


def acquire():
    import win32event
    import win32api
    import winerror
    handle = win32event.CreateMutex(None, False, mutex_name())
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        handle.Close()
        return None
    return handle

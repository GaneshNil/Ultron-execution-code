"""Small fixed Windows desktop operations. No generated scripts or shell strings."""
import sys
from pathlib import Path
from urllib.parse import urlencode

from core.policy import Denied, _authority


def apply(req, args, authority=None):
    if authority is not _authority or sys.platform != "win32":
        raise Denied("Windows desktop adapter unavailable.")
    import win32api
    import win32con
    if req.operation == "open_app":
        import subprocess
        exe = {"notepad": "notepad.exe", "calculator": "calc.exe"}[args["app_name"]]
        path = Path(win32api.GetSystemDirectory()) / exe
        subprocess.Popen([str(path)], cwd=str(path.parent), close_fds=True)
    elif req.operation == "desktop_control":
        key = {"volume_up": 0xAF, "volume_down": 0xAE, "volume_mute": 0xAD}[args["action"]]
        win32api.keybd_event(key, 0, 0, 0)
        win32api.keybd_event(key, 0, win32con.KEYEVENTF_KEYUP, 0)
    else:
        import os
        op = req.operation
        if op in ("web_search", "weather_report"):
            query = args["query"] if op == "web_search" else "weather in " + args["city"]
            url = "https://www.google.com/search?" + urlencode({"q": query})
        elif op == "browser_control":
            url = {"google": "https://www.google.com/", "youtube": "https://www.youtube.com/",
                   "wikipedia": "https://www.wikipedia.org/"}[args["site"]]
        elif op == "youtube_video":
            url = "https://www.youtube.com/results?" + urlencode({"search_query": args["query"]})
        elif op == "flight_finder":
            url = "https://www.google.com/travel/flights?" + urlencode({"q": args["query"]})
        elif op == "send_message":
            url = "https://wa.me/" + args["phone"][1:] + "?" + urlencode({"text": args["message"]})
        else:
            raise Denied("Unsupported operation.")
        os.startfile(url)
        if op == "send_message":
            return "Opened message draft. The user must review and send."
    return "Request handed to Windows."

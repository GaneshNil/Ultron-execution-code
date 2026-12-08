"""Small fixed Windows desktop operations. No generated scripts or shell strings."""
import sys
from pathlib import Path
from urllib.parse import urlencode

from core.desktop_platform import DesktopPlatform
from core.errors import CapabilityUnavailable, Denied
from core.policy import _authority
from core.tools import OPERATIONS


class WindowsDesktop:
    def supports(self, capability):
        return sys.platform == "win32" and capability in {"app_launch", "volume", "approved_link"}

    def launch_app(self, app_name, authority=None):
        if authority is not _authority or sys.platform != "win32":
            raise Denied("Native action denied.")
        import subprocess

        import win32api

        exe = {"notepad": "notepad.exe", "calculator": "calc.exe"}[app_name]
        path = Path(win32api.GetSystemDirectory()) / exe
        subprocess.Popen([str(path)], cwd=str(path.parent), close_fds=True)

    def adjust_volume(self, action, authority=None):
        if authority is not _authority or sys.platform != "win32":
            raise Denied("Native action denied.")
        import win32api
        import win32con

        key = {"volume_up": 0xAF, "volume_down": 0xAE, "volume_mute": 0xAD}[action]
        win32api.keybd_event(key, 0, 0, 0)
        win32api.keybd_event(key, 0, win32con.KEYEVENTF_KEYUP, 0)

    def open_approved_link(self, url, authority=None):
        if authority is not _authority or sys.platform != "win32":
            raise Denied("Native action denied.")
        import os

        os.startfile(url)


def apply(req, args, authority=None, *, platform: DesktopPlatform | None = None):
    if authority is not _authority:
        raise Denied("Native action denied.")
    platform = platform if platform is not None else WindowsDesktop()
    spec = OPERATIONS.get(req.operation)
    if not spec or not spec.native_capability or not platform.supports(spec.native_capability):
        raise CapabilityUnavailable("Windows desktop adapter unavailable.")

    op = req.operation
    if op == "open_app":
        platform.launch_app(args["app_name"], authority)
    elif op == "desktop_control":
        platform.adjust_volume(args["action"], authority)
    else:
        platform.open_approved_link(_approved_url(op, args), authority)
    if op == "send_message":
        return "Opened message draft. The user must review and send."
    return "Request handed to Windows."


def _approved_url(op, args):
    if op in ("web_search", "weather_report"):
        query = args["query"] if op == "web_search" else "weather in " + args["city"]
        return "https://www.google.com/search?" + urlencode({"q": query})
    if op == "browser_control":
        return {"google": "https://www.google.com/", "youtube": "https://www.youtube.com/",
                "wikipedia": "https://www.wikipedia.org/"}[args["site"]]
    if op == "youtube_video":
        return "https://www.youtube.com/results?" + urlencode({"search_query": args["query"]})
    if op == "flight_finder":
        return "https://www.google.com/travel/flights?" + urlencode({"q": args["query"]})
    if op == "send_message":
        return "https://wa.me/" + args["phone"][1:] + "?" + urlencode({"text": args["message"]})
    raise Denied("Unsupported operation.")

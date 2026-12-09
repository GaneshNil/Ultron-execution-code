"""Small fixed Windows desktop operations. No generated scripts or shell strings."""
import sys
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlencode

from core import app_catalog
from core.desktop_platform import DesktopPlatform
from core.errors import CapabilityUnavailable, Denied
from core.tools import OPERATIONS


@dataclass(frozen=True)
class _Permit:
    owner: object
    action: str
    value: object
    before_effect: Callable[[], None]


class WindowsDesktop:
    def __init__(self, owner=None):
        self.__owner = object() if owner is None else owner

    def _check_permit(self, permit, action, value):
        if (not isinstance(permit, _Permit) or permit.owner is not self.__owner
                or (permit.action, permit.value) != (action, value) or sys.platform != "win32"):
            raise Denied("Native action denied.")
        permit.before_effect()

    def supports(self, capability):
        return sys.platform == "win32" and capability in {"app_launch", "volume", "approved_link"}

    def launch_app(self, app_name, authority=None):
        self._check_permit(authority, "app_launch", app_name)
        if isinstance(app_name, str):
            app = app_catalog.resolve_app(app_catalog.discover_apps(), app_name)
            if app.id not in app_catalog.BASIC_IDS:
                raise Denied("Basic app identity changed. Review this launch again.")
        else:
            app = app_name
        return app_catalog.launch_app(app, authority.before_effect)

    def adjust_volume(self, action, authority=None):
        self._check_permit(authority, "volume", action)
        import win32api
        import win32con

        key = {"volume_up": 0xAF, "volume_down": 0xAE, "volume_mute": 0xAD}[action]
        self._check_permit(authority, "volume", action)
        win32api.keybd_event(key, 0, 0, 0)
        win32api.keybd_event(key, 0, win32con.KEYEVENTF_KEYUP, 0)

    def open_approved_link(self, url, authority=None):
        self._check_permit(authority, "approved_link", url)
        import os

        self._check_permit(authority, "approved_link", url)
        os.startfile(url)


class _NativeExecutor:
    def __init__(self, owner, platform: DesktopPlatform | None = None):
        self.__owner = owner
        self._platform = platform if platform is not None else WindowsDesktop(owner)

    def apply(self, request, args, owner, before_effect):
        if owner is not self.__owner or before_effect is None:
            raise Denied("Native action denied.")
        platform = self._platform
        spec = OPERATIONS.get(request.operation)
        if not spec or not spec.native_capability or not platform.supports(spec.native_capability):
            raise CapabilityUnavailable("Windows desktop adapter unavailable.")

        name = request.operation
        if name == "open_app":
            value, handoff = request.app or args["app_name"].strip().casefold(), platform.launch_app
        elif name == "desktop_control":
            value, handoff = args["action"], platform.adjust_volume
        else:
            value, handoff = _approved_url(name, args), platform.open_approved_link
        before_effect()
        result = handoff(value, _Permit(owner, spec.native_capability, value, before_effect))
        if name == "open_app" and isinstance(result, str):
            return result
        if name == "send_message":
            return "Opened message draft. The user must review and send."
        return "Request handed to Windows."


def apply(req, args, authority=None, *, executor=None, before_effect=None):
    """Native execution needs its bound executor and a claimed request from Policy."""
    if not isinstance(executor, _NativeExecutor):
        raise Denied("Native action denied.")
    return executor.apply(req, args, authority, before_effect)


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

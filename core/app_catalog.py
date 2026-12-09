"""Local Windows app inventory and approved, argument-free desktop launch adapters."""
import ctypes
import hashlib
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from core.workspace import ordinary_path


@dataclass(frozen=True)
class App:
    id: str
    name: str
    category: str = "application"
    interface: str = "inventory"
    capabilities: tuple[str, ...] = ()
    target: str = field(default="", repr=False)
    fingerprint: tuple[int, ...] = field(default=(), repr=False)
    authentication: str = "unknown"
    package: str = ""


# An AppsFolder item can be a shortcut that contains arbitrary arguments. Discovery
# is dynamic, but activation uses only these argument-free, identity-checked adapters.
_PACKAGES = {
    "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App": "calculator",
    "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App": "text_editor",
    "Microsoft.Paint_8wekyb3d8bbwe!App": "image_editor",
}
BASIC_IDS = frozenset({"Microsoft.WindowsCalculator_8wekyb3d8bbwe!App", "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"})
_CLASSIC = {
    "Google.AntigravityIDE": ("coding_editor", r"Antigravity IDE\Antigravity IDE.exe", True),
    "Microsoft.VisualStudioCode": ("coding_editor", r"Microsoft VS Code\Code.exe", True),
    "Microsoft.Office.WINWORD.EXE.15": ("document_editor", r"Microsoft Office\root\Office16\WINWORD.EXE", False),
    "Microsoft.Office.EXCEL.EXE.15": ("spreadsheet_editor", r"Microsoft Office\root\Office16\EXCEL.EXE", False),
    "Microsoft.Office.POWERPNT.EXE.15": ("presentation_editor", r"Microsoft Office\root\Office16\POWERPNT.EXE", False),
    "MSEdge": ("browser", r"Microsoft\Edge\Application\msedge.exe", False),
}
_ALIASES = {"vs code": "Microsoft.VisualStudioCode", "vscode": "Microsoft.VisualStudioCode",
            "antigravity": "Google.AntigravityIDE", "antigravity ide": "Google.AntigravityIDE",
            "edge": "MSEdge", "ms edge": "MSEdge", "brave browser": "Brave",
            "calc": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App",
            "explorer": "Microsoft.Windows.Explorer", "file explorer": "Microsoft.Windows.Explorer"}
_BLOCKED = re.compile(
    r"(?:^|[ ._!-])(?:cmd|power ?shell(?:_ise)?|pwsh|wscript|cscript|mshta|rundll32|regedit|regsvr32|"
    r"msiexec|terminal|windowsterminal(?:preview)?|wt|conhost|bash|git-bash|wsl|ubuntu|debian|kali|"
    r"pythonw?[0-9.]*|py|node|javaw?|perl|ruby|script|install(?:er)?|unins\w*|setup|update[r]?|"
    r"repair|administrative|elevate|taskmgr|mmc|control|settings|systemsettings|sechealthui|"
    r"windowssecurity|desktopappinstaller|shellexperiencehost|startmenuexperiencehost|searchhost|"
    r"securityhealth|windowsbackup|reg|diskpart|certutil|schtasks|services|developer command prompt)"
    r"(?:$|[ ._!-])", re.I)
_EXPLORER = "Microsoft.Windows.Explorer"
_MAX_ITEMS = 1024


class LaunchUnverified(RuntimeError):
    """Windows may have opened an app, but the required window was not verified."""


def _classic_target(identifier, target):
    if not isinstance(target, str) or not target:
        return ""
    path = Path(target)
    if (not path.is_absolute() or path.drive.startswith("\\\\") or path.suffix.casefold() != ".exe"
            or ".." in path.parts or any(":" in part or part.endswith((" ", ".")) for part in path.parts[1:])
            or _BLOCKED.search(path.stem)):
        return ""
    roots = [Path(os.environ[key]) for key in ("ProgramFiles", "ProgramFiles(x86)") if os.environ.get(key)]
    if local := os.environ.get("LOCALAPPDATA"):
        roots.append(Path(local) / "Programs")
    if identifier == _EXPLORER:
        if path != Path(os.environ.get("SystemRoot", r"C:\Windows")) / "explorer.exe":
            return ""
    elif identifier in _CLASSIC:
        _, suffix, user_install = _CLASSIC[identifier]
        if not any(path == root / suffix for root in roots if user_install or root.name != "Programs"):
            return ""
    elif not any(path.is_relative_to(root) for root in roots):
        return ""
    elif any(path == root / spec[1] for spec in _CLASSIC.values() for root in roots):
        return ""  # An impostor cannot borrow a known editor's registration.
    try:
        return str(path) if ordinary_path(path).is_file() else ""
    except OSError:
        return ""


def _app(name, identifier, target, package=""):
    if not isinstance(name, str) or not name.strip() or not name.isprintable() or len(name) > 200:
        return None
    if not isinstance(identifier, str) or not identifier:
        return None
    # Some Shell IDs contain personal absolute paths. Never use those as display IDs.
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.! -]{0,200}", identifier):
        identifier = "shell-" + hashlib.sha256(identifier.encode("utf-8")).hexdigest()[:32]
    name = name.strip()
    inventory = App(identifier, name)
    if (_BLOCKED.search(name) or _BLOCKED.search(identifier) or re.search(r"(?i)uninstall|remove program|system host|windows tools", name)):
        return inventory
    if "!" in identifier or package:
        parts = package.rsplit("_", 4) if isinstance(package, str) else []
        if (len(parts) == 5 and re.fullmatch(r"[A-Za-z0-9.-]+_[A-Za-z0-9]+![A-Za-z0-9.-]+", identifier)
                and re.fullmatch(r"[A-Za-z0-9.-]+_[0-9.]+_(?:x64|x86|arm64|arm|neutral)_[A-Za-z0-9.-]*_[a-z0-9]+", package)
                and parts[0] + "_" + parts[-1] == identifier.split("!")[0]
                and not _BLOCKED.search(parts[0])):
            return App(identifier, name, _PACKAGES.get(identifier, "application"), "packaged app",
                       ("launch",), package=package)
        return inventory
    if identifier == _EXPLORER:
        target = str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "explorer.exe")
    path = _classic_target(identifier, target)
    if path:
        try:
            info = Path(path).stat()
        except OSError:
            return inventory
        fingerprint = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
        category = _CLASSIC[identifier][0] if identifier in _CLASSIC else "application"
        return App(identifier, name, category, "registered executable", ("launch",), path, fingerprint)
    return inventory


def _shell_apps():
    import pythoncom
    import pywintypes
    import win32com.client

    pythoncom.CoInitialize()
    try:
        folder = win32com.client.Dispatch("Shell.Application").Namespace("shell:AppsFolder")
        if folder is None:
            raise RuntimeError("Windows application inventory is unavailable.")
        items = folder.Items()
        if items.Count > _MAX_ITEMS:
            raise RuntimeError("Windows application inventory exceeds the supported limit.")
        records = []
        for item in items:
            try:
                identifier = item.ExtendedProperty("System.AppUserModel.ID") or item.Path
                target = item.ExtendedProperty("System.Link.TargetParsingPath")
                package = item.ExtendedProperty("System.AppUserModel.PackageFullName")
                app = _app(item.Name, identifier, target, package)
                if app:
                    records.append(app)
            except pywintypes.com_error:
                continue  # A removed or unreadable item must never become an executable target.
        return records
    finally:
        pythoncom.CoUninitialize()


def codex_path(records=None):
    override = os.environ.get("ULTRON_CODEX_EXE")
    if override:
        paths = [Path(override)]
    elif sys.platform == "win32":
        # Access the registered package directly. WindowsApps is not enumerable by ordinary users.
        root = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "WindowsApps"
        paths = [root / app.package / "app/resources/codex.exe"
                 for app in (_shell_apps() if records is None else records)
                 if app.id == "OpenAI.Codex_2p2nqsd0c76g0!App"
                 and re.fullmatch(r"OpenAI\.Codex_[0-9.]+_(?:x64|arm64)__2p2nqsd0c76g0", app.package)]
    else:
        paths = []
    for path in paths:
        if (path.is_absolute() and not path.drive.startswith("\\") and path.name.casefold() == "codex.exe"
                and path.is_file() and (not override or ordinary_path(path, file=True))):
            return path.resolve(strict=True)
    return None


def _cli_apps(records=None):
    apps = []
    commands = {"codex": "Codex CLI", "opencode": "OpenCode CLI", "agy": "Antigravity CLI",
                "antigravity-ide": "Antigravity IDE launcher", "code": "VS Code launcher"}
    for command, name in commands.items():
        candidates = [Path(folder) / (command + ext) for folder in os.get_exec_path()
                      for ext in (".exe", ".cmd", ".bat")]
        if command == "codex":
            registered = codex_path(records or ())
            if registered or os.environ.get("ULTRON_CODEX_EXE"):
                candidates = [registered] if registered else []
        for path in candidates:
            if path.is_absolute() and not path.drive.startswith("\\") and path.is_file():
                apps.append(App("cli." + command, name, "coding_agent", "CLI detected", target=str(path)))
                break
    return apps


def discover_apps():
    """Take a fresh local snapshot. Does not launch a process or inspect authentication."""
    if sys.platform != "win32":
        return ()
    records = _shell_apps()
    records = records + _cli_apps(records)
    # Conflicting registrations cannot safely identify an executable at handoff.
    groups = {}
    for app in records:
        groups.setdefault(app.id.casefold(), set()).add(app)
    apps = [next(iter(group)) if len(group) == 1 else App(key, min(x.name for x in group))
            for key, group in groups.items()]
    return tuple(sorted(apps, key=lambda app: (app.name.casefold(), app.id)))


def resolve_app(apps, name, capability="launch"):
    """Resolve an exact display name, registration ID or supported alias."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Specify an installed application.")
    key = name.strip().casefold()
    matches = [app for app in apps if key in (app.id.casefold(), app.name.casefold())]
    if not matches and key in _ALIASES:
        matches = [app for app in apps if app.id == _ALIASES[key]]
    if len(matches) != 1:
        candidates = matches or [a for a in apps if key in a.name.casefold()]
        if not candidates:
            raise ValueError("Application was not found in the installed Windows catalog. Try discover_apps.")
        options = ", ".join(f"{a.name} ({a.id})" for a in candidates[:5])
        raise ValueError("Application missing or ambiguous. Choose an exact match from " + options)
    app = matches[0]
    if capability not in app.capabilities:
        raise ValueError("This installed application has no verified adapter for the requested operation.")
    return app


def describe_apps(query=""):
    apps = discover_apps()
    key = query.strip().casefold()
    alias = _ALIASES.get(key)
    return [{"name": app.name, "id": app.id, "category": app.category, "launchable": "launch" in app.capabilities}
            for app in apps if not key or key in app.name.casefold() or key in app.id.casefold() or app.id == alias][:128]


def launch_preview(app):
    return f"{app.name}\nRegistration: {app.id}\nTarget: {app.target or app.package}"


def route_app(apps, category, *, preferred=None, capability="launch"):
    """Route by app category and supported operation. Require a choice on a tie."""
    if preferred:
        app = resolve_app(apps, preferred, capability)
        if app.category != category:
            raise ValueError("The preferred application does not support this task category.")
        return app
    eligible = [app for app in apps if app.category == category and capability in app.capabilities]
    if len(eligible) != 1:
        raise ValueError("Choose a capable installed application for this task category.")
    return eligible[0]


def _window_pids(gui, processes, packaged, cloaked, window_error):
    pids = set()
    def inspect(hwnd, child):
        try:
            if not gui.IsWindowVisible(hwnd) or not child and cloaked(hwnd):
                return True
            pids.add(processes.GetWindowThreadProcessId(hwnd)[1])
            # UWP apps move from a cloaked startup surface into a child owned by
            # the package. A shared ApplicationFrameHost process cannot identify the app.
            if packaged and not child and gui.GetClassName(hwnd) == "ApplicationFrameWindow":
                gui.EnumChildWindows(hwnd, inspect, True)
        except (OSError, window_error):
            pass
        return True
    gui.EnumWindows(inspect, False)
    return pids


def _cloaked(hwnd):
    value = ctypes.c_ulong()
    code = ctypes.windll.dwmapi.DwmGetWindowAttribute(
        ctypes.c_void_p(hwnd), 14, ctypes.byref(value), ctypes.sizeof(value))
    return code != 0 or bool(value.value)  # Fail closed if DWM cannot classify the window.


def _visible_window(app, *, title_contains=None):
    import pywintypes
    import win32api
    import win32gui
    import win32process

    # Compare identity only. Never fetch a window title, UI text, screenshot or command line.
    packaged = app.interface == "packaged app"
    def hidden(hwnd):
        if app.id == _EXPLORER and win32gui.GetClassName(hwnd) not in ("CabinetWClass", "ExploreWClass"):
            return True
        return _cloaked(hwnd) or bool(title_contains and title_contains.casefold() not in win32gui.GetWindowText(hwnd).casefold())

    for pid in _window_pids(win32gui, win32process, packaged, hidden, pywintypes.error):
        try:
            handle = win32api.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            try:
                length = ctypes.c_ulong(1024)
                buf = ctypes.create_unicode_buffer(length.value)
                handle_ptr = ctypes.c_void_p(int(handle))
                if packaged:
                    code = ctypes.windll.kernel32.GetApplicationUserModelId(handle_ptr, ctypes.byref(length), buf)
                    if code == 0 and buf.value == app.id:
                        return True
                else:
                    ok = ctypes.windll.kernel32.QueryFullProcessImageNameW(handle_ptr, 0, buf, ctypes.byref(length))
                    if ok and os.path.normcase(buf.value) == os.path.normcase(app.target):
                        return True
            finally:
                handle.Close()
        except (OSError, pywintypes.error):
            pass  # Windows may close a window or deny limited access to a process.
    return False


def _activate(app):
    if app.interface == "packaged app" and _app(app.name, app.id, "", app.package) == app:
        os.startfile("shell:AppsFolder\\" + app.id)
    elif (app.interface == "registered executable"
          and _app(app.name, app.id, app.target) == app):
        subprocess.Popen([app.target], cwd=Path(app.target).parent, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    else:
        raise ValueError("The approved application target is unavailable.")


def launch_app(app, before_effect):
    """Revalidate the preview against Windows. One activation maximum per invocation."""
    if sys.platform != "win32" or not isinstance(app, App) or not callable(before_effect):
        raise ValueError("An approved Windows launch and cancellation check are required.")
    before_effect()
    fresh = resolve_app(discover_apps(), app.id)
    if fresh != app:
        raise ValueError("Application registration changed. Review the new target before launch.")
    if _visible_window(fresh):
        before_effect()
        return f"{fresh.name} already has a visible window."
    before_effect()
    _activate(fresh)
    deadline = time.monotonic() + 5
    while True:
        before_effect()
        if _visible_window(fresh):
            return f"Verified a visible {fresh.name} window after launch."
        if time.monotonic() >= deadline:
            raise LaunchUnverified("Windows received the launch. A matching visible window could not be verified.")
        time.sleep(0.12)


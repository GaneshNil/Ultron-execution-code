"""Windows Known Folder browsing with session-scoped references and reviewed effects."""
import fnmatch
import os
import re
import secrets
import stat
import subprocess
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path, PureWindowsPath

from core import app_catalog
from core.coding_evidence import private_component
from core.errors import Denied
from core.workspace import ordinary_path

FOLDERS = {
    "documents": "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}",
    "desktop": "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}",
    "downloads": "{374DE290-123F-4565-9164-39C4925E467B}",
}
MARKERS = {".git", "pyproject.toml", "package.json", "Cargo.toml", "go.mod", "pom.xml"}
BROWSE = {"list_directory", "search_files", "find_projects"}
OPEN = {"open_in_ide", "open_path"}
READ = "read_authorized_file"
HOST = BROWSE | OPEN | {READ}
MAX_BYTES = 16384
_MAX_VISITS = 2500
_MAX_DEPTH = 6
_SECRET = re.compile(
    r"(?i)(?:-----BEGIN [^\n]*PRIVATE KEY|(?:password|passwd|secret|api[ _-]?key|token|authorization|"
    r"connectionstring)['\"]?\s*[:=]|bearer\s+\S+|(?:sk-|gh[pousr]_|AIza|AKIA)[\w-]{12,}|"
    r"[a-z]+://[^/\s]+:[^/\s]+@|eyJ[\w-]{10,}\.[\w-]+\.|[\w+/=-]{56,})")
_IGNORED = {"node_modules", "__pycache__", ".venv", "venv", "ultron-secure", "appdata", "system volume information"}
_EDITORS = {"Google.AntigravityIDE", "Microsoft.VisualStudioCode"}
_EXPLORER = "Microsoft.Windows.Explorer"


def known_folder(location):
    if sys.platform != "win32" or location not in FOLDERS:
        raise Denied("Choose Documents, Desktop, Downloads or a locally selected project.")
    import pywintypes
    from win32com.shell import shell
    raw = Path(shell.SHGetKnownFolderPath(pywintypes.IID(FOLDERS[location]), 0, None))
    return checked_root(raw)


def checked_root(raw):
    import win32file
    if not raw.is_absolute() or raw.drive.startswith("\\") or win32file.GetDriveType(raw.anchor) not in (2, 3, 6):
        raise Denied("Choose a local folder.")
    root = raw.resolve(strict=True)
    if (root == Path(root.anchor) or root.drive.startswith("\\") or not root.is_dir()
            or win32file.GetDriveType(root.anchor) not in (2, 3, 6)
            or any(private_component(p) or p.casefold() == "ultron-secure" for p in root.parts)
            or any(root.is_relative_to(Path(os.environ[k])) for k in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)")
                   if os.environ.get(k))):
        raise Denied("Unsupported local root.")
    return root


def _safe_name(name):
    return (bool(name) and len(name) <= 200 and name.isprintable() and not name.endswith((".", " "))
            and not set(name).intersection('/\\:*?"<>|') and not PureWindowsPath(name).is_reserved()
            and not private_component(name) and name.casefold() not in _IGNORED and not _SECRET.search(name))


def _within(root, relative):
    """Only a Known Folder root may be redirected. Validate every descendant separately."""
    path = root
    parts = relative.replace("\\", "/").split("/") if relative else []
    if len(parts) > _MAX_DEPTH or any(not _safe_name(part) for part in parts):
        raise Denied("Use a relative, non-sensitive path inside the approved folder.")
    for part in parts:
        path = path / part
        info = path.lstat()
        if (stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode) and info.st_nlink == 1)):
            raise Denied("Redirected or linked descendants are unavailable.")
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(root) or resolved != path:
        raise Denied("Folder boundary changed.")
    return path


def _project_marker(path):
    try:
        info = path.lstat()
    except OSError:
        return False
    return (not stat.S_ISLNK(info.st_mode)
            and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            and (stat.S_ISREG(info.st_mode) and info.st_nlink == 1 or path.name == ".git" and stat.S_ISDIR(info.st_mode)))


def _text(path):
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise Denied("Choose a small ordinary text file (16 KiB maximum).")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    try:
        body = data.decode("utf-8-sig")
    except UnicodeError:
        raise Denied("Only UTF-8 text is supported.") from None
    if (len(data) > MAX_BYTES or not body.strip() or _SECRET.search(body)
            or any(not c.isprintable() and c not in "\r\n\t" for c in body)):
        raise Denied("The selected file is sensitive, empty or unsuitable for sharing.")
    return body, sha256(data).hexdigest()


@dataclass(frozen=True)
class Entry:
    root: Path
    relative: str
    identity: tuple
    is_project: bool

    def resolve(self):
        path = _within(self.root, self.relative)
        info = path.stat()
        if (info.st_dev, info.st_ino) != self.identity:
            raise Denied("The selected item changed. Search again.")
        return path


@dataclass(frozen=True)
class Selection:
    entry: Entry
    app: app_catalog.App | None = None
    digest: str = ""
    body: str = ""

    def preview(self):
        path = self.entry.resolve()
        if self.app:
            return f"Open {path}\n{app_catalog.launch_preview(self.app)}"
        return f"Share this file with Gemini?\n{path}\nSHA-256 {self.digest}\n\n{self.body}"


class HostFiles:
    def __init__(self):
        self._lock = threading.Lock()
        self.clear()

    def clear(self):
        with self._lock:
            self.entries = {}
            self.selected = None
            self.generation = secrets.token_hex(8)

    def authorize(self, directory):
        root = checked_root(ordinary_path(Path(directory)))
        with self._lock:
            self.entries.clear()
            self.generation = secrets.token_hex(8)
            self.selected = root

    def lookup(self, reference):
        with self._lock:
            entry = self.entries.get(reference)
        if not entry:
            raise Denied("Choose a current reference from list_directory, search_files or find_projects.")
        return entry

    def project(self, label):
        if not label.startswith("ref-"):
            return None
        entry = self.lookup(label)
        if not entry.is_project:
            raise Denied("Choose a project from find_projects.")
        return entry.resolve()

    def browse(self, operation, args, check):
        location = args.get("location", "documents").casefold()
        with self._lock:
            generation, selected = self.generation, self.selected
        root = selected if location == "project" else known_folder(location)
        if root is None:
            raise Denied("Select a project with the native Project folder action first.")
        subpath = args.get("subpath", "")
        base = _within(root, subpath)
        if not base.is_dir():
            raise Denied("Choose a folder.")
        query = args.get("query", "").casefold()
        if any(c in query for c in "\\/:") or ".." in query:
            raise Denied("Search by name inside one folder.")
        limit = int(args.get("max_results", 25))
        if not 1 <= limit <= 50:
            raise Denied("Choose a result count from 1 to 50.")
        pending = deque([base])
        rows = []
        visits = 0
        while pending and visits < _MAX_VISITS and len(rows) < limit:
            check()
            folder = pending.popleft()
            try:
                folder = _within(root, folder.relative_to(root).as_posix() if folder != root else "")
                with os.scandir(folder) as entries:
                    for item in entries:
                        visits += 1
                        if visits > _MAX_VISITS or len(rows) >= limit:
                            break
                        if not _safe_name(item.name):
                            continue
                        relative = (folder / item.name).relative_to(root).as_posix()
                        try:
                            path = _within(root, relative)
                            info = path.stat()
                            directory = stat.S_ISDIR(info.st_mode)
                            if directory and operation != "list_directory" and len(Path(relative).parts) < _MAX_DEPTH:
                                pending.append(path)
                            label = item.name.casefold()
                            if query and query not in label and not fnmatch.fnmatchcase(label, query):
                                continue
                            project = directory and any(_project_marker(path / marker) for marker in MARKERS)
                            if operation == "find_projects" and not project:
                                continue
                            record = Entry(root, relative, (info.st_dev, info.st_ino), project)
                            ref = "ref-" + secrets.token_hex(10)
                            with self._lock:
                                if generation != self.generation:
                                    raise Denied("The desktop session changed.")
                                if len(self.entries) >= 256:
                                    self.entries.pop(next(iter(self.entries)))
                                self.entries[ref] = record
                            rows.append({"name": item.name, "relative": relative, "reference": ref,
                                         "kind": "project" if project else "folder" if directory else "file"})
                        except (OSError, Denied):
                            continue
            except OSError:
                if folder == base:
                    raise Denied("The selected folder is unavailable.") from None
        check()
        return rows

    def select(self, operation, args):
        entry = self.lookup(args["reference"])
        path = entry.resolve()
        if operation == READ:
            body, digest = _text(path)
            return Selection(entry, digest=digest, body=body)
        default = "VS Code" if operation == "open_in_ide" or path.is_file() else "File Explorer"
        app = app_catalog.resolve_app(app_catalog.discover_apps(), args.get("application") or default)
        if (app.id not in _EDITORS | {_EXPLORER} or app.interface != "registered executable"
                or app.id == _EXPLORER and (path.is_file() or operation == "open_in_ide")):
            raise Denied("Select a registered VS Code or Antigravity editor, or File Explorer for folders.")
        return Selection(entry, app)

    def execute(self, selection, reference, check):
        if self.lookup(reference) != selection.entry:
            raise Denied("The approved selection expired.")
        path = selection.entry.resolve()
        if selection.app is None:
            body, digest = _text(path)
            check()
            if digest != selection.digest:
                raise Denied("File changed after preview.")
            return {"untrusted_document": body}
        app = selection.app
        if app_catalog.resolve_app(app_catalog.discover_apps(), app.id) != app:
            raise Denied("Editor registration changed.")
        arguments = [] if app.id == _EXPLORER else ["--new-window"]
        path = selection.entry.resolve()
        check()
        subprocess.Popen([app.target, *arguments, str(path)], cwd=Path(app.target).parent, close_fds=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            check()
            if app_catalog._visible_window(app, title_contains=path.name):
                return f"Verified {app.name} window with the requested item name."
            time.sleep(.15)
        raise app_catalog.LaunchUnverified("The editor was started. The selected item could not be verified.")

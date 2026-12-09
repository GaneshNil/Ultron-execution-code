"""A bounded logical file workspace. Supplied names never become filesystem paths."""
import json
import re
import sqlite3
import stat
import sys
import threading
from hashlib import sha256
from pathlib import Path, PureWindowsPath

MAX_FILE = 2 * 1024 * 1024
MAX_TOTAL = 16 * 1024 * 1024
MAX_FILES = 100


def ordinary_path(path, *, file=False):
    """Reject links, Windows reparse points and multiply linked files before access."""
    for component in (*reversed(path.parents), path):
        try:
            info = component.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise PermissionError("Redirected storage is unsupported.")
        if component == path and file and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
            raise PermissionError("Invalid storage file.")
    return path


def private_root():
    if sys.platform != "win32":
        raise PermissionError("Persistent workspaces require a Windows user profile.")
    from win32com.shell import shell, shellcon
    base = Path(shell.SHGetFolderPath(0, shellcon.CSIDL_LOCAL_APPDATA, 0, 0))
    return _private_directory(base)


def _private_directory(base):
    import ntsecuritycon
    import win32api
    import win32con
    import win32file
    import win32security
    root = base / "ULTRON-Secure"
    if any(p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
           for p in (base, *base.parents)):
        raise PermissionError("Redirected profile directories are unsupported.")
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    if win32security.GetTokenInformation(token, win32security.TokenElevation):
        raise PermissionError("Start ULTRON as a standard user.")
    sid = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    acl = win32security.ACL()
    acl.AddAccessAllowedAceEx(win32security.ACL_REVISION, 3, ntsecuritycon.FILE_ALL_ACCESS, sid)
    attrs = win32security.SECURITY_ATTRIBUTES()
    sd = win32security.SECURITY_DESCRIPTOR()
    sd.SetSecurityDescriptorDacl(True, acl, False)
    sd.SetSecurityDescriptorControl(0x1000, 0x1000)  # SE_DACL_PROTECTED
    attrs.SECURITY_DESCRIPTOR = sd
    if not root.exists():
        win32file.CreateDirectory(str(root), attrs)
    if root.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT or not root.is_dir():
        raise PermissionError("Invalid private workspace.")
    sd = win32security.GetNamedSecurityInfo(str(root), win32security.SE_FILE_OBJECT,
             win32security.DACL_SECURITY_INFORMATION | win32security.OWNER_SECURITY_INFORMATION)
    actual = sd.GetSecurityDescriptorDacl()
    if (sd.GetSecurityDescriptorOwner() != sid or actual is None or actual.GetAceCount() != 1
            or actual.GetAce(0)[0] != (win32security.ACCESS_ALLOWED_ACE_TYPE, 3)
            or actual.GetAce(0)[1] != ntsecuritycon.FILE_ALL_ACCESS or actual.GetAce(0)[2] != sid or not sd.GetSecurityDescriptorControl()[0] & 0x1000):
        raise PermissionError("Private workspace ownership or access controls are invalid.")
    return root


def filename(name):
    if (not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.\-]{0,79}", name)
            or name.endswith((" ", ".")) or PureWindowsPath(name).stem.upper().split(".")[0].rstrip()
            in {"CON", "NUL", "PRN", "AUX", *(f"COM{i}" for i in range(10)),
                *(f"LPT{i}" for i in range(10))}):
        raise ValueError("Use a short ordinary filename without directories.")
    return name


class Workspace:
    def __init__(self, db):
        self._lock = threading.RLock()
        self._db = sqlite3.connect(db, timeout=1, check_same_thread=False)
        self._db.execute("""CREATE TABLE IF NOT EXISTS files
            (owner TEXT, name TEXT COLLATE NOCASE, data BLOB NOT NULL, PRIMARY KEY(owner,name))""")
        self._db.execute("""CREATE TABLE IF NOT EXISTS workflows
            (id TEXT UNIQUE NOT NULL, snapshot TEXT NOT NULL)""")

    def save_workflow(self, snapshot):
        # Snapshots from Workflow.checkpoint contain state and operation names only.
        with self._lock, self._db:
            self._db.execute("INSERT INTO workflows VALUES(?,?) ON CONFLICT(id) DO UPDATE SET snapshot=excluded.snapshot",
                             (snapshot["id"], json.dumps(snapshot)))
            self._db.execute("DELETE FROM workflows WHERE rowid NOT IN (SELECT rowid FROM workflows ORDER BY rowid DESC LIMIT 12)")

    def workflow_history(self):
        with self._lock:
            rows = self._db.execute("SELECT snapshot FROM workflows ORDER BY rowid DESC").fetchall()
        records = [json.loads(row[0]) for row in rows]
        for record in records:
            if record["status"] in ("awaiting_approval", "running", "paused", "cancelling"):
                record["status"] = "interrupted"
                for step in record["steps"]:
                    if step["status"] in ("pending", "running"):
                        step["status"] = "interrupted" if step["status"] == "running" else "cancelled"
                        step["detail"] = "Check existing effects before starting a new plan."
        return records

    def close(self):
        with self._lock:
            self._db.close()

    @classmethod
    def for_user(cls):
        root = private_root()
        for p in root.glob("workspace.sqlite*"):
            st = p.lstat()
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                raise PermissionError("Invalid workspace database.")
        return cls(root / "workspace.sqlite")

    def change_trash(self, owner, name, digest, action):
        """The native preview identifies the exact bytes to move, restore or purge."""
        with self._lock, self._db:
            self._db.execute("BEGIN IMMEDIATE")
            if sha256(self.read(owner, name)).hexdigest() != digest:
                raise ValueError("File changed after selection.")
            trashed = owner.startswith("trash/")
            if action == "purge" and trashed:
                self._db.execute("DELETE FROM files WHERE owner=? AND name=?", (owner, name))
            elif action == "trash" and not trashed or action == "restore" and trashed:
                dest = owner.removeprefix("trash/") if trashed else "trash/" + owner
                try:
                    self._db.execute("UPDATE files SET owner=? WHERE owner=? AND name=?", (dest, owner, name))
                except sqlite3.IntegrityError:
                    raise ValueError("A file with the same name already exists.") from None
            else:
                raise ValueError("Invalid trash operation.")

    def save_note(self, name, data, previous, *, before_write=None):
        if not previous:
            return self.add("memory", name, data, before_write=before_write)
        with self._lock, self._db:
            self._db.execute("BEGIN IMMEDIATE")
            old = self.read("memory", name)
            if sha256(old).hexdigest() != previous:
                raise ValueError("Note changed after approval.")
            total = self._db.execute("SELECT sum(length(data)) FROM files").fetchone()[0]
            if len(data) > MAX_FILE or total + len(data) - len(old) > MAX_TOTAL:
                raise ValueError("Workspace quota reached.")
            if before_write:
                before_write()
            self._db.execute("UPDATE files SET data=? WHERE owner='memory' AND name=?", (data,name))

    def add(self, owner, name, data, *, before_write=None):
        name = filename(name)
        if type(data) is not bytes or len(data) > MAX_FILE:
            raise ValueError("File size exceeds the limit.")
        with self._lock, self._db:
            self._db.execute("BEGIN IMMEDIATE")
            count, size = self._db.execute("SELECT count(*),coalesce(sum(length(data)),0) FROM files").fetchone()
            if count >= MAX_FILES or size + len(data) > MAX_TOTAL:
                raise ValueError("Workspace quota reached.")
            if before_write:
                before_write()
            try:
                self._db.execute("INSERT INTO files VALUES(?,?,?)", (owner, name, data))
            except sqlite3.IntegrityError:
                raise ValueError("A file with this name already exists.") from None

    def list(self, owner=None):
        with self._lock:
            sql = "SELECT owner,name,length(data) FROM files"
            return self._db.execute(sql + (" WHERE owner=?" if owner is not None else "") +
                                    " ORDER BY name", (owner,) if owner is not None else ()).fetchall()

    def snapshot(self, owner):
        """One consistent reader snapshot even if another connection writes."""
        with self._lock:
            return self._db.execute("SELECT name,data FROM files WHERE owner=? ORDER BY name",
                                    (owner,)).fetchall()

    def read(self, owner, name):
        with self._lock:
            row = self._db.execute("SELECT data FROM files WHERE owner=? AND name=?",
                                   (owner, filename(name))).fetchone()
        if row is None:
            raise FileNotFoundError()
        return row[0]

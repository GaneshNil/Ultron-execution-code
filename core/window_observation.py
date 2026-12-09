"""One-shot native Windows Notepad inspection. No global input, clipboard or desktop pixels."""

from __future__ import annotations

import ctypes
import os
import re
import subprocess
import sys
import time
from contextlib import ExitStack
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

LIMIT = 4096
MAX_AGE = 45
_EDIT_CLASSES = {"edit", "richedit50w", "richeditd2dpt"}
_SECRET = re.compile(
    r"-----BEGIN [^\n]*PRIVATE KEY-----|(?:password|passphrase|api[_ -]?key|access[_ -]?token|"
    r"client[_ -]?secret)\s*[:=]\s*\S|Authorization:\s*(?:Basic|Bearer)\s+\S", re.I
)


class ObservationError(ValueError):
    """A user-displayable reason for declining an observation."""


@dataclass(frozen=True)
class Target:
    hwnd: int
    pid: int
    born: float


@dataclass(frozen=True)
class Observation:
    target: Target
    control: int
    text: str = field(repr=False)
    selection: tuple[int, int]
    captured: float
    document_key: bytes = field(repr=False)

    def excerpt(self):
        start, end = self.selection
        if start == end:
            return self.text
        return self.text.encode("utf-16-le")[2 * start:2 * end].decode("utf-16-le")


def _api():
    if sys.platform != "win32":
        raise ObservationError("Window inspection requires Windows.")
    return ctypes.WinDLL("user32", use_last_error=True)


def _normal_desktop():
    from ctypes import wintypes as w

    api = _api()
    api.OpenInputDesktop.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    api.OpenInputDesktop.restype = w.HANDLE
    api.GetUserObjectInformationW.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD, ctypes.POINTER(w.DWORD)]
    api.CloseDesktop.argtypes = [w.HANDLE]
    desk = api.OpenInputDesktop(0, False, 1)  # DESKTOP_READOBJECTS
    if not desk:
        return False
    try:
        name, needed = ctypes.create_unicode_buffer(256), w.DWORD()
        return bool(api.GetUserObjectInformationW(desk, 2, name, ctypes.sizeof(name), ctypes.byref(needed))
                    and name.value.casefold() == "default")
    finally:
        api.CloseDesktop(desk)


def _approved_process(pid):
    import psutil
    import win32api
    from win32com.shell import shell, shellcon

    process = psutil.Process(pid)
    exe = Path(process.exe())
    system = Path(win32api.GetSystemDirectory())
    apps = Path(shell.SHGetFolderPath(0, shellcon.CSIDL_PROGRAM_FILES, None, 0)) / "WindowsApps"
    package = exe.relative_to(apps).parts if exe.is_relative_to(apps) else ()
    packaged = (len(package) in (2, 3) and re.fullmatch(
        r"Microsoft\.WindowsNotepad_[0-9.]+_(?:x64|x86|arm64)__8wekyb3d8bbwe", package[0], re.I)
        and tuple(p.casefold() for p in package[1:]) in {("notepad.exe",), ("notepad", "notepad.exe")})
    if exe not in {system / "notepad.exe", system.parent / "notepad.exe"} and not packaged:
        return None
    return _same_user_process(pid)


def _same_user_process(pid):
    import psutil
    import win32api
    import win32con
    import win32security

    process = psutil.Process(pid)
    with ExitStack() as stack:
        handle = win32api.OpenProcess(0x1000, False, pid)
        stack.callback(handle.Close)
        target = win32security.OpenProcessToken(handle, win32con.TOKEN_QUERY)
        stack.callback(target.Close)
        own = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
        stack.callback(own.Close)
        if (win32security.GetTokenInformation(target, win32security.TokenElevation)
                or any(win32security.GetTokenInformation(target, key) != win32security.GetTokenInformation(own, key)
                       for key in (win32security.TokenUser, win32security.TokenSessionId))):
            return None
    return process.create_time()


def active_window():
    import psutil
    import win32gui
    import win32process

    if not _normal_desktop():
        raise ObservationError("The foreground desktop is protected.")
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd or not win32gui.IsWindowVisible(hwnd):
        raise ObservationError("No visible foreground window.")
    _, pid = win32process.GetWindowThreadProcessId(hwnd)
    if not _same_user_process(pid):
        raise ObservationError("Protected process.")
    affinity = ctypes.c_uint32()
    if _api().GetWindowDisplayAffinity(ctypes.c_void_p(hwnd), ctypes.byref(affinity)) and affinity.value:
        raise ObservationError("Protected window.")
    name = psutil.Process(pid).name()
    title = win32gui.GetWindowText(hwnd)
    if (hwnd != win32gui.GetForegroundWindow() or win32process.GetWindowThreadProcessId(hwnd)[1] != pid
            or len(title) > 240 or not title.isprintable() or _SECRET.search(title)
            or re.search(r"password|credential|passkey|sign[ -]?in|private key|\.env\b|\.ssh\b|api_keys", title, re.I)):
        raise ObservationError("Window changed or sensitive metadata withheld.")
    return {"application": name, "title": title}


def _message(hwnd, msg, wp=0, lp=0):
    from ctypes import wintypes as w

    fn = _api().SendMessageTimeoutW
    fn.argtypes = [w.HWND, w.UINT, ctypes.c_size_t, ctypes.c_ssize_t, w.UINT, w.UINT,
                   ctypes.POINTER(ctypes.c_size_t)]
    fn.restype = ctypes.c_ssize_t
    result = ctypes.c_size_t()
    if not fn(hwnd, msg, wp, lp, 0x22, 250, ctypes.byref(result)):  # ABORTIFHUNG | ERRORONEXIT
        raise ObservationError("The selected editor stopped responding.")
    return result.value


def _identify(hwnd):
    import win32gui
    import win32process

    if (not win32gui.IsWindow(hwnd) or not win32gui.IsWindowVisible(hwnd)
        or win32gui.IsIconic(hwnd) or not win32gui.IsWindowEnabled(hwnd)
        or win32gui.GetClassName(hwnd).casefold() != "notepad"):
        return None
    _, pid = win32process.GetWindowThreadProcessId(hwnd)
    born = _approved_process(pid)
    return Target(hwnd, pid, born) if born is not None else None


def candidates():
    """Enumerate eligible top-level handles only. Never read window titles during discovery."""
    if not _normal_desktop():
        raise ObservationError("Window inspection requires the normal Windows desktop.")
    import win32gui

    found = []
    def collect(hwnd, _):
        try:
            target = _identify(hwnd)
            if target:
                found.append(target)
        except Exception:
            pass  # Exited or inaccessible windows are ineligible.
        return True
    foreground = win32gui.GetForegroundWindow()
    win32gui.EnumWindows(collect, None)
    return sorted(found, key=lambda item: item.hwnd != foreground)


def label(target):
    """Display eligible document titles only in the trusted native selector."""
    import win32gui

    title = "Notepad window"
    try:
        if _identify(target.hwnd) == target:
            value = win32gui.GetWindowText(target.hwnd)[:140]
            if value and not _SECRET.search(value):
                title = value
    except Exception:
        pass
    return f"{title}  (window {target.hwnd:X})"


def checked_destination(destination, extension):
    from core.workspace import ordinary_path

    path = Path(destination)
    if (not path.is_absolute() or path.drive.startswith("\\\\") or path.suffix.casefold() != extension
            or any(":" in p or p.endswith((" ", ".")) or Path(p).is_reserved() for p in path.parts[1:])):
        raise ObservationError("Choose a new local file with the original extension.")
    if sys.platform == "win32":
        import win32file
        if not re.fullmatch(r"[A-Za-z]:", path.drive) or win32file.GetDriveType(path.anchor) not in (2, 3, 6):
            raise ObservationError("Choose a local drive for the new file.")
    if not ordinary_path(path.parent).is_dir():
        raise ObservationError("Choose an existing ordinary local folder.")
    return ordinary_path(path, file=True)


def note_bytes(text):
    if (not isinstance(text, str) or not text.strip() or len(text.encode("utf-16-le")) > LIMIT * 2
            or _SECRET.search(text) or any(ord(c) < 32 and c not in "\n\r\t" for c in text)
            or any(c in text for c in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")):
        raise ObservationError("Use short, plain, non-sensitive text for this note.")
    return text.encode("utf-8")


def save_new_note(destination, text, before_effect):
    """Commit complete bytes to a new Windows file; refuse overwrites, including races."""
    if sys.platform != "win32":
        raise ObservationError("Native test notes require Windows.")
    data = note_bytes(text)
    path = checked_destination(destination, ".txt")
    if path.exists():
        raise ObservationError("Choose a new filename. That file already exists.")
    before_effect()
    staged = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".ultron-note-", suffix=".tmp", delete=False) as stream:
            staged = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            stream.seek(0)
            if stream.read() != data:
                raise ObservationError("The staged note failed read-back verification.")
        before_effect()
        checked_destination(path, ".txt")
        staged.rename(path)  # Windows MoveFileEx without replacement.
        staged = None
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)
    with checked_destination(path, ".txt").open("rb") as stream:
        if stream.read(len(data) + 1) != data:
            raise ObservationError("The new note failed read-back verification.")


def launch_note(path, before_effect):
    import win32api

    executable = Path(win32api.GetSystemDirectory()) / "notepad.exe"
    before_effect()
    return subprocess.Popen([str(executable), str(path)], shell=False)


def matches_note_title(target, path):
    import win32gui

    if _identify(target.hwnd) != target:
        return False
    title = win32gui.GetWindowText(target.hwnd).casefold()
    return any(title == name or title.startswith(name + " - ")
               for name in (path.name.casefold(), path.stem.casefold()))


def _editor(target):
    import win32gui
    import win32process

    if not _normal_desktop() or _identify(target.hwnd) != target:
        raise ObservationError("The selected window changed or is unavailable.")
    affinity_fn = _api().GetWindowDisplayAffinity
    affinity_fn.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    affinity = ctypes.c_uint32()
    if affinity_fn(target.hwnd, ctypes.byref(affinity)) and affinity.value:
        raise ObservationError("This window requests display protection.")
    popup = _api().GetLastActivePopup
    popup.argtypes = [ctypes.c_void_p]
    popup.restype = ctypes.c_void_p
    current = popup(target.hwnd)
    if current != target.hwnd and current and win32gui.IsWindowVisible(current):
        raise ObservationError("Close the editor dialog before inspecting the document.")
    owned_dialogs = []
    def check_owned(hwnd, _):
        if hwnd != target.hwnd and win32gui.IsWindowVisible(hwnd) and win32gui.GetWindow(hwnd, 4) == target.hwnd:
            owned_dialogs.append(hwnd)
        return True
    thread_id, _ = win32process.GetWindowThreadProcessId(target.hwnd)
    win32gui.EnumThreadWindows(thread_id, check_owned, None)
    if owned_dialogs:
        raise ObservationError("Close the editor dialog before inspecting the document.")
    found, protected = [], []
    def check(hwnd):
        if win32gui.IsWindowVisible(hwnd) and win32gui.GetClassName(hwnd).casefold() in _EDIT_CLASSES:
            style = win32gui.GetWindowLong(hwnd, -16)
            if style & 0x20 or _message(hwnd, 0xD2):  # ES_PASSWORD / EM_GETPASSWORDCHAR
                protected.append(True)
            elif style & 4 and win32gui.IsWindowEnabled(hwnd):  # ES_MULTILINE
                if win32process.GetWindowThreadProcessId(hwnd)[1] == target.pid:
                    found.append(hwnd)
    def inspect(hwnd, _):
        try:
            check(hwnd)
        except Exception:
            protected.append(True)
        return True
    win32gui.EnumChildWindows(target.hwnd, inspect, None)
    if protected or len(found) != 1:
        raise ObservationError("One visible, unprotected native document control is required.")
    return found[0]


def observe(target):
    try:
        import win32gui

        control = _editor(target)
        title = win32gui.GetWindowText(target.hwnd)
        length = _message(control, 0x0E)  # WM_GETTEXTLENGTH
        if length > LIMIT:
            raise ObservationError(f"Use a short, non-sensitive document of up to {LIMIT} UTF-16 units.")
        buffer = ctypes.create_unicode_buffer(LIMIT + 2)
        received = _message(control, 0x0D, len(buffer), ctypes.addressof(buffer))  # WM_GETTEXT
        if received > LIMIT or _SECRET.search(buffer.value):
            raise ObservationError("The document is too large or contains credential-like material.")
        selection = _message(control, 0xB0)  # EM_GETSEL
        start, end = selection & 0xffff, selection >> 16 & 0xffff
        if (end > received or start > end or control != _editor(target)
                or title != win32gui.GetWindowText(target.hwnd)):
            raise ObservationError("The document changed during inspection.")
        if start != end and "\r\n" in buffer.value.encode("utf-16-le")[:end * 2].decode("utf-16-le"):
            if win32gui.GetClassName(control).casefold() != "edit":
                raise ObservationError("Clear the selection to review a multiline rich-text document.")
        result = Observation(target, control, buffer.value, (start, end), time.monotonic(),
                             sha256(title.encode("utf-8")).digest())
        result.excerpt()  # Refuse malformed or split UTF-16.
        return result
    except ObservationError:
        raise
    except Exception as exc:
        raise ObservationError("The selected document is unavailable for inspection.") from exc


def verify(snapshot):
    if time.monotonic() - snapshot.captured > MAX_AGE:
        raise ObservationError("This preview expired. Inspect the document again.")
    current = observe(snapshot.target)
    if (current.control, current.text, current.selection, current.document_key) != (
            snapshot.control, snapshot.text, snapshot.selection, snapshot.document_key):
        raise ObservationError("The document or selection changed. Inspect it again.")


def select_text(snapshot, term):
    """Select one literal in the approved document and verify the resulting UTF-16 range."""
    import win32gui

    offset = snapshot.text.find(term)
    if not term or len(term) > 256 or offset < 0 or snapshot.text.find(term, offset + 1) >= 0:
        raise ObservationError("Enter a unique, nonempty phrase of up to 256 characters from the preview.")
    verify(snapshot)
    if (win32gui.GetClassName(snapshot.control).casefold() != "edit"
            and "\r\n" in snapshot.text[:offset + len(term)]):
        raise ObservationError("Choose text on the first line of this rich-text document.")
    start = len(snapshot.text[:offset].encode("utf-16-le")) // 2
    end = start + len(term.encode("utf-16-le")) // 2
    _message(snapshot.control, 0xB1, start, end)  # EM_SETSEL
    after = observe(snapshot.target)
    if (after.control != snapshot.control or after.text != snapshot.text or after.document_key != snapshot.document_key
            or after.selection != (start, end) or after.excerpt() != term):
        raise ObservationError("Windows did not verify the requested selection.")


def document_frame(snapshot):
    """Request a paint of only the validated document control into private memory."""
    import struct
    from ctypes import wintypes as w

    import win32gui
    from PIL import Image

    verify(snapshot)
    _, _, width, height = win32gui.GetClientRect(snapshot.control)
    if width <= 0 or height <= 0 or width > 4096 or height > 2160:
        raise ObservationError("The document area is empty or too large to preview.")
    gdi = ctypes.WinDLL("gdi32", use_last_error=True)
    create = gdi.CreateDIBSection
    create.argtypes = [w.HDC, w.LPCVOID, w.UINT, ctypes.POINTER(w.LPVOID), w.HANDLE, w.DWORD]
    create.restype = w.HBITMAP
    # Negative height creates a top-down 32-bit DIB without per-row padding.
    header = struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
    bits = w.LPVOID()
    memory = win32gui.CreateCompatibleDC(0)
    bitmap = old = None
    try:
        bitmap = create(memory, header, 0, ctypes.byref(bits), None, 0)
        if not bitmap or not bits:
            raise ObservationError("This editor cannot render a compatible document frame.")
        old = win32gui.SelectObject(memory, bitmap)
        _message(snapshot.control, 0x318, memory, 0x04)  # WM_PRINTCLIENT, PRF_CLIENT
        gdi.GdiFlush()
        data = ctypes.string_at(bits, width * height * 4)
        image = Image.frombytes("RGB", (width, height), data, "raw", "BGRX", 0, 1)
        if all(lo == hi for lo, hi in image.getextrema()):
            # Do not capture the surrounding desktop. Render verified editor text only.
            import textwrap

            import win32api
            from PIL import ImageDraw, ImageFont
            verify(snapshot)
            font = ImageFont.truetype(str(Path(win32api.GetWindowsDirectory()) / "Fonts" / "consola.ttf"), 20)
            rows = ["Notepad text preview (reconstructed)", ""]
            for line in snapshot.text.expandtabs(4).splitlines():
                rows.extend(textwrap.wrap(line, 84, replace_whitespace=False) or [""])
            if len(rows) > 120:
                raise ObservationError("Use Inspect window for this long document.")
            image = Image.new("RGB", (1024, 40 + 26 * len(rows)), "white")
            draw = ImageDraw.Draw(image)
            for index, row in enumerate(rows):
                draw.text((18, 16 + 26 * index), row, font=font, fill="black")
        verify(snapshot)
        return image
    finally:
        if old:
            win32gui.SelectObject(memory, old)
        if bitmap:
            win32gui.DeleteObject(bitmap)
        win32gui.DeleteDC(memory)

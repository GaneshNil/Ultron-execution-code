"""Filename and content checks for the source distribution. Print filenames only."""
import argparse
import re
import subprocess
from hashlib import sha256
from io import BytesIO
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, ZipInfo

from core.workspace import ordinary_path

_MARKERS = re.compile(
    rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE " + rb"KEY-----"
    rb"|AIza[0-9A-Za-z_-]{35}|(?:ghp_|sk-)[A-Za-z0-9_-]{30,}"
)
_PRIVATE_PATHS = {".env", ".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache",
                  ".ultron_setup.lock", ".ultron_setup_complete", ".coverage"}
_PRIVATE_SUFFIXES = {".key", ".p12", ".pfx", ".pem", ".sqlite", ".sqlite3", ".db", ".pyc", ".log"}
_REQUIRED = {
    "main.py", "ui.py", "ULTRON_SETUP.py", "requirements-win.lock", "SETUP.bat", "START_ULTRON.bat",
    "Start_ULTRON_Wake_Word.bat", "config/api_keys.json.example", "dashboard/static/app.html",
    "dashboard/static/app.js", "dashboard/static/login.html", "dashboard/static/login.js",
}


def source_names():
    return set(subprocess.check_output([
        "git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"
    ]).decode("utf-8").strip("\0").split("\0")) - {""}


def reviewed_sources(root, names):
    sources, seen = {}, set()
    findings = []
    for name in sorted(names):
        relative = PurePosixPath(name.casefold())
        if (not relative.parts or relative.is_absolute() or ".." in relative.parts or "\\" in name
                or ":" in name or relative in seen or _PRIVATE_PATHS.intersection(relative.parts)
                or relative.suffix in _PRIVATE_SUFFIXES or relative.as_posix() == "config/api_keys.json"
                or relative.parts[0] == "memory" and relative.suffix == ".json"):
            findings.append(name)
            continue
        seen.add(relative)
        try:
            data = ordinary_path(root / name, file=True).read_bytes()
        except OSError:
            findings.append(name)
            continue
        if _MARKERS.search(data):
            findings.append(name)
        else:
            sources[name] = data
    if findings:
        raise ValueError("Distribution findings\n" + "\n".join(findings))
    return sources


def source_archive(sources):
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        for name, data in sorted(sources.items()):
            # Write bytes with fixed ZIP metadata instead of inheriting host timestamps.
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)
    return output.getvalue()


def verify_package(sources):
    if missing := _REQUIRED - sources.keys():
        raise ValueError("Missing required source paths\n" + "\n".join(sorted(missing)))
    bundle = source_archive(sources)
    if bundle != source_archive(sources):
        raise ValueError("Repeated source packaging produced different bytes.")
    with ZipFile(BytesIO(bundle)) as archive:
        if archive.testzip() is not None or {name: archive.read(name) for name in archive.namelist()} != sources:
            raise ValueError("The package differs from the reviewed source snapshot.")
    return len(bundle), sha256(bundle).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-package", action="store_true")
    options = parser.parse_args()
    try:
        sources = reviewed_sources(Path.cwd(), source_names())
        print(f"Scanned {len(sources)} source paths. No credential marker or blocked path matched.")
        if options.verify_package:
            size, digest = verify_package(sources)
            print(f"Reproducible source ZIP verified in memory ({size} bytes, SHA-256 {digest}).")
    except ValueError as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()

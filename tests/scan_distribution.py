"""Filename and content checks for the source distribution. Print filenames only."""
import re
import subprocess
from pathlib import Path

_MARKERS = re.compile(
    rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE " + rb"KEY-----"
    rb"|AIza[0-9A-Za-z_-]{35}|(?:ghp_|sk-)[A-Za-z0-9_-]{30,}"
)


def main():
    names = set(subprocess.check_output([
        "git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"
    ]).decode("utf-8").strip("\0").split("\0"))
    findings = []
    for name in sorted(names):
        file = Path(name)
        if not file.is_file():
            continue
        if (file.is_symlink() or file.suffix.lower() in {".key", ".p12", ".pfx"}
                or name in {"config/api_keys.json", ".env"} or _MARKERS.search(file.read_bytes())):
            findings.append(name)
    if findings:
        raise SystemExit("Distribution findings\n" + "\n".join(findings))
    print(f"Scanned {len(names)} source paths. No credential marker or blocked path matched.")


if __name__ == "__main__":
    main()

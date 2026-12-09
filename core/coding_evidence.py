"""Compare bounded ordinary checkout files without invoking a repository command."""
import fnmatch
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

from core.workspace import ordinary_path

_PRIVATE_NAMES = {".git", ".codex", ".agents", ".aws", ".ssh", ".gnupg", ".azure",
                  ".npmrc", ".pypirc", ".netrc", "_netrc", "api_keys.json",
                  "credentials", "credentials.json", "secrets.json", "id_rsa", "id_ed25519"}
_PRIVATE_SUFFIXES = (".env", ".pem", ".key", ".pfx", ".p12", ".kdbx")
_LIMIT_FILES = 5000
_LIMIT_BYTES = 128 * 1024 * 1024


def private_component(name):
    name = name.casefold()
    return name in _PRIVATE_NAMES or name.startswith(".env") or name.endswith(_PRIVATE_SUFFIXES)


def denied_patterns():
    return sorted({f"**/{name}" for name in _PRIVATE_NAMES}
                  | {"**/.env*", *(f"**/*{suffix}" for suffix in _PRIVATE_SUFFIXES)})


def worktree(project, *, include_ignored=False):
    """Walk ordinary checkout data with scoped ignore rules and strict traversal limits."""
    names = []
    visited = 0

    def walk(folder, rules, depth):
        nonlocal visited
        if depth > 32:
            raise ValueError("Worktree nesting exceeds the limit.")
        ignore = ordinary_path(folder / ".gitignore", file=True)
        if not include_ignored and ignore.is_file():
            with ignore.open("rb") as stream:
                raw = stream.read(65537)
            if len(raw) > 65536:
                raise ValueError("Oversized ignore file.")
            rules = list(rules)
            for line in raw.decode("utf-8-sig").splitlines():
                line = line.rstrip()
                if line and not line.startswith("#"):
                    pattern = line.removeprefix("!")
                    rules.append((folder, pattern, not line.startswith("!")))
            if len(rules) > 1024:
                raise ValueError("Too many checkout ignore rules.")
        for path in folder.iterdir():
            visited += 1
            if visited > _LIMIT_FILES * 2:
                raise ValueError("Worktree exceeds the entry limit.")
            if private_component(path.name):
                continue
            ordinary_path(path)
            directory = path.is_dir()
            ignored = False
            for base, pattern, exclude in rules:
                if pattern.endswith("/") and not directory:
                    continue
                pattern = pattern.rstrip("/")
                subject = path.relative_to(base).as_posix() if "/" in pattern else path.name
                if fnmatch.fnmatchcase(subject, pattern.lstrip("/")):
                    ignored = exclude
            if ignored:
                continue
            if directory:
                walk(path, rules, depth + 1)
            else:
                ordinary_path(path, file=True)
                names.append(path.relative_to(project).as_posix().encode() + b"\0")
                if len(names) > _LIMIT_FILES:
                    raise ValueError("Worktree exceeds the file limit.")

    walk(ordinary_path(project), (), 0)
    return snapshot(project, b"".join(names))


def snapshot(project: Path, git_names: bytes):
    """Hash tracked and nonignored untracked files without storing file contents."""
    files = {}
    size = 0
    names = git_names.split(b"\0")
    if len(names) > _LIMIT_FILES + 1 or names[-1]:
        raise ValueError("Git inventory is incomplete or exceeds the file limit.")
    for entry in names[:-1]:
        name = entry.decode("utf-8", "strict")
        parts = PurePosixPath(name).parts
        if (not parts or PureWindowsPath(name).anchor or "\\" in name or ":" in name
                or ".." in parts or any(part.endswith((".", " ")) or PureWindowsPath(part).is_reserved()
                                       for part in parts) or any(not char.isprintable() for char in name)):
            raise ValueError("Unsupported Git path.")
        if any(private_component(part) for part in parts):
            continue
        path = project.joinpath(*parts)
        try:
            ordinary_path(path, file=True)
            with path.open("rb") as handle:
                digest = hashlib.sha256()
                while data := handle.read(1024 * 1024):
                    size += len(data)
                    if size > _LIMIT_BYTES:
                        raise ValueError("Worktree exceeds the verification byte limit.")
                    digest.update(data)
        except FileNotFoundError:
            continue  # Git can list a tracked file removed from the worktree.
        files[name] = digest.digest()
    return files


@dataclass(frozen=True)
class ChangeEvidence:
    added: int
    changed: int
    removed: int
    original_tests_intact: bool

    @property
    def has_changes(self):
        return self.added + self.changed + self.removed > 0

    def describe(self):
        return f"Worktree compared with task start: {self.added} added, {self.changed} modified, {self.removed} removed."


def compare(before, after):
    original_tests = [name for name in before if name.startswith("tests/") and
                      re.fullmatch(r"(test_.+|.+_test)\.py", PurePosixPath(name).name)]
    return ChangeEvidence(
        len(after.keys() - before.keys()),
        sum(before[name] != after[name] for name in before.keys() & after.keys()),
        len(before.keys() - after.keys()),
        bool(original_tests) and all(before[name] == after.get(name) for name in original_tests),
    )


def issue_context(project, objective, names):
    """Find bounded local issue references without putting repository prose in a prompt."""
    refs = re.findall(r"\b(?:bug|issue|ticket)\s*(?:no\.?\s*|#\s*)?(\d{1,8})\b", objective, re.I)
    if not refs:
        return ""
    candidates = [name for name in names if name.lower().endswith((".md", ".txt")) and
                  re.search(r"issue|bug|ticket|handover|backlog|todo", name, re.I)]
    hits = []
    for ref in dict.fromkeys(refs):
        match = re.compile(rf"(?:\b(?:bug|issue|ticket)\s*(?:no\.?\s*|#\s*)?|#){ref}\b", re.I)
        paths = []
        for name in candidates[:150]:
            # Use ASCII ordinary path labels only when feeding names back to a worker.
            if not re.fullmatch(r"[\w ./_-]{1,240}", name, re.ASCII):
                continue
            if re.search(rf"(?:^|/|[-_ ])(?:0*){ref}(?:\.|[-_ ])", name):
                paths.append(name)
                continue
            path = ordinary_path(project / name, file=True)
            if path.stat().st_size <= 64 * 1024:
                with path.open("rb") as handle:
                    if match.search(handle.read(64 * 1024).decode("utf-8", errors="replace")):
                        paths.append(name)
        if paths:
            hits.append(f"Local reference {ref}: " + ", ".join(paths[:4]))
    return "\n".join(hits)

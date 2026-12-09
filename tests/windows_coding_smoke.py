"""Non-LLM Windows smoke for production Python, packaged Codex and MXC isolation."""
import asyncio
import sys
import tempfile
from pathlib import Path

from core.coding_evidence import compare
from core.coding_tasks import CodexWorker, find_codex, test_python


async def main():
    executable = await find_codex()
    with tempfile.TemporaryDirectory(prefix="ultron-regression-") as folder:
        project = Path(folder)
        (project / "tests").mkdir()
        (project / ".gitignore").write_text("cache/\n")
        (project / "cache").mkdir()
        (project / "cache" / "ignored.txt").write_text("ignore")
        protected = (".env", "config/api_keys.json", "nested/.ssh/id_rsa", "keys/private.pem", "nested/.codex/settings.toml")
        for relative in protected:
            item = project / relative
            item.parent.mkdir(parents=True, exist_ok=True)
            item.write_text("synthetic fixture only")
        (project / "tests/test_example.py").write_text(
            "from sample import answer\n\ndef test_answer():\n    assert answer == 7\n")
        module = project / "sample.py"
        module.write_text("answer = 6\n")
        worker = CodexWorker(project, executable)
        await worker.check_sandbox()
        before = await worker.capture()
        assert set(before) == {".gitignore", "sample.py", "tests/test_example.py"}
        failed = await worker.regressions(compare(before, before))
        assert len(failed.failed_cases) == 1, failed.summary
        module.write_text("answer = 7\n")
        after = await worker.capture()
        passed = await worker.regressions(compare(before, after))
        assert passed.passed and failed.failed_cases == passed.passed_cases, passed.summary
        check = f"""from pathlib import Path
for index, name in enumerate({protected!r}):
    try:
        Path(name).read_bytes()
    except OSError:
        continue
    raise SystemExit(20 + index)
for attempt in (lambda: Path('must-not-write').write_text('fixture'),):
    try:
        attempt()
    except OSError:
        continue
    raise SystemExit(1)
print('isolated')
"""
        code, text = await worker._sandbox_command([str(test_python()), "-I", "-B", "-c", check], 45, read_only=True)
        assert code == 0 and text.strip() == b"isolated" and not (project / "must-not-write").exists(), code
        assert after == await worker.capture()
        return "Verified production Codex discovery, MXC, checkout hashes, same regression red/green and read-only isolation."


if __name__ == "__main__":
    result = asyncio.run(main())
    if sys.stdout:
        print(result)

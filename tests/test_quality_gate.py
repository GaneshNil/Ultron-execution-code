"""Check that the lint gate actually covers the network trust boundary."""
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(importlib.util.find_spec("ruff") is None, reason="requires the locked lint tool")
def test_gate_rejects_undefined_name_in_dashboard(tmp_path):
    shutil.copyfile(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    dashboard = tmp_path / "dashboard"
    dashboard.mkdir()
    (dashboard / "server.py").write_text("def fixture():\n    return undefined_fixture\n", encoding="utf-8")
    result = subprocess.run([sys.executable, "-m", "ruff", "check", "."], cwd=tmp_path,
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == 1
    assert "F821" in result.stdout and "undefined_fixture" in result.stdout

"""Static gate. Safe to run against a checkout before importing application code."""
import ast
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.scan_distribution import reviewed_sources, source_archive

ROOT = Path(__file__).resolve().parents[1]


class DistributionTests(unittest.TestCase):
    def test_source_package_excludes_runtime_state(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "config").mkdir()
            (root / "config" / "API_KEYS.JSON").write_text("inert data", encoding="utf-8")
            (root / "checkout.log").write_text("inert log", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, r"checkout.log[\s\S]*API_KEYS.JSON"):
                reviewed_sources(root, {"config/API_KEYS.JSON", "checkout.log"})

    def test_archive_is_independent_of_input_order(self):
        first = {"a.txt": b"fixture", "dir/b.txt": b"another fixture"}
        self.assertEqual(source_archive(first), source_archive(dict(reversed(list(first.items())))))

    def test_no_shipped_private_keys(self):
        self.assertFalse(list((ROOT / "config").rglob("*.key")), "bundled TLS key")

    def test_no_desktop_generated_execution(self):
        tree = ast.parse((ROOT / "actions/desktop.py").read_text())
        names = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Name)}
        self.assertFalse({"exec", "eval"} & names, "desktop interprets generated code")

    def test_startup_cannot_change_firewall(self):
        source = (ROOT / "dashboard/server.py").read_text().lower()
        self.assertFalse(any(word in source for word in ("advfirewall", "pkexec", "firewall-cmd")))

    def test_monitor_notification_only(self):
        tree = ast.parse((ROOT / "actions/system_monitor.py").read_text())
        self.assertFalse(any(isinstance(n, ast.Attribute) and n.attr in {"terminate", "kill"}
                             for n in ast.walk(tree)))

"""Smoke and measure the local Windows HUD with a disposable WebEngine profile."""

import argparse
import os
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import psutil


def sample_tree():
    root = psutil.Process()
    cpu, rss, threads, count = 0, 0, 0, 0
    for process in [root, *root.children(recursive=True)]:
        try:
            times = process.cpu_times()
            memory = process.memory_info()
            thread_count = process.num_threads()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        cpu += times.user + times.system
        rss += memory.rss
        threads += thread_count
        count += 1
    return cpu, rss, threads, count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path.cwd())
    parser.add_argument("--idle-seconds", type=int, default=3, choices=range(1, 31))
    parser.add_argument("--profile-root", type=Path)
    parser.add_argument("--reminder", choices=("seed", "restore"))
    options = parser.parse_args()
    if options.reminder and not options.profile_root:
        parser.error("--reminder requires a disposable --profile-root")
    if sys.platform != "win32":
        raise SystemExit("This HUD smoke test targets Windows.")
    sys.path.insert(0, str(options.source.resolve()))
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if os.environ.get("QTWEBENGINE_DISABLE_SANDBOX") or "--no-sandbox" in os.environ.get(
            "QTWEBENGINE_CHROMIUM_FLAGS", "").split():
        raise SystemExit("Run with the WebEngine sandbox enabled.")
    start = perf_counter()

    from PyQt6.QtCore import QCoreApplication, QEvent, QTimer

    from ui import QApplication, UltronWebWindow

    with tempfile.TemporaryDirectory(prefix="ultron-hud-smoke-", ignore_cleanup_errors=True) as temporary:
        app = QApplication(["ultron-hud-smoke"])
        profile_root = options.profile_root or Path(temporary)
        profile_root.mkdir(parents=True, exist_ok=True)
        with (patch("ui._needs_api_key", return_value=False),
              patch("ui.private_root", return_value=profile_root, create=True)):
            window = UltronWebWindow()
        window.show()
        commands, replies, metrics = [], [], []
        window.on_text_command = commands.append

        def finished_sample():
            end = perf_counter()
            cpu_end, rss, threads, count = sample_tree()
            cpu_start, _, _, _ = metrics[0]
            elapsed = end - metrics[1]
            print(f"HUD ready {metrics[2]:.1f} ms, {elapsed:.2f} s idle, "
                  f"CPU {100 * (cpu_end - cpu_start) / elapsed:.1f}% of one logical CPU, "
                  f"summed working set {rss / 2**20:.1f} MiB, {threads} threads, {count} processes.")
            app.quit()

        def checked(value):
            replies.append(value)
            if value != ["MUTED", True]:
                app.exit(1)
                return
            metrics.extend((sample_tree(), perf_counter(), 1000 * (perf_counter() - start)))
            QTimer.singleShot(options.idle_seconds * 1000, finished_sample)

        def loaded(ok):
            if not ok:
                app.exit(1)
                return
            seed = "addQuickReminder('Fixture reminder', 45);" if options.reminder == "seed" else ""
            stored = ("JSON.parse(localStorage.getItem('ultron_reminders') || '[]')"
                      ".some(r => r.title === 'Fixture reminder')" if options.reminder else "true")
            window._web.page().runJavaScript(
                "if (typeof sendBackendCommand === 'function') sendBackendCommand('fixture command');"
                f"{seed}[window.__ultronState, {stored}]", checked)

        window._web.loadFinished.connect(loaded)
        QTimer.singleShot((options.idle_seconds + 12) * 1000, lambda: app.exit(2))
        section = app.exec()
        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        if section or replies != [["MUTED", True]] or commands != ["fixture command"]:
            raise SystemExit(f"HUD smoke failed (Qt status {section}, state/command checks incomplete).")
        print("Local HUD loaded and forwarded one inert command to its native callback.")
        if options.reminder:
            print(f"Synthetic reminder {options.reminder} passed.")


if __name__ == "__main__":
    main()

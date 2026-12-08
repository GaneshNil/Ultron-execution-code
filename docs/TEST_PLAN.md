# Phase 1 verification plan

Run from repository root using a host with FastAPI, httpx, uvicorn, cryptography, psutil and pytest. Native Windows tests additionally require pywin32. Qt tests require PyQt6. Use a temporary profile and a dedicated ordinary Windows account.

| Check | Command or acceptance procedure |
|---|---|
| Complete Python suite | `pytest -q` or `python -m pytest -q`. Inspect skipped native groups. |
| Client behavior | `node tests/dashboard_client.test.cjs` |
| Actual browser | Set ULTRON_TEST_BROWSER to a local Chromium executable, then run `python -m tests.browser_smoke`. Uses loopback, a throwaway browser profile and a synthetic PIN. |
| Syntax and diff | `python -m compileall -q .` and `git diff --check` |
| Advisory lookup | `python tests/audit_dependencies.py` submits only public locked package names and versions to OSV. |
| Rebuild Windows lock | `uv pip compile --python-platform windows --python-version 3.11 --only-binary :all: --generate-hashes --default-index https://pypi.org/simple -o requirements-win.lock requirements.txt` |
| Windows acceptance | Exercise real DPAPI migration/failure, ordinary-user directory ownership/DACL and mutex, linked storage denial, TLS loading and native toolbar. Test Calculator and a single volume step with explicit consent. Confirm generated-run, unknown-tool and R4 denial. |
| Phone acceptance | Verify fingerprint before trusting the public certificate. Test QR/manual PIN, PCM in/out, reconnect, active revocation, file round-trip, expiry, rotation, failed-bind rollback and loopback restoration. Check other peer/origin denial. |
| Provider and privacy | With approved test account, content and cost, verify the configured Live model, mute, single-frame preview/cancel, tool approval and emergency stop during phone audio and native review. |
| Release | Inspect the deliverable archive without .git for private keys, credentials, real user files and built caches. Never use the old commit as a runnable fallback. |

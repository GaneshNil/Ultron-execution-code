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

## Phase 2 foundation checks

Create a disposable CPython 3.11 environment and install tests/requirements-ci.lock with `python -m pip install --only-binary=:all: --require-hashes -r tests/requirements-ci.lock`. Use pip check, `ruff check .`, `python -m tests.scan_distribution`, `python -m coverage run -m pytest -q` and `python -m coverage report`. The Windows CI job also uses requirements-win.lock and exercises native fixtures when runner permissions allow. Install PyQt runtime bindings to include the offscreen UI tests. Both dependency locks are checked by the OSV command.

To regenerate the shared lock, use `uv pip compile --universal --python-version 3.11 --only-binary :all: --generate-hashes --default-index https://pypi.org/simple -c requirements-win.lock -o tests/requirements-ci.lock tests/requirements-ci.in`. The tracked Windows runtime lock remains the application lock.

Compare future coverage with the measured 72% branch-enabled shared baseline. Prioritize the lower-coverage dashboard device management branches, stop during PCM input and native storage initialization. No overall percentage substitutes for those behavior and security checks. [Results](TEST_REPORT.md)

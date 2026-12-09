# Part 5 Windows acceptance report

Tested on December 9, 2026 against the working checkout using Windows, CPython 3.11.9, Qt 6.12.0 and PyQt 6.12.1. The browser test used the installed Microsoft Edge 158.0.4370.61, a disposable profile and a synthetic device on a loopback listener. The HUD tests used a separate disposable profile and the installed project environment.

| Check | Result | Observation |
| --- | --- | --- |
| Real Edge dashboard | PASS | Paired, authenticated the WebSocket, created and read a fixture reminder, then reloaded and reconnected. The harness checked for page errors. Chromium sandbox enabled. |
| Paired workflow progress | PASS | A separate real Edge loopback run displayed Awaiting approval 0/3, Running 1/3, restored Running 1/3 after reload and displayed Completed 3/3. A private test objective never appeared on the page. ASGI tests verified status-only access, rejection of malformed counts and remote status writes, and stripping of extra fields. |
| JavaScript client | PASS | Seven tests passed on Node 22.22.3, matching the CI major version. All seven also passed on Node 24.22.3. Syntax checks passed for both dashboard JavaScript files. |
| Native HUD, first process | PASS | Actual offscreen WebEngine HUD started muted, forwarded one inert command, and seeded a synthetic reminder. Ready in 1,829.6 ms. |
| Native HUD, second process | PASS | The reopened offscreen HUD forwarded the command and restored the same reminder. Ready in 554.9 ms. |
| Source distribution | PASS | Scanned tracked and nonignored untracked sources. No blocked path or configured credential marker matched. The in-memory ZIP was byte-for-byte reproducible and its read-back matched the source snapshot. |
| Dependency advisories | PASS | OSV returned zero reported advisories for the 56 pinned package versions in the Windows and CI locks at test time. |

## HUD measurements

| Launch | Idle sampling period | CPU, one logical core = 100% | Summed working set | Threads | Processes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Seed | 2.99 s | 179.7% | 285.8 MiB | 52 | 2 |
| Restore | 3.00 s | 175.8% | 283.0 MiB | 51 | 2 |

Chromium logged GLES3 context creation failures during both software-rendered runs. The HUD completed its native callback and persistence assertions. Short offscreen samples showed high CPU use, and summed working set may count shared pages twice. These measurements leave long-session performance, hardware rendering, physical screen appearance, real microphone playback, and account-authenticated cloud workflows unverified.

## Commands

Run from the repository root in PowerShell. The browser command below uses the local test interpreter that has Playwright installed. The project interpreter runs the native HUD and distribution checks.

```powershell
$testPython = Join-Path $env:TEMP 'ultron-phase03-tools\python-nuget\tools\python.exe'
$env:ULTRON_TEST_BROWSER = Join-Path ${env:ProgramFiles(x86)} 'Microsoft\Edge\Application\msedge.exe'
& $testPython -m tests.browser_smoke

$node22 = Join-Path $env:TEMP 'ultron-phase03-tools\node\node-v22.22.3-win-x64\node.exe'
& $node22 --test tests/dashboard_client.test.cjs
node --test tests/dashboard_client.test.cjs
node --check dashboard/static/app.js
node --check dashboard/static/login.js

$env:QT_QPA_PLATFORM = 'offscreen'
$env:ULTRON_RENDER_MODE = 'software'
$hudProfile = Join-Path $env:TEMP ('ultron-part5-hud-' + [guid]::NewGuid().ToString('N'))
& .\.venv\Scripts\python.exe -m tests.windows_hud_smoke --profile-root $hudProfile --reminder seed
& .\.venv\Scripts\python.exe -m tests.windows_hud_smoke --profile-root $hudProfile --reminder restore

& .\.venv\Scripts\python.exe -m tests.scan_distribution --verify-package
& .\.venv\Scripts\python.exe tests/audit_dependencies.py
```

The recorded packaging sample covered 132 source paths and produced 1,161,478 bytes with SHA-256 `3c2bd2c71a4f8432930c228fc40685841c3652ce26aac62cfeab54446e24499c`. It predates this report and subsequent engineering edits. Run the distribution command on the final release revision for its digest. The scanner reads `git ls-files --cached --others --exclude-standard`, checks its configured patterns, and keeps the ZIP in memory.


# Windows performance measurements

Measured December 9, 2026 IST on Windows 11 build 26300, Intel Core Ultra 5 225H, 14 logical CPUs and 15.5 GiB reported RAM. The same x64 CPython 3.11.9 and lock set ran the Phase 3 snapshot and current candidate. These are local engineering measurements for the specified workloads.

## Dashboard status fan-out

Run `python -m tests.benchmark_dashboard --source <phase3-snapshot>` and `python -m tests.benchmark_dashboard`. The script pairs one or eight in-memory devices, uses a 10 ms asynchronous send fixture per device, warms up once and times 11 broadcasts per case. It verifies delivery counts. Times include Windows event-loop scheduling.

| Paired devices | Phase 3 median (min–max) | Phase 4 median (min–max) |
|---|---:|---:|
| 1 | 16.96 ms (14.98–17.87) | 16.10 ms (14.72–18.54) |
| 8 | 129.05 ms (110.59–137.94) | 16.47 ms (14.95–18.60) |

Eight-device median fan-out fell by about 87% in this fixture. Independent bounded sends remove serial accumulation while retaining per-send authorization and deadlines. A real phone or network can add substantial latency.

## Windows HUD startup and short idle

With `QT_QPA_PLATFORM=offscreen` and `ULTRON_RENDER_MODE=software`, run `python -m tests.windows_hud_smoke --source <phase3-snapshot>` and `python -m tests.windows_hud_smoke` in alternation. Three fresh processes per revision loaded and showed the offscreen HUD with a disposable profile. Each forwarded a synthetic command and sampled idle for about three seconds. `psutil` sampled the process tree. CPU percentages use one logical CPU as 100%. Summed working set can count shared pages more than once.

| Metric | Phase 3 median (min–max) | Phase 4 median (min–max) |
|---|---:|---:|
| Python start to HUD script ready | 594.9 ms (573.8–720.6) | 537.0 ms (473.1–586.3) |
| Idle CPU | 177.1% (171.6–179.0) | 177.7% (174.9–182.4) |
| Summed working set | 284.0 MiB (283.8–286.5) | 285.2 MiB (282.1–286.4) |
| Threads | 49 (48–49) | 57 (54–59) |
| Processes | 2 | 2 |

Short software-render runs show comparable CPU and memory use, and a higher thread count on the candidate. The sample is too small for a general startup improvement claim. Visible offscreen rendering in auto mode also produced graphics context errors. The repaired candidate completed the seed/restore test while some graphics diagnostics persisted. Interactive graphics and extended idle behavior remain open.

Physical audio latency, Gemini/network response, actual phone latency, extended session memory growth, battery and power remain unmeasured. The benchmark did not enable physical capture, connect to a live provider or measure user-desktop idle over a long interval.

"""Measure status delivery on a synthetic dashboard without network listeners."""

import argparse
import asyncio
import logging
import statistics
import sys
from pathlib import Path
from time import perf_counter


class FixtureSocket:
    def __init__(self, delay):
        self.delay = delay
        self.deliveries = 0

    async def send_json(self, message):
        await asyncio.sleep(self.delay)
        self.deliveries += 1


async def measure(count, delay, repeats):
    from dashboard.server import DashboardServer

    issuer = object()
    dashboard = DashboardServer(issuer=issuer)
    sockets = []
    for _ in range(count):
        token = dashboard._pair(dashboard.new_key(authority=issuer))
        socket = FixtureSocket(delay)
        dashboard.devices[token].sockets["status"] = socket
        sockets.append(socket)

    message = {"type": "telemetry", "cpu": 20, "mem": 30}
    await dashboard.broadcast(message)
    samples = []
    for _ in range(repeats):
        start = perf_counter()
        await dashboard.broadcast(message)
        samples.append((perf_counter() - start) * 1000)
    assert all(socket.deliveries == repeats + 1 for socket in sockets)
    print(f"{count} devices, {repeats} samples (ms): "
          f"median {statistics.median(samples):.2f}, min {min(samples):.2f}, max {max(samples):.2f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path.cwd())
    args = parser.parse_args()
    sys.path.insert(0, str(args.source.resolve()))
    logging.getLogger("ultron.security").disabled = True
    for count in (1, 8):
        asyncio.run(measure(count, delay=.01, repeats=11))


if __name__ == "__main__":
    main()

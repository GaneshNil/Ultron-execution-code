"""Read-only measurements. Process details stay on the local HUD."""
import time

import psutil


def get_system_status():
    ram = psutil.virtual_memory()
    minutes = int(max(0, time.time() - psutil.boot_time()) // 60)
    return {"cpu_percent": psutil.cpu_percent(), "ram_percent": ram.percent,
            "ram_used_gb": round(ram.used / 1024 ** 3, 1), "ram_total_gb": round(ram.total / 1024 ** 3, 1),
            "uptime": f"{minutes // 60}h {minutes % 60}m", "process_count": len(psutil.pids()),
            "gpu_percent": None, "cpu_temp_c": None}


class SystemMonitor:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.metrics = {}
        self.streak = 0
        self.active = False
        self.last = float("-inf")

    def check(self):
        status = get_system_status()
        self.metrics = {"type":"telemetry", "cpu":status["cpu_percent"], "mem":status["ram_percent"]}
        load = max(status["cpu_percent"], status["ram_percent"])
        self.streak = self.streak + 1 if load >= 90 else 0
        if load < 85:
            self.active = False
        if self.active or self.streak < 3 or self.clock() - self.last < 300:
            return None
        self.active = True
        self.last = self.clock()
        processes = []
        for proc in psutil.process_iter(["pid", "name", "memory_percent"], ad_value=None):
            info = proc.info
            if info["name"] and info["memory_percent"] is not None:
                processes.append((info["memory_percent"], info["pid"], info["name"]))
        top = sorted(processes, reverse=True)[:3]
        return f"Sustained high load, CPU {status['cpu_percent']}%, RAM {status['ram_percent']}%. " + ", ".join(
            f"{name} (PID {pid}, {pct:.1f}% RAM)" for pct, pid, name in top)

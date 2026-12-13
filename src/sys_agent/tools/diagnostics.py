import re
import subprocess
from typing import Any

import psutil

from config.settings import settings


def check_system_metrics() -> dict[str, Any]:
    """Return CPU utilization per core, load averages, RAM usage, and top CPU processes."""
    per_core = psutil.cpu_percent(interval=1, percpu=True)
    try:
        load_avg = [round(x, 2) for x in psutil.getloadavg()]
    except (AttributeError, OSError):
        load_avg = None
    mem = psutil.virtual_memory()

    processes: list[dict[str, Any]] = []
    for proc in psutil.process_iter(
        ["pid", "name", "username", "cpu_percent", "memory_percent", "cmdline"]
    ):
        try:
            info = proc.info
            cmd = info.get("cmdline") or []
            processes.append(
                {
                    "pid": info.get("pid"),
                    "name": info.get("name"),
                    "username": info.get("username"),
                    "cpu_percent": info.get("cpu_percent") or 0.0,
                    "memory_percent": round(info.get("memory_percent") or 0.0, 2),
                    "cmdline": " ".join(cmd[:4]),
                }
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    top_processes = sorted(processes, key=lambda p: p["cpu_percent"], reverse=True)[:8]
    avg_cpu = round(sum(per_core) / len(per_core), 1) if per_core else 0.0

    return {
        "cpu_per_core_percent": per_core,
        "cpu_avg_percent": avg_cpu,
        "load_average_1m_5m_15m": load_avg,
        "ram_used_percent": round(mem.percent, 1),
        "top_processes": top_processes,
    }


def _service_logs(name: str) -> str:
    """Read a limited set of local events without passing service names to a shell."""
    system = settings.operating_system
    if not re.fullmatch(r"[\w. @:+-]{1,256}", name):
        return "Invalid service or process name."

    heading = f"--- {system} logs ({name}) ---"
    try:
        if system == "windows":
            service = psutil.win_service_get(name)
            heading += f"\nStatus: {service.status()}, PID: {service.pid()}"
            display = service.display_name() or name
            if "'" in display:
                return heading + "\nEvent lookup unavailable for this display name."
            query = (
                "*[System[Provider[@Name='Service Control Manager']] "
                f"and EventData[Data='{display}']]"
            )
            command = ["wevtutil", "qe", "System", f"/q:{query}", "/rd:true", "/c:25", "/f:text"]
        elif system == "macos":
            command = [
                "/usr/bin/log",
                "show",
                "--last",
                "5m",
                "--style",
                "compact",
                "--predicate",
                f'process == "{name}"',
            ]
        else:
            command = ["journalctl", "-u", name, "-n", "25", "--no-pager"]

        result = subprocess.run(
            command, capture_output=True, text=True, errors="replace", timeout=10, check=False
        )
    except (OSError, psutil.Error, subprocess.TimeoutExpired) as exc:
        return f"{heading}\nLog lookup failed: {exc}"
    if result.returncode:
        return f"{heading}\nLog lookup failed: {result.stderr.strip() or result.returncode}"
    logs = result.stdout.strip()
    if system == "macos":
        logs = "\n".join(logs.splitlines()[-25:])
    return f"{heading}\n{logs or 'No matching entries.'}"


def inspect_process_or_logs(pid: int = 0, service_name: str = "") -> str:
    """Inspect a PID or read logs for a Linux unit, Windows service, or macOS process."""
    sections: list[str] = []

    if pid > 0:
        try:
            proc = psutil.Process(pid)
            cmdline = " ".join(proc.cmdline())
            sections.append(
                f"PID {pid} ({proc.name()}): status={proc.status()}, "
                f"threads={proc.num_threads()}, ppid={proc.ppid()}, cmd='{cmdline}'"
            )
        except Exception as exc:  # noqa: BLE001
            sections.append(f"Failed to inspect PID {pid}: {exc}")

    if service_name:
        sections.append(_service_logs(service_name))

    return "\n".join(sections) if sections else "Provide a valid pid (> 0) or service_name."

import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from sys_agent.tools import diagnostics
from sys_agent.tools.diagnostics import inspect_process_or_logs


def test_inspect_requires_target():
    result = inspect_process_or_logs()
    assert "Provide a valid pid" in result


def test_metrics_without_load_average(monkeypatch):
    monkeypatch.delattr(diagnostics.psutil, "getloadavg", raising=False)
    monkeypatch.setattr(diagnostics.psutil, "cpu_percent", lambda **kwargs: [10, 30])
    monkeypatch.setattr(diagnostics.psutil, "process_iter", lambda _: [])
    metrics = diagnostics.check_system_metrics()
    assert metrics["cpu_avg_percent"] == 20
    assert metrics["load_average_1m_5m_15m"] is None


@pytest.mark.parametrize(
    ("system", "name", "executable"),
    [
        ("windows", "Spooler", "wevtutil"),
        ("macos", "Finder", "/usr/bin/log"),
        ("linux", "nginx.service", "journalctl"),
    ],
)
def test_platform_log_lookup(monkeypatch, system, name, executable):
    monkeypatch.setattr(diagnostics.settings, "operating_system", system)
    service = SimpleNamespace(
        status=lambda: "running", pid=lambda: 42, display_name=lambda: "Print Spooler"
    )
    monkeypatch.setattr(diagnostics.psutil, "win_service_get", lambda _: service, raising=False)
    run = Mock(return_value=subprocess.CompletedProcess([], 0, "event", ""))
    monkeypatch.setattr(diagnostics.subprocess, "run", run)
    result = inspect_process_or_logs(service_name=name)
    assert "event" in result
    command = run.call_args.args[0]
    assert command[0] == executable
    assert name in " ".join(command)
    assert not run.call_args.kwargs.get("shell")


def test_missing_log_utility_is_reported(monkeypatch):
    monkeypatch.setattr(diagnostics.settings, "operating_system", "linux")
    monkeypatch.setattr(diagnostics.subprocess, "run", Mock(side_effect=FileNotFoundError))
    assert "Log lookup failed" in inspect_process_or_logs(service_name="nginx.service")

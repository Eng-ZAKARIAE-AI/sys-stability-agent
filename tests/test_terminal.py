from io import StringIO
from unittest.mock import Mock

import pytest
from rich.console import Console

from config.settings import Settings
from sys_agent import terminal
from sys_agent.terminal import THEME, AgentConsole


def make_ui(monkeypatch, *, width=80, host="windows", interactive=True):
    monkeypatch.setenv("TERM", "xterm-256color")
    console = Console(
        file=StringIO(),
        width=width,
        theme=THEME,
        record=True,
        force_terminal=interactive,
        force_interactive=interactive,
        legacy_windows=False,
        highlight=False,
        markup=False,
    )
    config = Settings(
        _env_file=None,
        OS="windows",
        llm_provider="gemini",
        gemini_model="models/demo",
        gemini_api_key="private-test-value",
    )
    return AgentConsole(config, host, console=console)


@pytest.mark.parametrize("interactive", [True, False])
def test_portfolio_credit(monkeypatch, interactive):
    ui = make_ui(monkeypatch, host="linux", interactive=interactive)
    ui.welcome()
    output = ui.console.export_text()
    assert "Developed by ZakariaELhaddouchi" in output
    url = "https://zakariae-elhaddouchi.wuaze.com/"
    if interactive:
        rendered = ui.console.file.getvalue()
        assert "\x1b]8;" in rendered
        assert url in rendered
        assert url not in output
    else:
        assert url in output


@pytest.mark.parametrize("width", [40, 80, 120])
def test_dashboard_fits_and_shows_local_data(monkeypatch, width):
    ui = make_ui(monkeypatch, width=width)
    monkeypatch.setattr(terminal.psutil, "cpu_percent", lambda **_: 28)
    monkeypatch.setattr(terminal.psutil, "virtual_memory", lambda: Mock(percent=65))
    monkeypatch.setattr(terminal.psutil, "boot_time", lambda: 1000)
    monkeypatch.setattr(terminal.time, "time", lambda: 8260)
    ui.welcome()
    output = ui.console.export_text()
    assert ("██████" in output) == (width >= 72)
    for text in ("Windows", "Gemini", "models/demo", "28%", "65%", "2h 01m", "/status"):
        assert text in output
    assert "private-test-value" not in output
    assert max(map(len, output.splitlines())) <= width


def test_guidance_mode_has_no_local_snapshot(monkeypatch):
    ui = make_ui(monkeypatch, host="linux")
    monkeypatch.setattr(terminal.psutil, "cpu_percent", Mock(side_effect=AssertionError))
    ui.status()
    output = ui.console.export_text()
    assert "Guidance only" in output
    assert "host runs Linux" in output
    assert "CPU" not in output


def test_local_commands_do_not_reach_the_model(monkeypatch):
    ui = make_ui(monkeypatch, interactive=False)
    commands = ["", "/help", "/clear", "/status", "check memory", "/raw", "/exit"]
    monkeypatch.setattr("builtins.input", Mock(side_effect=commands))
    assert ui.read() == "check memory"
    with ui.pending(approved=False):
        ui.reply("**RAM** is stable.")
    assert ui.read() is None
    assert ui.turn == 1
    output = ui.console.export_text()
    assert "LOCAL COMMANDS" in output
    assert output.count("**RAM** is stable.") == 2
    assert "████" not in output


def test_markdown_approval_and_errors(monkeypatch):
    ui = make_ui(monkeypatch)
    with ui.pending(approved=True):
        ui.reply("**Result**\n\n```bat\ntasklist\n```")
    ui.error("Failure [test] private-test-value\x1b[2J")
    output = ui.console.export_text()
    assert "APPROVAL" in output
    assert "Result" in output and "**Result**" not in output
    assert "tasklist" in output
    assert "Failure [test] [redacted]" in output
    assert "private-test-value" not in output
    assert "\x1b" not in output

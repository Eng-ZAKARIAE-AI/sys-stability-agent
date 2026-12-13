from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from config.settings import Settings
from sys_agent import cli
from sys_agent.core import llm
from sys_agent.prompts.system_prompt import get_system_instruction


@pytest.mark.parametrize(
    ("value", "expected", "detail"),
    [
        ("Linux", "linux", "systemd"),
        ("Windows", "windows", "cmd.exe"),
        ("macOS", "macos", "launchd"),
    ],
)
def test_dotenv_selects_prompt_despite_windows_os_variable(
    tmp_path, monkeypatch, value, expected, detail
):
    monkeypatch.setenv("OS", "Windows_NT")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    env = tmp_path / ".env"
    env.write_text(f"OS = {value}\nLOG_LEVEL=INFO\n", encoding="utf-8")
    config = Settings(_env_file=env)
    assert config.operating_system == expected
    assert config.log_level == "DEBUG"
    prompt = get_system_instruction(config.operating_system)
    assert detail in prompt
    assert "explicitly" in prompt
    assert "FIX & VERIFY" in prompt


@pytest.mark.parametrize(
    ("host", "expected"), [("Linux", "linux"), ("Windows", "windows"), ("Darwin", "macos")]
)
def test_auto_and_missing_os_use_host(monkeypatch, host, expected):
    monkeypatch.delenv("OS", raising=False)
    monkeypatch.setattr("platform.system", lambda: host)
    assert Settings(_env_file=None).operating_system == expected
    assert Settings(_env_file=None, OS="auto").operating_system == expected


def test_explicit_environment_and_invalid_os(monkeypatch):
    monkeypatch.setenv("OS", " MACOS ")
    assert Settings(_env_file=None).operating_system == "macos"
    with pytest.raises(ValidationError, match="OS"):
        Settings(_env_file=None, OS="unknown")


@pytest.mark.parametrize("provider", ["gemini", "openrouter"])
@pytest.mark.parametrize(
    ("target", "host"),
    [("linux", "linux"), ("windows", "windows"), ("macos", "macos"), ("linux", "windows")],
)
def test_cli_passes_selected_prompt_and_tools_to_provider(monkeypatch, provider, target, host):
    openai = Mock()
    gemini = Mock()
    completion = openai.return_value.chat.completions.create
    message = SimpleNamespace(content="ok", tool_calls=[])
    completion.return_value.choices = [SimpleNamespace(message=message)]
    monkeypatch.setattr(llm, "OpenAI", openai)
    monkeypatch.setattr(llm.genai, "Client", gemini)
    monkeypatch.setattr(cli, "host_operating_system", lambda: host)
    monkeypatch.setattr(cli.settings, "llm_provider", provider)
    monkeypatch.setattr(cli.settings, "local_llm", False)
    monkeypatch.setattr(cli.settings, "operating_system", target)
    monkeypatch.setattr("builtins.input", Mock(side_effect=["hello", "exit"]))
    cli.main()

    if provider == "gemini":
        config = gemini.return_value.chats.create.call_args.kwargs["config"]
        prompt = config.system_instruction
        names = {tool.__name__ for tool in config.tools or []}
    else:
        kwargs = completion.call_args.kwargs
        prompt = kwargs["messages"][0]["content"]
        names = {tool["function"]["name"] for tool in kwargs["tools"] or []}

    if target != host:
        assert not names
        assert "Local tools are unavailable" in prompt
        return
    assert prompt == get_system_instruction(target)
    assert names == {
        "check_system_metrics",
        "inspect_process_or_logs",
        "execute_intervention",
        "take_screenshot",
    }

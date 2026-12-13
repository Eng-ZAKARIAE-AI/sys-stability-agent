"""Exercise local configuration and the actual HTTP tool loop using a temporary server."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from config.settings import Settings, settings
from sys_agent import cli


@pytest.mark.parametrize("switch", ["disable", "desable", "DISABLED"])
def test_disabled_local_mode_accepts_empty_fields(tmp_path, switch):
    path = tmp_path / ".env"
    path.write_text(
        f'local-LLM={switch}\nLLM-model-name=""\nLLM-port=""\nLLM_PROVIDER=gemini\n',
        encoding="utf-8",
    )
    config = Settings(_env_file=path)
    assert config.local_base_url is None
    assert config.llm_provider == "gemini"


@pytest.mark.parametrize(
    ("model", "port"),
    [("", "1234"), ("test", ""), ("test", "0"), ("test", "65536"), ("test", "1234/v1")],
)
def test_bad_local_config_cannot_fall_back_to_cloud(model, port):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, local_llm="enable", llm_model_name=model, llm_port=port)


def test_underscore_environment_aliases(monkeypatch):
    monkeypatch.setenv("LOCAL_LLM", "ENABLE")
    monkeypatch.setenv("LLM_MODEL_NAME", "local-model")
    monkeypatch.setenv("LLM_PORT", "1234")
    config = Settings(_env_file=None)
    assert config.local_base_url == "http://127.0.0.1:1234/v1"
    assert config.llm_model_name == "local-model"


@pytest.fixture
def local_server():
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append((self.path, self.headers, payload))
            message = {"role": "assistant", "content": "Local tool round trip complete"}
            if len(requests) == 1:
                message = {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {"name": "inspect_process_or_logs", "arguments": "{}"},
                        }
                    ],
                }
            response = {
                "id": "chatcmpl-local",
                "object": "chat.completion",
                "created": 1,
                "model": payload["model"],
                "choices": [
                    {
                        "index": 0,
                        "message": message,
                        "finish_reason": "tool_calls" if "tool_calls" in message else "stop",
                    }
                ],
                "usage": {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8},
            }
            body = json.dumps(response).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        try:
            yield server.server_port, requests
        finally:
            server.shutdown()
            thread.join()


def test_local_cli_uses_loopback_and_executes_tool(local_server, tmp_path, monkeypatch, capsys):
    port, requests = local_server
    path = tmp_path / ".env"
    path.write_text(
        f'local-LLM = enable\nLLM-model-name="demo:8b"\nLLM-port="{port}"\n',
        encoding="utf-8",
    )
    config = Settings(
        _env_file=path,
        OS="auto",
        llm_provider="gemini",
        gemini_api_key="cloud-secret",
        openrouter_api_key="cloud-secret",
    )
    assert config.local_llm
    monkeypatch.setattr(cli, "settings", config)
    monkeypatch.setattr(settings, "operating_system", config.operating_system)
    monkeypatch.setattr("builtins.input", Mock(side_effect=["/status", "Check tools", "/exit"]))
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("NO_PROXY", "")
    cli.main()
    output = capsys.readouterr().out
    assert f"127.0.0.1:{port}" in output
    assert "demo:8b" in output
    assert "Local tool round trip complete" in output
    assert len(requests) == 2
    for endpoint, headers, payload in requests:
        assert endpoint == "/v1/chat/completions"
        assert payload["model"] == "demo:8b"
        assert headers.get("Authorization") == "Bearer local"
        assert "HTTP-Referer" not in headers and "X-OpenRouter-Title" not in headers
    assert any(t["function"]["name"] == "execute_intervention" for t in requests[0][2]["tools"])
    result = requests[1][2]["messages"][-1]
    assert result["role"] == "tool"
    assert "Provide a valid pid" in result["content"]

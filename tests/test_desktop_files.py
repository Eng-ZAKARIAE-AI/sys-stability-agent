import json
from pathlib import Path
from types import SimpleNamespace

from sys_agent.core.llm import OpenRouterSession, _tool_schemas
from sys_agent.tools.desktop_files import create_desktop_text_file


def test_create_desktop_text_file_creates_parent_folders_and_content(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)

    result = create_desktop_text_file("test/text1.md", "hello")

    target = tmp_path / "Desktop" / "test" / "text1.md"
    assert result == f"Created {target}"
    assert target.read_text(encoding="utf-8") == "hello"


def test_create_desktop_text_file_does_not_overwrite_existing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    target = tmp_path / "Desktop" / "text1.md"
    target.parent.mkdir(parents=True)
    target.write_text("original", encoding="utf-8")

    result = create_desktop_text_file("text1.md", "replacement")

    assert result.startswith("Error: file already exists:")
    assert target.read_text(encoding="utf-8") == "original"


def test_create_desktop_text_file_rejects_paths_outside_desktop(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)

    result = create_desktop_text_file("../outside.md", "hello")

    assert result.startswith("Error:")
    assert not (tmp_path / "outside.md").exists()


def test_desktop_text_file_is_exposed_as_an_openrouter_tool():
    schemas = _tool_schemas()
    schema = next(
        tool["function"] for tool in schemas if tool["function"]["name"] == "create_desktop_text_file"
    )

    assert schema["parameters"]["required"] == ["relative_path", "content"]


def test_openrouter_tool_loop_creates_requested_desktop_file(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    responses = iter(
        [
            SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content=None,
                            tool_calls=[
                                SimpleNamespace(
                                    id="call-1",
                                    function=SimpleNamespace(
                                        name="create_desktop_text_file",
                                        arguments=json.dumps(
                                            {"relative_path": "test/text1.md", "content": "hello"}
                                        ),
                                    ),
                                )
                            ],
                        )
                    )
                ]
            ),
            SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content="Done", tool_calls=None)
                    )
                ]
            ),
        ]
    )

    class FakeCompletions:
        def create(self, **kwargs):
            assert kwargs["model"] == "test-model"
            return next(responses)

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(completions=FakeCompletions())
    )

    def fake_openai(**kwargs):
        assert kwargs["api_key"] == "test-key"
        return fake_client

    monkeypatch.setattr("sys_agent.core.llm.OpenAI", fake_openai)
    session = OpenRouterSession(
        api_key="test-key",
        model="test-model",
        system_instruction="test",
        tool_map={"create_desktop_text_file": create_desktop_text_file},
    )

    assert session.send_message("Create test/text1.md with hello") == "Done"
    assert (tmp_path / "Desktop" / "test" / "text1.md").read_text(encoding="utf-8") == "hello"

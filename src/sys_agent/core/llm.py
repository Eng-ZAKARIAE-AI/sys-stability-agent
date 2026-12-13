import json
from collections.abc import Callable
from typing import Any

from google import genai
from google.genai import types
from openai import DefaultHttpxClient, OpenAI

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


def _tool_schemas() -> list[dict[str, Any]]:
    """OpenAI/OpenRouter-compatible function schemas matching diagnostics, intervention & screenshot tools."""
    return [
        {
            "type": "function",
            "function": {
                "name": "check_system_metrics",
                "description": "Return CPU utilization per core, load averages, RAM usage, and top CPU processes.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "inspect_process_or_logs",
                "description": "Inspect a local process by PID or read recent service logs.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "pid": {"type": "integer", "description": "Target process ID (> 0 to inspect)."},
                        "service_name": {
                            "type": "string",
                            "description": "Linux unit, Windows service name, or macOS process name.",
                        },
                    },
                    "required": [],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "execute_intervention",
                "description": "Execute a remediation shell command only after user approval.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "shell_command": {
                            "type": "string",
                            "description": "Approved command for the local operating system's shell.",
                        },
                        "reason": {"type": "string", "description": "Why this remediation is needed."},
                    },
                    "required": ["shell_command", "reason"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "take_screenshot",
                "description": "Capture the local desktop and return the file path and base64 PNG.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        },
    ]


class OpenAICompatibleSession:
    """Shared conversation and tool loop for OpenRouter and local chat servers."""

    def __init__(
        self,
        client: OpenAI,
        model: str,
        system_instruction: str,
        tool_map: dict[str, Callable[..., Any]],
    ) -> None:
        self.client = client
        self.model = model
        self.tool_map = tool_map
        self.tools = [
            schema for schema in _tool_schemas() if schema["function"]["name"] in tool_map
        ]
        self.messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_instruction}
        ]

    def send_message(self, user_text: str) -> str:
        self.messages.append({"role": "user", "content": user_text})

        while True:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=self.messages,  # type: ignore[arg-type]
                tools=self.tools or None,  # type: ignore[arg-type]
                temperature=0.1,
            )
            msg = response.choices[0].message
            tool_calls = msg.tool_calls or []

            if not tool_calls:
                final_text = msg.content or ""
                self.messages.append({"role": "assistant", "content": final_text})
                return final_text

            # Record assistant tool call turn before appending tool results
            self.messages.append(
                {
                    "role": "assistant",
                    "content": msg.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,  # type: ignore[union-attr]
                                "arguments": tc.function.arguments,  # type: ignore[union-attr]
                            },
                        }
                        for tc in tool_calls
                    ],
                }
            )

            for tc in tool_calls:
                fn_name = tc.function.name  # type: ignore[union-attr]
                raw_args = tc.function.arguments or "{}"  # type: ignore[union-attr]
                try:
                    args = json.loads(raw_args)
                except json.JSONDecodeError:
                    args = {}

                fn = self.tool_map.get(fn_name)
                if fn is None:
                    result: Any = f"Error: unknown tool '{fn_name}'"
                else:
                    try:
                        result = fn(**args)
                    except Exception as exc:  # noqa: BLE001
                        result = f"Tool error ({fn_name}): {exc}"

                self.messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": result if isinstance(result, str) else json.dumps(result),
                    }
                )


class OpenRouterSession(OpenAICompatibleSession):
    def __init__(
        self,
        api_key: str,
        model: str,
        system_instruction: str,
        tool_map: dict[str, Callable[..., Any]],
        site_url: str = "",
        app_name: str = "sys-stability-agent",
    ) -> None:
        headers: dict[str, str] = {}
        if site_url:
            headers["HTTP-Referer"] = site_url
        if app_name:
            headers["X-OpenRouter-Title"] = app_name

        client = OpenAI(
            api_key=api_key,
            base_url=OPENROUTER_BASE_URL,
            default_headers=headers or None,
        )
        super().__init__(client, model, system_instruction, tool_map)


class GeminiSession:
    def __init__(
        self,
        api_key: str,
        model: str,
        system_instruction: str,
        tools: list[Callable[..., Any]],
    ) -> None:
        self._client = genai.Client(api_key=api_key or None)
        self._chat = self._client.chats.create(
            model=model,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                tools=tools or None,  # type: ignore[arg-type]
                temperature=0.1,
            ),
        )

    def send_message(self, user_text: str) -> str:
        resp = self._chat.send_message(user_text)
        return resp.text or ""


def create_agent_session(
    provider: str,
    system_instruction: str,
    tools: list[Callable[..., Any]],
    openrouter_api_key: str,
    openrouter_model: str,
    gemini_api_key: str,
    gemini_model: str,
    site_url: str = "",
    app_name: str = "sys-stability-agent",
    local_base_url: str | None = None,
    local_model_name: str = "",
) -> OpenAICompatibleSession | GeminiSession:
    if local_base_url is not None:
        # Use a placeholder for the SDK and keep requests on the configured loopback server.
        client = OpenAI(
            api_key="local",
            base_url=local_base_url,
            http_client=DefaultHttpxClient(trust_env=False, follow_redirects=False),
            timeout=120.0,
            max_retries=0,
        )
        return OpenAICompatibleSession(
            client, local_model_name, system_instruction, {fn.__name__: fn for fn in tools}
        )
    normalized = provider.strip().lower()
    if normalized == "openrouter":
        tool_map = {fn.__name__: fn for fn in tools}
        return OpenRouterSession(
            api_key=openrouter_api_key,
            model=openrouter_model,
            system_instruction=system_instruction,
            tool_map=tool_map,
            site_url=site_url,
            app_name=app_name,
        )
    if normalized == "gemini":
        return GeminiSession(
            api_key=gemini_api_key,
            model=gemini_model,
            system_instruction=system_instruction,
            tools=tools,
        )
    raise ValueError(f"Unsupported LLM_PROVIDER '{provider}'. Use 'openrouter' or 'gemini'.")

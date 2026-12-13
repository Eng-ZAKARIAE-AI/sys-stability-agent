# sys-stability-agent

Modular AI stability and intervention agent with a Diagnose -> Approve -> Fix workflow.

## Quickstart

On Linux or macOS, run these commands from the repository root.

```bash
make setup
# Set OPENROUTER_API_KEY in .env (default provider: OpenRouter)
make run
```

On Windows, use PowerShell.

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
if (!(Test-Path .env)) { Copy-Item .env.exmple .env }
# Set OPENROUTER_API_KEY in .env
.venv\Scripts\sys-agent.exe
```

To use Gemini instead, set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` in `.env`.

## Run with a local LLM

Local mode is off by default. Start an OpenAI-compatible server on the same machine as the agent. Load a model that supports chat completions and tool calling. For example, if your server exposes `qwen3:8b` on port `11434`, edit these three lines in `.env` and restart the agent.

```dotenv
local-LLM=enable
LLM-model-name="qwen3:8b"
LLM-port="11434"
```

Use the exact model ID and port reported by your server. The agent sends requests to `http://127.0.0.1:<port>/v1/chat/completions`. Local mode takes precedence over `LLM_PROVIDER`, needs no cloud API key and never retries against a cloud provider. The server must accept requests without a private API key. In Docker, the loopback address belongs to the agent container.

For a demo, type `/status` to show the configured endpoint and model. Then ask “Check CPU and memory and summarize the readings without making changes.” The first model request tests connectivity. The dashboard alone only shows configuration.

Set `local-LLM=disable` and restart to return to the selected cloud provider. The model name and port may be blank when disabled. Shell environments can use `LOCAL_LLM`, `LLM_MODEL_NAME` and `LLM_PORT` instead of the hyphenated keys.

## Choose the operating system

Set **one** `OS` value in the project's `.env` and restart the agent. The startup message shows the selected OS. The local model, Gemini and OpenRouter all receive the corresponding system prompt.

| Setting | Command shell | Service or process logs |
| --- | --- | --- |
| `OS=auto` | Detect the local OS (also the default when omitted) | Use the matching tool below |
| `OS=windows` | `cmd.exe` | Windows service status and Service Control Manager events, e.g. `Spooler` |
| `OS=linux` | `/bin/sh` | `journalctl` for a systemd unit, e.g. `nginx.service` |
| `OS=macos` | `/bin/sh` | Unified log for a process, e.g. `Finder` |

Values are case-insensitive. Windows' built-in `OS=Windows_NT` leaves your `.env` choice intact. Other explicit environment values take precedence over the file.

Tools run on the machine or container hosting the Python process. If the configured OS differs from that host, the agent offers guidance only and disables local tools. Use `OS=auto` inside a Linux container to target the container.

## Terminal dashboard

Start `sys-agent` in a terminal for a session summary, local CPU and RAM meters, uptime, and formatted replies. The meters show a snapshot when the dashboard opens. Use `/status` to refresh it. Guidance-only sessions skip local measurements. Redirected output stays plain text.

| Local command | Action |
| --- | --- |
| `/status` | Refresh the session details and local readings |
| `/raw` | Print the last response without Markdown formatting |
| `/clear` | Redraw the dashboard while keeping conversation history |
| `/help` | List shortcuts |
| `/exit` | End the session. `exit` and `quit` also work |

These shortcuts run locally without a model request. Review the exact command before approving any fix.

## System Dependencies

Windows and macOS use Pillow for desktop capture. The project installer includes it on those platforms. Capture requires a graphical session and, on macOS, screen recording permission. Log access depends on local permissions.

On Ubuntu, install the screenshot tool for desktop capture capability:

```bash
sudo apt update && sudo apt install -y gnome-screenshot
```

Alternative tools (auto-detected as fallbacks):
- Wayland: `grim` (`sudo apt install grim`)
- X11: `scrot` (`sudo apt install scrot`)
- ImageMagick: `import` (`sudo apt install imagemagick`)

## Quality Checks
```bash
make lint
make typecheck
make test
```



## How It Works (Diagnose → Approve → Fix → Verify)

1. The agent inspects system metrics, processes, and available logs.
2. It presents a proposed command for explicit approval.
3. The intervention tool checks the command policy and runs approved commands in the local shell.
4. The agent checks metrics again to verify the result. Desktop capture is optional.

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

## Choose the operating system

Set **one** `OS` value in the project's `.env` and restart the agent. The startup message shows the selected OS. Both Gemini and OpenRouter use the corresponding system prompt.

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

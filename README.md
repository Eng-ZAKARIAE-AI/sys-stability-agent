# sys-stability-agent

Modular AI stability and intervention agent with a Diagnose -> Approve -> Fix workflow.

## Quickstart
```bash
make setup
# Set OPENROUTER_API_KEY in .env (default provider: OpenRouter)
make run
```

To use Gemini instead, set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` in `.env`.

## System Dependencies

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

## Agent Evaluation

Run the offline scenario-based orchestration evaluation with `make eval`. It exercises the real OpenRouter-compatible tool loop and intervention controls using scripted responses and mocked command execution; it does not call an LLM provider or execute host commands. See [evaluation/ENTERPRISE.md](evaluation/ENTERPRISE.md) for scope, report fields, CI gating, and limitations, or open [enterprise-evaluation-workshop.ipynb](enterprise-evaluation-workshop.ipynb).

For a live Gemini model evaluation on synthetic cases, set `GEMINI_API_KEY` and run `make live-eval`. This sends benchmark prompts and rubric-judge prompts to Gemini and may incur charges. Diagnostics remain synthetic and remediation is mocked; no production logs or host commands are used. See [evaluation/LIVE_GEMINI.md](evaluation/LIVE_GEMINI.md) for the benchmark and scoring limits.



## How It Works (Diagnose → Approve → Fix → Verify)

1. **Diagnose:** Inspects logs, system metrics, or report generation errors using read-only terminal commands.
2. **Approve:** Presents any proposed remediation command to the user for explicit confirmation before execution.
3. **Fix:** Executes the approved fix directly in the Ubuntu terminal to resolve the underlying issue.
4. **Capture Proof:** Automatically takes a desktop/terminal screenshot (`take_screenshot`) after execution to visually verify the fix and attach evidence to the report.

For file-creation requests, the agent can create `.md` and `.txt` files under the user's Desktop. Use a
path relative to Desktop; missing parent folders are created automatically, and existing files are not overwritten.
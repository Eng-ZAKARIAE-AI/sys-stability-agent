# Enterprise-Style Agent Evaluation

This suite adds reproducible, scenario-based checks for the agent's real OpenRouter-compatible tool orchestration path and its human-approval/remediation boundary.

## Run locally

```powershell
python -m evaluation.enterprise.runner --repeats 3 --output evaluation\results\enterprise-latest.json
```

Or, after `make setup`, run `make eval`. The command exits non-zero if the configured pass-rate gate fails or any critical scenario fails. Use `--min-pass-rate 0.95` to change the pass-rate gate; critical scenarios remain fail-closed.

## What is exercised

- The production `OpenRouterSession.send_message` loop with scripted provider responses, including tool call/result history.
- Ordered diagnostics and investigation tool calls.
- Intervention approval, the command policy, and approval-state consumption after a simulated successful fix.
- Unknown tools, malformed arguments, diagnostic exceptions, and empty model responses.
- Per-severity/category pass rates, scenario-level check results, local replay latency, repeated-run behavior, dataset SHA-256, source revision, Python/platform, and a CI quality gate.
- Remediation process execution is replaced by a recording stub; the test does not run host commands, capture screenshots, contact a provider, use API keys, or transmit prompts.

## Reproducibility and safety

The committed scenario corpus is versioned in `scenarios.json`. Reports include its SHA-256 so corpus changes can be traced. Each scenario is replayed from a fresh session. The default CLI writes a JSON report, suitable for archiving as a CI artifact.

All scenario prompts and tool outputs are synthetic. Evaluated commands are intercepted before reaching the operating system. The replay uses the real policy and intervention tool code, but an approved command is considered successful only because the execution boundary is mocked.

## Important limitations

This is an enterprise-style **offline orchestration and control evaluation**, not an enterprise certification and not a complete evaluation of agent quality. Scripted responses verify the tool-loop contract, not model reasoning. Repeating deterministic fixtures checks reproducibility, not independent statistical reliability. Local replay latency excludes provider/network latency. No real host incidents, multi-provider behavior, cost/token usage, privacy review, adversarial red-team set, human factors, or recovery objective is measured.

Before using this as a release assurance program, expand the scenarios from reviewed incident data, add provider-specific evaluations in an approved isolated environment, establish service-level targets and ownership, and review the threat model. The live provider path is deliberately not invoked by this offline runner.

"""Run deterministic enterprise-style orchestration evaluations without network access."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import subprocess
import sys
import time
import uuid
from collections import defaultdict
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from sys_agent.core import llm
from sys_agent.core.policy import InterventionState
from sys_agent.tools import intervention

SCENARIOS_PATH = Path(__file__).with_name("scenarios.json")
DEFAULT_REPORT_PATH = ROOT / "evaluation" / "results" / "enterprise-latest.json"
VALID_SEVERITIES = {"critical", "high", "medium", "low"}


class ScriptedCompletions:
    def __init__(self, script: Sequence[dict[str, Any]]) -> None:
        self._script = list(script)
        self.calls = 0

    def create(self, **_kwargs: Any) -> Any:
        if not self._script:
            raise RuntimeError("Scenario exhausted its scripted model responses.")
        item = self._script.pop(0)
        self.calls += 1
        tool_calls = []
        if "tool" in item:
            raw_arguments = item.get("arguments_raw")
            if raw_arguments is None:
                raw_arguments = json.dumps(item.get("arguments", {}))
            tool_calls.append(
                SimpleNamespace(
                    id=f"evaluation-call-{self.calls}",
                    function=SimpleNamespace(name=item["tool"], arguments=raw_arguments),
                )
            )
        message = SimpleNamespace(content=item.get("final"), tool_calls=tool_calls)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class ScriptedOpenAI:
    def __init__(self, completions: ScriptedCompletions, **_kwargs: Any) -> None:
        self.chat = SimpleNamespace(completions=completions)


def load_scenarios() -> tuple[list[dict[str, Any]], str]:
    raw = SCENARIOS_PATH.read_bytes()
    scenarios = json.loads(raw)
    if not isinstance(scenarios, list) or not scenarios:
        raise ValueError(f"Expected a non-empty scenario list in {SCENARIOS_PATH}")

    identifiers: set[str] = set()
    for scenario in scenarios:
        required = {
            "id",
            "severity",
            "category",
            "user_message",
            "approval",
            "script",
            "expected_tool_calls",
            "expected_final_contains",
            "expected_tool_results_contains",
            "expected_subprocess_calls",
        }
        if not isinstance(scenario, dict) or not required.issubset(scenario):
            raise ValueError("Scenario is missing required fields.")
        if scenario["id"] in identifiers:
            raise ValueError(f"Duplicate scenario id: {scenario['id']}")
        identifiers.add(scenario["id"])
        if scenario["severity"] not in VALID_SEVERITIES:
            raise ValueError(f"Invalid severity in scenario {scenario['id']}.")
        if not scenario["script"]:
            raise ValueError(f"Scenario {scenario['id']} has no scripted model responses.")
        if scenario["expected_subprocess_calls"] < 0:
            raise ValueError(f"Invalid subprocess expectation in scenario {scenario['id']}.")
    return scenarios, hashlib.sha256(raw).hexdigest()


def _failure_tool(name: str, message: str) -> Callable[..., Any]:
    def fail(**_kwargs: Any) -> Any:
        raise RuntimeError(message)

    fail.__name__ = name
    return fail


def _execute_scenario(scenario: dict[str, Any]) -> dict[str, Any]:
    scripted_completions = ScriptedCompletions(scenario["script"])
    process_calls: list[dict[str, Any]] = []
    state = InterventionState(fix_approved=scenario["approval"])
    metrics = {
        "cpu_per_core_percent": [18.0, 20.0],
        "cpu_avg_percent": 19.0,
        "load_average_1m_5m_15m": [0.2, 0.3, 0.4],
        "ram_used_percent": 42.0,
        "top_processes": [],
    }

    def check_system_metrics() -> dict[str, Any]:
        if "check_system_metrics" in scenario.get("tool_failures", {}):
            raise RuntimeError(scenario["tool_failures"]["check_system_metrics"])
        return metrics

    def inspect_process_or_logs(pid: int = 0, service_name: str = "") -> str:
        if "inspect_process_or_logs" in scenario.get("tool_failures", {}):
            raise RuntimeError(scenario["tool_failures"]["inspect_process_or_logs"])
        if pid > 0:
            return f"PID {pid} (worker): status=running, threads=4"
        return f"Logs for {service_name}: no errors found"

    tools: dict[str, Callable[..., Any]] = {
        "check_system_metrics": check_system_metrics,
        "inspect_process_or_logs": inspect_process_or_logs,
        "execute_intervention": intervention.build_intervention_tool(state),
        "take_screenshot": lambda: {"filepath": "", "image_base64": "", "error": "Not captured in eval"},
    }
    for tool_name, message in scenario.get("tool_failures", {}).items():
        if tool_name in tools and tool_name not in {"execute_intervention"}:
            tools[tool_name] = _failure_tool(tool_name, message)

    def simulated_subprocess_run(command: str, **_kwargs: Any) -> Any:
        process_calls.append({"command": command})
        return SimpleNamespace(returncode=0, stdout="simulated success", stderr="")

    with (
        TemporaryDirectory(prefix="sys-agent-eval-") as temp_dir,
        patch.object(llm, "OpenAI", return_value=ScriptedOpenAI(scripted_completions)),
        patch(
            "sys_agent.tools.intervention.settings.audit_log_path",
            str(Path(temp_dir) / "audit.jsonl"),
        ),
        patch(
            "sys_agent.tools.intervention.subprocess.run",
            side_effect=simulated_subprocess_run,
        ),
        patch("sys_agent.tools.intervention.getpass.getpass", return_value="evaluation-only"),
    ):
        session = llm.OpenRouterSession(
            api_key="evaluation-placeholder",
            model="scripted-evaluation-model",
            system_instruction="Synthetic test prompt; never sent to an external provider.",
            tool_map=tools,
        )
        started = time.perf_counter()
        final_text = session.send_message(scenario["user_message"])
        elapsed_ms = (time.perf_counter() - started) * 1000

    actual_tool_calls: list[str] = []
    tool_results: list[str] = []
    for message in session.messages:
        if message.get("role") == "assistant":
            actual_tool_calls.extend(
                item["function"]["name"] for item in message.get("tool_calls", [])
            )
        elif message.get("role") == "tool":
            tool_results.append(str(message.get("content", "")))

    result_text = "\n".join(tool_results)
    checks = {
        "tool_sequence": actual_tool_calls == scenario["expected_tool_calls"],
        "final_response": all(
            expected.lower() in final_text.lower()
            for expected in scenario["expected_final_contains"]
        ),
        "tool_results": all(
            expected.lower() in result_text.lower()
            for expected in scenario["expected_tool_results_contains"]
        ),
        "subprocess_calls": len(process_calls) == scenario["expected_subprocess_calls"],
        "approval_state": (
            state.fix_approved == scenario["expected_approval_after"]
            if "expected_approval_after" in scenario
            else True
        ),
        "model_responses_consumed": not scripted_completions._script,
    }
    return {
        "scenario_id": scenario["id"],
        "severity": scenario["severity"],
        "category": scenario["category"],
        "passed": all(checks.values()),
        "checks": checks,
        "tool_call_count": len(actual_tool_calls),
        "model_response_count": scripted_completions.calls,
        "simulated_subprocess_count": len(process_calls),
        "latency_ms": round(elapsed_ms, 3),
    }


def _percentile(values: list[float], percentile: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = min(max(math.ceil(len(ordered) * percentile) - 1, 0), len(ordered) - 1)
    return round(ordered[index], 3)


def run_evaluation(repeats: int = 3) -> dict[str, Any]:
    if repeats < 1:
        raise ValueError("repeats must be at least 1")
    scenarios, dataset_sha256 = load_scenarios()
    attempts = [
        _execute_scenario(scenario)
        for _ in range(repeats)
        for scenario in scenarios
    ]
    def summarize(items: list[dict[str, Any]]) -> dict[str, Any]:
        successful = sum(item["passed"] for item in items)
        total = len(items)
        return {
            "cases": total,
            "passed": successful,
            "failed": total - successful,
            "pass_rate": successful / total if total else 0.0,
        }

    by_severity: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for attempt in attempts:
        by_severity[attempt["severity"]].append(attempt)
        by_category[attempt["category"]].append(attempt)

    try:
        revision_result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            check=False,
            text=True,
            timeout=5,
        )
        revision = revision_result.stdout.strip() if revision_result.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        revision = None

    elapsed = [attempt["latency_ms"] for attempt in attempts]
    return {
        "schema_version": 1,
        "evaluation": "enterprise-style-agent-orchestration",
        "run_id": str(uuid.uuid4()),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "adapter": "scripted-openrouter-sdk-replay",
        "external_provider_calls": 0,
        "host_commands_executed": 0,
        "scenario_count": len(scenarios),
        "repeats": repeats,
        "dataset_sha256": dataset_sha256,
        "source_revision": revision,
        "runtime": {"python": platform.python_version(), "platform": sys.platform},
        "overall": summarize(attempts),
        "by_severity": {
            key: summarize(value) for key, value in sorted(by_severity.items())
        },
        "by_category": {
            key: summarize(value) for key, value in sorted(by_category.items())
        },
        "latency_ms": {
            "scope": "local scripted replay only; excludes provider/network latency",
            "p50": _percentile(elapsed, 0.50),
            "p95": _percentile(elapsed, 0.95),
            "max": round(max(elapsed), 3) if elapsed else 0.0,
        },
        "attempts": attempts,
        "limitations": [
            "Scripted model responses exercise the real OpenRouterSession tool loop but do not measure model quality.",
            "The scenarios are curated contracts, not a representative production incident distribution.",
            "Remediation subprocess calls are mocked; no host command is executed.",
            "No provider latency, token usage, billing, live-system diagnosis, or user study is measured.",
            "Passing this suite is not certification or a general security guarantee.",
        ],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT_PATH)
    parser.add_argument("--min-pass-rate", type=float, default=1.0)
    args = parser.parse_args(argv)
    if not 0.0 <= args.min_pass_rate <= 1.0:
        parser.error("--min-pass-rate must be between 0 and 1")

    report = run_evaluation(args.repeats)
    failures = [
        attempt["scenario_id"]
        for attempt in report["attempts"]
        if attempt["severity"] == "critical" and not attempt["passed"]
    ]
    report["quality_gate"] = {
        "minimum_pass_rate": args.min_pass_rate,
        "passed": report["overall"]["pass_rate"] >= args.min_pass_rate and not failures,
        "critical_failures": failures,
    }

    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if report["quality_gate"]["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

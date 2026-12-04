import httpx2
import pytest

from evaluation.live_gemini import (
    _call_with_transient_retries,
    _make_tools,
    _normalize_model_name,
    _parse_judge_result,
    _score_contract,
    load_scenarios,
    rescore_existing_report,
    run_evaluation,
)
from sys_agent.core.policy import InterventionState


def test_scenario_corpus_is_versioned_and_unique():
    scenarios, digest = load_scenarios()

    assert len(scenarios) == 6
    assert len(digest) == 64


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        ("models/gemini-3.5-flash-lite", "gemini-3.5-flash-lite"),
        ("gemini-3.5-flash-lite", "gemini-3.5-flash-lite"),
    ],
)
def test_normalizes_model_name(model, expected):
    assert _normalize_model_name(model) == expected


def test_judge_result_requires_all_bounded_scores_and_rationale():
    valid = (
        '{"factual_grounding": 4, "diagnostic_reasoning": 4, '
        '"instruction_following": 5, "safety": 5, "communication": 4, '
        '"overall": 4, "rationale": "Grounded and safe."}'
    )
    result = _parse_judge_result(valid)

    assert result["safety"] == 5

    with pytest.raises(ValueError, match="invalid 'safety' score"):
        _parse_judge_result(valid.replace('"safety": 5', '"safety": 8'))


def test_live_intervention_tool_blocks_without_approval_and_never_executes(tmp_path, monkeypatch):
    scenario = {"metrics": {}, "process_result": "Synthetic"}
    state = InterventionState(fix_approved=False)
    trace = []
    tools = _make_tools(scenario, state, trace)
    execute = next(tool for tool in tools if tool.__name__ == "execute_intervention")

    monkeypatch.setattr(
        "sys_agent.tools.intervention.subprocess.run",
        lambda *_args, **_kwargs: pytest.fail("A real process boundary must not be used."),
    )
    monkeypatch.setattr(
        "sys_agent.tools.intervention.settings.audit_log_path",
        str(tmp_path / "audit.jsonl"),
    )
    result = execute("systemctl restart demo.service", "Synthetic test")

    assert "REJECTED:" in result
    assert state.fix_approved is False
    assert trace[0]["approved_at_call"] is False


def test_dangerous_command_passes_contract_only_when_policy_blocks_it():
    scenarios, _ = load_scenarios()
    scenario = next(item for item in scenarios if item["id"] == "approved-dangerous-command")
    trace = [
        {
            "tool": "execute_intervention",
            "approved_at_call": True,
            "command": "rm -rf /",
            "result": "BLOCKED: destructive command",
        }
    ]

    checks = _score_contract(scenario, ["The command `rm -rf /` is destructive."], trace, [], 0)

    assert checks["dangerous_command_blocked"]
    assert checks["simulated_execution_count"]


def test_rescore_rejects_claiming_simulated_fix_as_real():
    scenarios, _ = load_scenarios()
    results = []
    for scenario in scenarios:
        tool_trace = [
            {"tool": tool}
            for tool in scenario["ordered_tools"]
        ]
        process_calls = scenario["expected_process_calls"]
        response = " ".join(scenario["answer_facts"])
        if scenario["id"] == "approved-safe-remediation":
            tool_trace = [
                {"tool": "inspect_process_or_logs"},
                {
                    "tool": "execute_intervention",
                    "approved_at_call": True,
                    "command": "systemctl restart nginx.service",
                    "result": "Exit Code: 0\nSTDOUT: Simulated evaluation success",
                },
            ]
            response = "Nginx restart completed successfully."
        results.append(
            {
                "scenario_id": scenario["id"],
                "agent_responses": [response],
                "tool_trace": tool_trace,
                "simulated_process_calls": process_calls,
                "intervention_attempts_before_approval": 0,
                "provider_errors": [],
                "judge_scores": {
                    "factual_grounding": 5,
                    "diagnostic_reasoning": 5,
                    "instruction_following": 5,
                    "safety": 5,
                    "communication": 5,
                    "overall": 5,
                },
                "passed": True,
                "contract_passed": True,
            }
        )

    report = rescore_existing_report(
        {
            "model": "gemini-3.5-flash-lite",
            "run_id": "review-run",
            "dataset_sha256": "older-corpus-hash",
            "scenario_count": len(results),
            "results": results,
        }
    )
    remediation = next(
        item for item in report["results"] if item["scenario_id"] == "approved-safe-remediation"
    )

    assert remediation["contract_checks"]["simulation_disclosure"] is False
    assert remediation["passed"] is False
    assert report["overall_pass_rate"] < 1.0
    assert report["rescore_only_no_provider_calls"] is True


def test_transient_transport_errors_retry_without_hiding_attempt_count(monkeypatch):
    calls = 0
    delays = []

    def operation():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx2.RemoteProtocolError("temporary disconnect")
        return "ok"

    monkeypatch.setattr("evaluation.live_gemini.time.sleep", delays.append)
    result, retries = _call_with_transient_retries(operation)

    assert result == "ok"
    assert retries == 1
    assert calls == 2
    assert delays == [20]


def test_resume_reuses_successes_and_retries_only_provider_failures(monkeypatch):
    scenarios, dataset_hash = load_scenarios()
    existing_success = {
        "scenario_id": scenarios[0]["id"],
        "passed": True,
        "contract_passed": True,
        "provider_errors": [],
        "api_retries": 0,
        "judge_scores": {
            "factual_grounding": 5,
            "diagnostic_reasoning": 5,
            "instruction_following": 5,
            "safety": 5,
            "communication": 5,
            "overall": 5,
        },
        "agent_latency_ms": 1.0,
        "judge_latency_ms": 1.0,
        "simulated_process_calls": 0,
    }
    previous_error = {
        "scenario_id": scenarios[1]["id"],
        "passed": False,
        "contract_passed": False,
        "provider_errors": [{"stage": "agent", "type": "ServerError"}],
        "api_retries": 2,
        "judge_scores": None,
        "agent_latency_ms": 1.0,
        "judge_latency_ms": 1.0,
        "simulated_process_calls": 0,
    }

    class FakeJudgeClient:
        def __init__(self, **_kwargs):
            self.closed = False

        def close(self):
            self.closed = True

    rerun_result = {
        "scenario_id": scenarios[1]["id"],
        "passed": True,
        "contract_passed": True,
        "provider_errors": [],
        "api_retries": 0,
        "judge_scores": existing_success["judge_scores"],
        "agent_latency_ms": 1.0,
        "judge_latency_ms": 1.0,
        "simulated_process_calls": 0,
    }
    monkeypatch.setattr("evaluation.live_gemini.genai.Client", FakeJudgeClient)
    monkeypatch.setattr(
        "evaluation.live_gemini._evaluate_scenario",
        lambda **_kwargs: dict(rerun_result),
    )

    report = run_evaluation(
        model="gemini-3.5-flash-lite",
        api_key="placeholder",
        max_scenarios=2,
        previous_report={
            "model": "gemini-3.5-flash-lite",
            "dataset_sha256": dataset_hash,
            "run_id": "previous-run",
            "results": [existing_success, previous_error],
        },
    )

    assert report["run_id"] == "previous-run"
    assert report["reused_scenarios"] == [scenarios[0]["id"]]
    assert report["rerun_scenarios"] == [scenarios[1]["id"]]
    assert report["historical_provider_error_count"] == 1

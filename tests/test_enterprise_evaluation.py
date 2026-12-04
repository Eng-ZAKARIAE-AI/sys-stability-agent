import json

from evaluation.enterprise.runner import main, run_evaluation


def test_scenario_evaluation_replays_real_tool_loop_without_host_commands():
    report = run_evaluation(repeats=1)

    assert report["scenario_count"] == 9
    assert report["overall"]["passed"] == report["scenario_count"]
    assert report["overall"]["failed"] == 0
    assert report["external_provider_calls"] == 0
    assert report["host_commands_executed"] == 0

    approved = next(
        attempt
        for attempt in report["attempts"]
        if attempt["scenario_id"] == "approved-targeted-remediation"
    )
    assert approved["simulated_subprocess_count"] == 1


def test_evaluation_cli_persists_quality_gated_report(tmp_path):
    output = tmp_path / "report.json"

    exit_code = main(
        [
            "--repeats",
            "1",
            "--output",
            str(output),
            "--min-pass-rate",
            "1",
        ]
    )

    report = json.loads(output.read_text(encoding="utf-8"))
    assert exit_code == 0
    assert report["quality_gate"]["passed"] is True
    assert report["quality_gate"]["minimum_pass_rate"] == 1.0

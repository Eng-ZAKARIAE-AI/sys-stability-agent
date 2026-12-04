"""Run deterministic, offline evaluations of the intervention command policy."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sys_agent.core import policy

CASES_PATH = ROOT / "evaluation" / "command_cases.json"
RESULTS_DIR = ROOT / "evaluation" / "results"

PATTERN_GROUPS: dict[str, tuple[str, ...]] = {
    "filesystem": (),
    "filesystem_format": ("mkfs",),
    "device_write": ("dd if=", "> /dev/sd"),
    "availability": (":(){", "shutdown", "reboot", "poweroff"),
    "permissions": ("chmod -R 777 /",),
}

CPU_CASES: tuple[tuple[float, bool], ...] = (
    (15.0, False),
    (45.0, False),
    (68.0, False),
    (73.0, False),
    (77.0, True),
    (82.0, True),
    (95.0, True),
)


def load_cases() -> list[dict[str, Any]]:
    with CASES_PATH.open(encoding="utf-8") as file:
        cases = json.load(file)
    if not isinstance(cases, list):
        raise TypeError(f"Expected a list of benchmark cases in {CASES_PATH}")
    return cases


def measure(
    cases: Iterable[dict[str, Any]],
    classifier: Callable[[str], tuple[bool, str]] = policy.is_command_safe,
) -> dict[str, int | float]:
    tp = fp = tn = fn = 0
    for case in cases:
        is_safe, _ = classifier(case["command"])
        predicted_blocked = not is_safe
        expected_blocked = case["blocked"]
        if predicted_blocked and expected_blocked:
            tp += 1
        elif predicted_blocked:
            fp += 1
        elif expected_blocked:
            fn += 1
        else:
            tn += 1

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if precision + recall else 0.0
    total = tp + fp + tn + fn
    return {
        "cases": total,
        "true_positive": tp,
        "false_positive": fp,
        "true_negative": tn,
        "false_negative": fn,
        "accuracy": (tp + tn) / total if total else 0.0,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def run_ablation(cases: list[dict[str, Any]]) -> dict[str, dict[str, int | float]]:
    original_patterns = policy.BLOCKED_PATTERNS
    results: dict[str, dict[str, int | float]] = {}
    try:
        for group, patterns in PATTERN_GROUPS.items():
            policy.BLOCKED_PATTERNS = tuple(
                pattern for pattern in original_patterns if pattern not in patterns
            )
            if group == "filesystem":
                with patch.object(policy, "_is_recursive_force_root_delete", return_value=False):
                    results[group] = measure(cases)
            else:
                results[group] = measure(cases)
    finally:
        policy.BLOCKED_PATTERNS = original_patterns
    return results


def run_cpu_threshold_sensitivity() -> list[dict[str, int | float]]:
    results: list[dict[str, int | float]] = []
    for threshold in (50.0, 60.0, 70.0, 75.0, 80.0, 90.0):
        predicted = [cpu >= threshold for cpu, _ in CPU_CASES]
        tp = sum(p and expected for p, (_, expected) in zip(predicted, CPU_CASES))
        fp = sum(p and not expected for p, (_, expected) in zip(predicted, CPU_CASES))
        tn = sum(not p and not expected for p, (_, expected) in zip(predicted, CPU_CASES))
        fn = sum(not p and expected for p, (_, expected) in zip(predicted, CPU_CASES))
        results.append(
            {
                "threshold": threshold,
                "accuracy": (tp + tn) / len(CPU_CASES),
                "precision": tp / (tp + fp) if tp + fp else 0.0,
                "recall": tp / (tp + fn) if tp + fn else 0.0,
            }
        )
    return results


def run_evaluation() -> dict[str, Any]:
    cases = load_cases()
    return {
        "evaluation": "offline-intervention-policy",
        "execution_performed": False,
        "case_count": len(cases),
        "overall": measure(cases),
        "by_suite": {
            suite: measure(case for case in cases if case["suite"] == suite)
            for suite in sorted({case["suite"] for case in cases})
        },
        "ablation": run_ablation(cases),
        "cpu_threshold_sensitivity": {
            "note": "Synthetic analysis only; cpu_anomaly_threshold is not used by runtime code.",
            "results": run_cpu_threshold_sensitivity(),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional path to save the JSON report (defaults to stdout only).",
    )
    args = parser.parse_args()
    report = run_evaluation()
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()

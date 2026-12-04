# Offline Evaluation

The evaluator measures the deterministic intervention command policy against the curated cases in `command_cases.json`. It does not execute commands, inspect the host, or call an LLM.

Run it from the project root:

```powershell
python -m evaluation.run_evaluation --output evaluation\results\after.json
```

`evaluation/results/baseline.json` records the original policy measurements collected before the implementation change. `evaluation/results/after.json` records the updated policy measurements. The workshop notebook at the repository root reruns the current evaluation and compares those artifacts.

## What is measured

- Accuracy, precision, recall, and F1 for blocked vs. permitted commands.
- Main and robustness subsets, including equivalent recursive-delete flag spellings.
- One-at-a-time blocklist group ablations.
- A synthetic CPU-threshold sensitivity sweep. This is exploratory only: `cpu_anomaly_threshold` has no runtime call site.

## Recorded comparison

On the 24-case curated corpus, the original policy scored 79.2% accuracy and 0.848 F1, with 2 false positives and 3 false negatives. The updated policy scored 100% accuracy and 1.000 F1, with zero false positives and zero false negatives. Main-suite accuracy moved from 87.5% to 100%; robustness-suite accuracy moved from 62.5% to 100%.

The measured change addresses two specific corpus observations: the old `rm -rf /` substring blocked targeted cache paths, while separated or long recursive/force flags were not consistently detected. The new policy parses command tokens, blocks recursive+force deletion when the target normalizes to the root (including the root wildcard form), and allows the tested targeted cache paths.

These are small, hand-curated offline results—not live-system, LLM, end-to-end remediation, or general shell-safety results. A perfect score on this corpus is not proof of overall safety or superiority across untested inputs. The command policy is defense-in-depth; it is not a general shell parser or a security boundary.

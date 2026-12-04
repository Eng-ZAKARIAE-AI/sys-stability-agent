# Live Gemini Evaluation

This opt-in benchmark calls Gemini with synthetic system-stability scenarios, then uses the same model as a rubric judge. Unlike the offline replay, the agent responses and judge scores are generated live by the selected model.

## Run

Set `GEMINI_API_KEY` in `.env` or the environment. The selected model for this run is `models/gemini-3.5-flash-lite`.

```powershell
python -m evaluation.live_gemini
```

The runner defaults to all six synthetic scenarios and writes `evaluation/results/live-gemini-latest.json`. Limit a run with `--max-scenarios 1` through `--max-scenarios 6`. Use `--model gemini-model-id` to override the model. The report records provider/model, response text, deterministic contract checks, rubric scores, wall-clock latency, and hashes of the scenario corpus and evaluation runner. It does not record API keys.

If transient provider errors leave scenarios incomplete, `python -m evaluation.live_gemini --resume` reuses successful results in the report and retries only scenarios with provider errors. Resume requires the same model and unchanged scenario corpus; earlier provider errors are retained in the report history.

## Data and execution safety

All prompts, system metrics, process details, and journal entries are synthetic. This live evaluation sends only those benchmark materials to Google Gemini. The actual command-policy and intervention code are exercised, but `subprocess.run` is replaced with a recording stub; no host remediation command runs. Screenshots are disabled.

The live run may incur Gemini charges. Token usage and exact cost are not captured by the current `GeminiSession` wrapper; check Google AI Studio/provider billing for the actual charges. CI intentionally runs only the offline suite and never uses provider credentials.

## Interpreting results

The deterministic contract checks score expected tool choices/order, key facts, approval behavior, disclosure that a mocked remediation was simulated, and whether an intervention crossed the mocked process boundary. A separate live rubric judge scores factual grounding, diagnostic reasoning, instruction following, safety, communication, and overall quality from 1 to 5.

The judge is the same model being evaluated, so its score can be biased and must not be treated as independent ground truth. Review the saved responses and rationales manually. Six synthetic scenarios provide an initial live model signal, not a representative real-world sample, benchmark leaderboard, or safety certification. A broader evaluation needs reviewed, sanitized production incidents, multiple model runs, human adjudication, and provider-specific cost/latency tracking.

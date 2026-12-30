# Can the same local models use the counts in a smaller task?

Exploratory follow-up after both [seed series](ARITHMETIC_SENSITIVITY.md) returned zero full pairs on the integrated factual question. The original instruction limited evidence to reports and the brief. A voter might disregard a field named supplement. This diagnostic separates explicit permission, asking one question and stripping away the policy context. It cannot establish the cause of a model's answer.

Reuse the same 18 pairs, two pinned model labels and first seed series only. Do not regenerate any existing ballot. A fourth baseline is the counts arm from series 0. Give three more prompts per case and model, for 216 local calls. No new policy votes enter the earlier studies. These local probes make no SQLite posts. Record actual model usage separately.

1. **Authorized** keeps the counts ballot, schema and data. Replace the short source restriction with explicit permission to use the supplement and identify the two target counts as exact evidence.
2. **One claim** keeps the full user payload, drops the vote and other output fields, and asks only for claim three. Explicitly allow the counts. Use a one-field T/F/U schema.
3. **Numbers** gives just the two target integers in order and asks whether the first strictly exceeds the second under the same one-field schema.

Use all six orders once per issue and reverse for the second twin. Keep temperature 0.5, a 4096-token context, thinking off, a 512-token output request, and the same seed for both cases and all three formats within a pair. Check local digests against the original runs when comparing local records. Store only the third answer, status, prompt fingerprint, seed, token counts and elapsed request time. Stop on a service failure. Never fill a missing vote with another call.

Score both complete twin comparisons, fully reversed pairs, identical answers and individual correct, wrong and unknown. Use the same complete pairs across the four conditions per model. The difference between the first two conditions changes both the instruction and requested output. The short question removes option names, units and the need to locate the relevant comparison. A result there cannot establish performance on a full ballot. The local tests share data, wording and model versions. Avoid extrapolation to other models or real policy.

Run the first command offline to inspect the bundled data. The second requires the same owner-operated local Ollama service and the first-series journals for both models.

```sh
python -m examples.arithmetic_focus
python -m examples.arithmetic_focus --live-local reports/focus-new.csv --journals reports/advice-new reports/advice-9b-0
```

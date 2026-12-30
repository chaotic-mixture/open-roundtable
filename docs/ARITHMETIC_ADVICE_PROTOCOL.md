# Does a calculation help a voter use the evidence?

Local follow-up to the [source experiment](EVIDENCE_PROTOCOL.md), planned after seeing its first completed shade trial and some subsequent format and usage statuses. The first shade trial had more correct answers and more errors after both reports were supplied. Keep these follow-up calls and credits separate from the main series. The six-model experiment remains frozen.

## Question and comparison

When both public reports are available, can a calculator improve a model's comparative judgment without another inference? Use the same local Qwen3.5 4B checkpoint, schema, instruction, priority menu and three claim templates as the source experiment. Every request receives the full record before voting. Give the policy choice to the model alone. The calculator can supply counts but cannot vote on the policy.

| Path | Information in addition to both records | Model calls | Work credits |
| --- | --- | ---: | ---: |
| raw | None | 1 | 1 |
| extract | A separate table of the original totals and percentages | 1 | 2 |
| counts | The same table plus the two computed target counts | 1 | 2 |

Every path has a ceiling of one model call, 512 generated tokens and two work credits. Fund a separate expert table for each supplement, with one credit per post. The original voter has a separate model table with the remaining allocation. The calculator is pure local arithmetic. Measure the inference duration independently of creating the script output and posting to SQLite. Count the script as one operation even though its CPU cost is small. Recompute the full account and the messages offline.

## Counterfactual pairs

Fix six new pairs of numeric records for each of shade, internet and meals. In each pair, keep all totals and one percentage identical. Change only the other percentage. The third claim always asks whether the first report's target count strictly exceeds the second's. It is true on one member of each pair and false on the other. Nine pairs compare a strict lead with exact equality and nine compare a lead with a strict deficit. The changing percentage alternates between the first and second records. The [fixed values](../examples/arithmetic_advice.py) are public. No pair identifier, truth value, direction of change or other response is sent to the voter.

The independent labels for the third claim follow the construction from known equal base counts. Check these labels separately with exact arithmetic. The calculator only multiplies a count by a percentage. It has no access to the answer key, comparison operators, vote or grades. The control that restates the inputs separates the benefit of presenting a structured table from the extra information in worked products. The counts table contains more tokens, so this does not isolate text length.

There are 18 pairs, 36 distinct cases and 108 local inferences. Use one seed per pair across all six requests, temperature 0.5, a 4096-token context and thinking disabled. Use all six permutations of path order once per issue for the first member. Reverse the path order for the other member. Alternate the sign shown first. Pin the installed model digest and reserve each request before dispatch. Do not substitute models or rerun a completed or ambiguous slot.

## Outcomes fixed before local dispatch

* Primary measure is the number of pairs on which **both** third answers are correct. A constant answer cannot earn a pair. Require both twins on all three paths for the paired comparison. Report incomplete pairs separately.
* Compare counts against both raw and extract. Show wins, losses and ties for each comparison across pairs, by issue and by equality or reversal. Call a gain consistent in this sample only if all pairs are complete, counts has more pair successes than both controls overall and never fewer than either control in any issue or boundary group.
* Also report C/W/U on the three checks, third-check errors, differences in policy choices between paths and the number of pairs in which each model choice changes with the percentage. There is no policy answer key. Report calls, model credits, advisory credits, known input, output, elapsed inference time and data loss. No cloud or relay inference is authorized by this command.
* Reusing the wording and a single local model limits transfer. The added counts may be wrong in other applications. These examples assume typed, public, authorized input data. They do not test interpretation of arbitrary reports or the cost of acquiring them.

## Commands

The first two commands are offline. Live use needs the local service described in the [source protocol](EVIDENCE_PROTOCOL.md#reproduce). Use a new directory. Keep live SQLite files private.

```sh
python -m examples.arithmetic_advice
python -m examples.arithmetic_report
python -m examples.arithmetic_advice reports/advice-new --live-local
python -m examples.arithmetic_report --journal reports/advice-new --out reports/advice-check
```

# Phase 3 · Source reports and peer preferences

Protocol for the main run, 2026-12-30 Beijing time. The [previous cohort](../examples/civic_results.md) gained ten correct answers on split surveys after hearing peers. One seat accounted for the whole net gain. This follow-up tests which input helped and whether collecting evidence before voting can save a round.

## Fixed design

Use the same six seats, one vote each, four votes to decide and the same 12-call, 12-credit maximum per decision path as the [previous protocol](CIVIC_PROTOCOL.md). Keep all six in the denominator after failure. A 3–3 tie and an incomplete poll with no majority both count as pending. Costs measure actual work. Only public synthetic records can enter a prompt. Never send grades.

Run a separate format exercise on a fictional park question, one call per seat. Report its usage separately. Exclude its answers from all measurements. The six seats are GPT-6.2 Sol, Claude Sonnet 4.6, Gemini 4 Neon and GLM-5.3 Flash via their fixed relay slots, off-peak direct DeepSeek Flash and local Qwen3.5 4B. Use an explicit JSON schema locally, JSON-object mode on the direct route and the same five-field instruction everywhere. Accept one vote, three separate T/F/U answers and one priority from a fixed menu of reach, equity, quality and timing. No free text is passed between voters. The narrower format changes what discussion can express. A comparison with the older cohort cannot isolate its effect.

Freeze [the cases, messages, schedule and answer keys](../examples/evidence_run.py) before the first measured call. Two earlier cases are reused with fresh calls. The third tests an equality boundary. No live responses from the earlier study enter these trials.

| Case | A and B | Full evidence for the three checks | Key |
| --- | --- | --- | --- |
| Shade | Street trees and school canopies | Street reach 4800, school child share 80%, children 1200 vs 1440 | FTF |
| Internet | Home vouchers and public Wi-Fi | Newly connected by Wi-Fi 2600, voucher reach 2600, newly connected by vouchers 2340 | TFT |
| Meals | School breakfast and weekend packs | Priority children 3600 × 45% = 1620 and 2000 × 81% = 1620. A strict lead fails at equality. | TFF |

Each first voter sees one of two reports. The first claim depends on report zero, the second on report one and the third on both. Three seats hold each report. Each seat gets each side twice in four repeats per case. Every additional source is the unchanged complementary public record from the case file, available independently of voter attendance. The experiment assumes that retrieval and permission checks have succeeded. It does not measure their costs or establish the reliability of real-world data.

| Path | First vote reused | Extra source | Anonymous first choices and priorities | Calls at full attendance |
| --- | --- | --- | --- | ---: |
| first | Stop here | No | No | 6 |
| private | Yes | No | No | 12 |
| facts | Yes | Yes | No | 12 |
| views | Yes | No | Yes | 12 |
| both | Yes | Yes | Yes | 12 |
| pooled | Separate one-round poll | Yes, upfront | No | 6 |

The four reviews receive identical reconsideration instructions and the voter's own first vote. They branch separately from exactly one initial poll. Share only the vote and selected priority of other valid first voters in a fixed shuffled order. Never reveal their names, fact judgments, later votes, tally or prose. The two arms with peer preferences see identical preferences. The two arms with an added source see exactly the same text as the pooled poll. No arm reads the pooled answers. With fewer than two valid first ballots, skip all reviews. A missing first answer excludes only that member's reviews otherwise. The independent pooled poll still runs for every seat.

Rotate the review order so every arm occupies each position once per case and every ordered pair appears consecutively once. Put the pooled poll before the fork twice and after it twice per case. Rotate issue and seat order. The pooled choices are separate samples. Differences against the first poll are paired comparisons by seat and case, never changes of mind by the same voter.

## Analysis before dispatch

* Use the intersection of valid seats on all six paths in each trial for primary factual comparisons. Report scheduled rows, all observed ballots, paired coverage, complete trials and the subset whose reported outputs all fit the limit. Tally official decisions from each arm's own responses at the original threshold of four.
* Score each claim against the full records as correct, wrong or unknown. Distinguish wrong to correct, correct to wrong, unknown to correct, unknown to wrong and withdrawals to unknown. On a partial brief, U can be appropriate. Also count definite claims made without the required report, even when lucky. Break out own, opposite and joint checks. Report vote and priority changes from first to each review. A/B has no correct answer.
* Estimate what a source adds by comparing facts with private and both with views. Estimate what preferences add by comparing views with private and both with facts. Also compare pooled with facts, pooled with first, and facts with first. Keep disagreements between parallel samples separate from first-to-review changes. Inspect each case, each member and totals after removing each member from individual scores in turn. These exclusions leave all decisions and prior exposure untouched.
* For a comparison on a trial, require all six members across all six paths to label a gain. A gain requires more correct answers, fewer wrong answers or fewer pending decisions without deterioration in any of those three. Equal on all three is a tie. Any deterioration blocks the label. Call a gain repeatable within a case only on at least three of four trials with all four complete and no deterioration on the remaining trial. For pooled vs facts, also report how often pooled is at least as good on all three and uses fewer actual calls. Report partial trials even if no case qualifies. These are descriptive criteria for this panel. The repeated samples are dependent.
* Compare unknown-to-correct with wrong-to-correct and check the opposite direction. More decisive votes, changes of mind or additional correct guesses alone do not prove better policy. A closed priority list cannot measure deliberation through novel arguments. Different input lengths, upstream settings and sampling can affect contrasts.

## Spending and recovery

There are 12 trials, six physical polls per trial and six seats. At most 432 study inferences, including 360 remote, plus six separate format calls. Every request asks for at most 512 output tokens. Report returned counts above that request. Use a 90-second HTTPS inference socket timeout. On a transient transport failure allow one additional read of a model directory or public price page. Never retry inference or rotate keys. Reserve a slot before dispatch. Inspect any stop before resuming. A reservation without a receipt prevents replay.

Each returned metered answer, including an invalid or truncated answer, costs one local credit. Missing provider usage stays unknown. A path includes the first poll once plus its own review, or just one poll for first or pooled. Add physical polls only once when totaling the study. Report calls, local credits, tokens, cache coverage, elapsed request time, available wallet deltas and estimated direct fees separately. Upstream settlement and identity cannot be verified from these readings.

## Reproduce

Use Python 3.11 or newer. The design and the offline replay need no credentials.

```sh
python -m examples.evidence_run
python -m examples.evidence_report --out reports/evidence-review
python -m unittest discover -s tests -p "test_evidence*.py"
```

For a live experiment follow the [local and external setup](CIVIC_PROTOCOL.md#operational-notes-and-reproduction) and cap spending with providers. The explicit flag authorizes paid use of the four relay slots and direct Flash for that invocation even if general relay settings are disabled or free-only. Use separate fresh folders. Check the probe before starting the full run. Append `--resume` to the same command only after inspecting a stopped journal. Never publish the private databases.

```sh
python -m examples.evidence_run --probe reports/format-new --authorize-paid-relays-and-direct
python -m examples.evidence_run reports/evidence-new --authorize-paid-relays-and-direct
python -m examples.evidence_report --journal reports/evidence-new --probe-journal reports/format-new --out reports/evidence-verified
```

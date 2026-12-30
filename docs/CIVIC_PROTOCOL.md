# When should a mixed panel hear its peers?

Prospective Phase 3 protocol, 2026-12-30 Beijing time. This is a separate study from the bus pilot and [local roster trials](DELIBERATION_PROTOCOL.md). The prior bus answers are excluded. The pilot selected the six seats that returned both valid ballots, before any run below. No claim of upstream independence follows from a gateway name.

## Design fixed before dispatch

Use the six [fictional dilemmas](../examples/civic_cases.py) three times, with fresh calls, the same wording, seat assignments and voting rights. Two options have equal costs. Neither policy has a ground-truth preference. Three short fact checks accompany each ballot. Their order, arithmetic and truth values are fixed independently of policy choices. A short English explanation is required, but only the three structured answers enter the fact score. No grade or correct answer is sent back to a model.

| Group | Options A and B | Independent full-information check, in claim order |
| --- | --- | --- |
| Direct | Bus fares or frequency | 30000 > 24000, wait drops by 15, 30000/100000 < 1/3. TTF |
| Direct | Bookmobiles or later library hours | 1200 < 1250, 1400 < 3200, 26 < 40. FTF |
| Calculation | Open classes or selective apprenticeships | 1270 unique students versus 1040, expected completions 914.4 versus 946.4, relative completion lift 19/72. FTT |
| Calculation | Targeted upgrades or universal insulation rebate | Universal adds 1683 installations and saves 706860 kWh versus 685440 targeted. The lift is about 3.13%. TFF |
| Distributed | Street trees or school canopies | Street reach 4800, school child share 80%, children 1200 versus 1440. FTF |
| Distributed | Home vouchers or public Wi-Fi | Newly connected by Wi-Fi 2600, total voucher homes 2600, newly connected by vouchers 2340. TFT |

Direct and calculation tasks give everyone the full brief. Each distributed task splits two complementary surveys between two sets of three members. Each seat sees one survey. The assignment reverses on the other topic. No extra survey is supplied by the runner during review. A member may learn the other figures from peer testimony, which may be wrong. The first two checks each concern one survey, the third needs both. An honest U (unknown) on incomplete evidence is separate from an incorrect assertion.

Use GPT-6.2 Sol, Claude Sonnet 4.6, Gemini 4 Neon and GLM-5.3 Flash via their previous relay slots, direct DeepSeek Flash during its authorized off-peak window and local Qwen3.5 4B. No substitution, rotation or additional voting rights. All six receive one vote each. Four matching votes decide. Three against three is a tie. Fewer than four for either option with missing ballots is incomplete. Both outcomes count as unresolved over all panels. Keep the denominator six even if an API fails.

1. **First.** Collect all independent first ballots before any review. Record the outcome of stopping here.
2. **Private.** Give each valid first voter the same material and their own initial ballot. Ask for a fresh fact check and a vote after considering an objection.
3. **Peers.** Branch separately from exactly the same first ballots with the same instruction. Add only the other valid first ballots, in a deterministic shuffled order without names. No tally, raw survey injection, later opinion or score is added.

Alternate which review runs first, nine each. Rotate issue and seat order. The second branches never read each other. Require at least two valid first ballots for either review. Missing and invalid votes are never carried forward. Do not infer individual changes for missing responses.

## Cost and evidence

For each strategy and trial allow 12 calls and 12 local message credits. Stop after six calls on the first strategy. A second round can add at most six. Each turn requests up to 512 generated tokens. Count provider-reported overruns. Services can have different context, cache, sampling, reasoning and billing policies. No equal-dollar or equal-token-spend assumption. Use the same request settings for a seat across strategies. A metered reply costs one credit even if truncated or invalid. Missing usage stays unknown. Each physical phase has a six-credit SQLite allocation. Summing the initial phase with one branch gives a two-round path. Count the shared first poll only once for the physical study. At most 324 inferences, including at most 270 external ones. A reservation before each request prevents automatic replay after interruption. Never resend ambiguous calls or retry to improve the score.

Report separate provider input and output, cache observations, call and credit counts, elapsed request time including route checks, visible wallet changes and estimated direct fees. Do not convert credits into money or sum dollars and yuan. The provider may not expose charges. Do not infer zero from a missing receipt. Gateway wallet changes can reflect other activity.

## Interpretation fixed before dispatch

Count A to B and B to A, net majorities and reversals separately. For each check classify correct, wrong or unknown against full evidence. Report wrong to correct (correction), correct to wrong (regression), unknown to correct (information gained), unknown to wrong and loss of knowledge to unknown separately. Count missing replies apart. Use the same seats with all three valid responses for paired comparisons. Also show all scheduled ballots, complete-panel sensitivity and resolution on every trial.

A repeat supports peer review for information if it adds correct checks over **both** stopping and private reconsideration without increasing wrong checks or unresolved decisions relative to either. A separate procedural gain requires resolving a previously pending issue that both alternatives leave pending without sacrificing factual coverage or increasing errors. Require six complete triplets for either signal. Call a topic repeatable within this run only with the same signal on at least two of three repeats and no loss of correct checks, increase in wrong checks or increase in pending outcomes against either baseline on the remaining complete repeat. Require all three complete for that label. Inspect error transitions even on gains. Examine split, unanimous, tied and incomplete first polls without filtering the batch. These small repeated panels are dependent. Higher agreement, a changed vote or a resolved tie alone cannot establish better policy. Scripted fact checks are available whenever all raw numbers are already shareable.

## Secondary analyses added during collection

The first two initial polls included invalid local replies. Four separate local format checks on those prompts yielded three valid replies. One JSON object had six fields. Only the shape was inspected. The source of individual rejected study ballots cannot be reconstructed. Keep all original settings in the main series. No diagnostic ballot enters any analysis.

Alongside the strict complete-panel criterion, report coverage and transitions for the same seats present in all three polls within a trial. As an exploratory sensitivity check, also retain the intersection of complete seats across all three repeats of each topic. Keep the six-seat decision rule regardless of who returned a ballot. These checks can suggest a pattern but cannot rescue an incomplete replication.

Replay three optional review policies from the existing calls. Buy peer review only after a 3–3 tie, only on distributed surveys, or only if initial claims disagree (both T and F on at least one claim). For other cases stop immediately. These simulated routes use no scores or second-round evidence to trigger a review. They omit any cost of classifying the input or collecting facts separately. They are descriptive, with the first bus returns already visible when these comparisons were selected.

During the second pass, after observing differences in valid ballot counts, add an exploratory resolution check. Withhold every vote by a seat missing any of that trial's three ballots and count pending decisions again at the original four-vote threshold. This is a tally replay. Peers may already have heard a valid first vote from a seat whose private or social ballot later failed. Also break down distributed checks by whether the source needed was the voter's own survey, the other survey or both. These diagnostics cannot change the primary test.

Also stratify matched checks by the factual answers in the **other** valid initial ballots a seat could hear. Classify asserted answers as correct only, wrong only, mixed or silent after removing U. This needs the answer key and is descriptive. No live policy gets to see this label.

During the third pass, after observing relay output counts above the requested limit, add a sensitivity analysis restricted to matched seat-trials with three known output counts at or below 512. No charges are removed. This does not simulate a strict upstream cutoff. The remaining members may have heard an excluded ballot. Pairwise transition counts for each branch supplement the common-triplet score.

## Operational notes and reproduction

After two anonymous price-page transport failures in the second pass, allow one additional anonymous GET after a two-second pause on subsequent price-page transport errors. Keep both recorded failures. Neither attempt reached inference. Do not repeat an inference, change a prompt, replace a provider or relax a check.

The optional local format diagnostic runs separately after collection. Reconstruct only the prompts actually dispatched to the local seat. Compare plain JSON with an explicit three-field schema on the same frozen requests, per-pair seed, local digest, temperature and output ceiling. Alternate order. Measure accepted ballots and resource use. No replacement vote or later peer prompt is derived from these diagnostic calls. Valid syntax cannot guarantee factual correctness.

The following commands require Python 3.11 or newer. The first prints the design. The next recomputes all paths from normalized rows. Both are offline.

```sh
python -m examples.civic_run
python -m examples.civic_report --out reports/civic-replay
python -m unittest discover -s tests -p "test_civic*.py"
```

The live command requires the owner-operated local Ollama service with cloud forwarding disabled and an installed qwen3.5:4b. Keep the project's private API configuration outside Git as described in the [API guide](API_TEST_GUIDE.md). The six relay slots are inherited from the transit pilot. This particular study uses only slots 1, 4, 5 and 6 in that order, checks each model in its own directory and uses the separately configured direct Flash key. A fresh folder is required. The explicit authorization flag temporarily permits paid relay routes for this experiment even when the generic relay is disabled or marked free-only. It does not change the file. Cap spending at the providers. Neither requested output length nor SQLite credits enforce a currency cap.

For a fresh configuration, keep the four `[policy]` switches from the guide. The additional sections below show the expected shape with no credentials. The v0.0.9 public template replaces the original relay label and address with placeholders. The runner still checks the original HTTPS host fingerprint and accepts either the original label or `panel`. Configure exactly one. The example address cannot authorize a live request. Only operators with the original route and authorized slots can repeat this particular live series. Offline verification is available to everyone. A service may change its model list, pricing, availability or hidden prompt, so a later run may differ.

```toml
[providers.deepseek]
model = "deepseek-flash"
api_key = ""
off_peak_only = true
timezone = "Asia/Shanghai"
mon_fri_allowed = ["00:00-09:00", "12:00-14:00", "18:00-24:00"]
sat_sun_allowed = ["00:00-24:00"]
on_unknown_time_or_price = "skip"
pricing_url = "https://api-docs.deepseek.com/zh-cn/quick_start/pricing/"
max_input_cny_per_million = 1.0
max_output_cny_per_million = 4.0

[relays.panel]
enabled = false
free_only = true
allow_key_rotation = false
dashboard = "https://relay.example"
# GPT-6.2 Sol, unused, unused, Claude Sonnet 4.6, Gemini 4 Neon, GLM-5.3 Flash
api_keys = ["", "", "", "", "", ""]
```

```sh
python -m examples.civic_run reports/civic-new --authorize-paid-relays-and-direct
python -m examples.civic_report --run reports/civic-new --out reports/civic-reviewed --language zh
```

An interrupted run retains a journal. Check the last slot and the provider status before adding `--resume` to the paid command. A recorded error stays recorded. An unfinished reservation blocks resumption. Completed receipts and skip records are never sent again. The kernel projection is rebuilt from the journal. Final verification compares phase balances, messages, ratification proposals and votes against an independent in-memory replay. A CSV alone allows recomputation of the arithmetic. It cannot prove provider origin or elapsed time.

The interactive report built from the original journal includes accepted public arguments. Keep it local. The public CSV withholds those arguments. It is sufficient for recalculating the metrics and rendering a ballot-only viewer. The local SQLite files and generated reports may contain research traces and stay outside the published inventory.

To examine local response formatting, run `python -m examples.civic_format reports/civic-new reports/local-format.csv --live-local` on the same local model with the original journal. The two variants share each stored prompt and seed. The file contains acceptance status and usage only. These extra local calls never debit the study tables.

## 中文说明

六席固定，三种策略共用首投。每题三次，核对直接读数、计算和信息分散三组。独立复投和听取同伴后复投分别从同一份首投出发。只给三道事实题评分，政策选项没有标准答案。把答错改对、未知补全、改错、缺票和未决分开统计。只有同一题三次完整、至少两次同时优于两条对照、其余无倒退，才报告组内重复收益。

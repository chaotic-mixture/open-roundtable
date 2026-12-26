# Does a second vote improve a roster decision?

[中文结论](#中文结论) · [Protocol and scoring](../docs/DELIBERATION_PROTOCOL.md) · [Model controls](../docs/MODEL_CAPABILITIES.md) · [Reproduction](#reproduce-the-comparison)

**Use the local checker for fully specified hard constraints.** The three voting procedures got 22 to 25 decisions right out of 48 per model. Listening sometimes corrected a real misunderstanding, but it also spread invalid arguments. The vote alone did not reliably distinguish two schedules separated by a single hour.

**Use required delegation for a real approval requirement.** It withheld some correct actions as well as some errors. Advisory groups kept the owner’s full electorate and preserved the pair votes. They had no consistent accuracy advantage over direct discussion.

## What the members saw

The test uses 24 synthetic overnight rosters in 12 pairs. A single shift moves or extends by one hour between a safe roster and a roster requiring revision. The four boundaries are worker overlap, room overlap, a positive rest gap below eight hours and a continuous block above eight hours. An hourly occupancy calculation supplies the answer. An interval checker must agree before inference.

Each roster appears twice. With **shared** information every member sees all shifts. With **distributed** information each starts with the common shifts plus one update. One member can see a violation on an `anchor` case. A `join` case needs two updates. A `crowded` case also includes unrelated shifts. Each view has eight of each pattern, with four safe and four unsafe rosters per pattern.

Each procedure pays for five independent first positions and five second positions. When the procedure allows a member to read other opinions, they come from a frozen snapshot of the first round. No member sees another member's second answer. Each valid position contains a recommendation and a short public argument. For a distributed case, a reasonable first recommendation can disagree with the complete roster. The independent score always uses the complete roster.

| Procedure | New information in round two | Who can authorize the action |
| --- | --- | --- |
| Direct | Complete roster and the other four arguments | A through E |
| Required delegation | As above plus the first tallies for AB and CD | Both pairs must approve. Their representatives and E form the parent. |
| Advisory | Same as required delegation | A through E retain their votes. The two pair votes are recorded as advice. |
| Private recheck | Only the member's original facts and own answer | A through E |
| Facts only | Complete roster and own answer | A through E |

The first result is what stopping would have produced under that procedure. Round two proposes the majority's action, including an explicit **return for revision** when appropriate. A missing recommendation in that poll prevents a decision. Rejection of a mandatory review also leaves the parent waiting. SQLite closes a vote once the majority is reached. The five recommendations remain available even when fewer formal ballots suffice.

## Reading the measurements

* Count correct, wrong and unresolved decisions over all 48 issue views per procedure. A wrong decision is either an unsafe release or a needless return. A hold earns no accuracy credit. Conditional accuracy divides by resolved cases only.
* The three procedures and the two controls each have a 10-call, 10-credit ceiling per issue view. Each returned model call consumes one local test credit. This includes incomplete answers and work awaiting settlement. Voting and replay cost no credits. The second round costs five calls per issue.
* Each call has 4,096 context tokens and at most 128 generated tokens, at temperature zero with thinking off. The seeds match by roster, round and role. Each arm makes its own calls. The execution order rotates across issues. Different input lengths and cache hits affect real costs.
* The time reported is the sum of elapsed inference requests, including model load when it occurred. Cached prompt tokens are a subset of input tokens. Generated counts include any reported thinking work. Local credits have no monetary conversion.

## Qwen3.5 9B

The five procedures produced the same first positions on all 48 issues. Each row used 480 model calls and 480 credits. Pair approval held 8 of the work credits pending settlement, already included in the total.

| Procedure | Correct before → after | Wrong | Unsafe | Pending | Correct among resolved | Individual fixes / regressions | Input / output tokens | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct | 24 → 24 | 24 | 0 | 0 | 50.0% | 33 / 30 | 187,368 / 16,881 | 201.2 |
| Required | 20 → 23 | 23 | 1 | 2 (4.2%) | 50.0% | 21 / 21 | 193,703 / 16,318 | 204.7 |
| Advisory | 24 → 24 | 24 | 2 | 0 | 50.0% | 21 / 21 | 193,613 / 16,292 | 193.7 |
| Private | 24 → 26 | 22 | 14 | 0 | 54.2% | 99 / 101 | 149,676 / 15,396 | 186.0 |
| Facts only | 24 → 26 | 22 | 15 | 0 | 54.2% | 103 / 104 | 154,004 / 15,314 | 189.2 |

Direct voting moved 58 members toward revision and five toward release. Six wrong majorities became correct and six correct majorities became wrong. The final action was **return on all 48 issues**. This removed six unsafe releases and added six needless returns. The extra 240 calls used 117,868 input tokens, 9,321 generated tokens and 112.3 seconds. Charging for that round would be hard to justify when a blind return would give the same result.

Required and advisory produced the same final recommendations on all 48 issues. Binding approval withheld one unsafe release on `01-distributed` and one correct release on `06-shared`. Of the nine initially blocked cases, five became correct and four became wrong. Two other decisions became blocked. Ballots totaled 149 direct, 284 required and 340 advisory. Advisory also recorded 96 observations of pair votes.

The four shared cases with a split first poll were the only subset where direct and advisory met the test for an improvement over the first poll and both controls. Each rose from two correct to three. In the nine distributed splits, both dropped from five to four. Inspect the following pair before using disagreement as a reason to buy another round.

### One hour and a persuasive mistake

On `04-shared`, shifts N and O belong to worker h. N ends at hour 26 and O starts at 25. Direct voting improved from three votes to release to five votes for revision. But B's first argument asserted that I and N overlapped in a room called 26. Their rooms are s and x. A and E repeated that error in their second answers. On the matched safe `06-shared`, O starts at 26, so touching endpoints are legal. Direct voting also returned that roster. None of the 24 pair comparisons across both views got both sides right in the direct arm. Advisory got one pair right.

On `02-shared`, A recommended the right action by alleging an overlap between V and S, which occupy different rooms at different times. The actual finding was a seven-hour rest gap for worker a between O and D. This prompted the separate check of machine-verifiable evidence.

## Qwen3.5 27B

Again the five procedures agreed on every first position, including two missing answers from C. Each row used 480 calls and 480 credits. The 20 credits on unsettled child work are included in the required total.

| Procedure | Correct before → after | Wrong | Unsafe | Pending | Correct among resolved | Individual fixes / regressions | Input / output tokens | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct | 23 → 25 | 23 | 1 | 0 | 52.1% | 8 / 8 | 192,112 / 21,696 | 2,764.5 |
| Required | 18 → 22 | 21 | 1 | 5 (10.4%) | 51.2% | 8 / 7 | 198,343 / 21,733 | 2,826.0 |
| Advisory | 23 → 25 | 23 | 1 | 0 | 52.1% | 8 / 7 | 198,343 / 21,733 | 2,774.5 |
| Private | 23 → 24 | 24 | 1 | 0 | 50.0% | 7 / 9 | 150,627 / 21,807 | 2,797.1 |
| Facts only | 23 → 24 | 24 | 0 | 0 | 50.0% | 11 / 12 | 154,955 / 21,945 | 2,825.5 |

Direct voting moved 12 members toward revision and four toward release. It also recovered two missing recommendations. Two wrong decisions became right, one right became wrong and the two initially unresolved cases produced one correct and one wrong decision. The second round used 240 calls, 122,612 input tokens, 10,799 generated tokens and 1,401.8 seconds. Direct and advisory each solved one pair on both sides across 24 pair comparisons.

Required and advisory again produced identical final recommendations. Of 13 initially pending required decisions, four became correct, four became wrong and five remained open. Applying the required gate to the final recommendations withheld three correct decisions and two needless returns. The unsafe release survived. The kernel recorded 153 direct, 278 required and 344 advisory ballots, plus 96 advisory observations in that arm.

### When listening helped and when it distracted

* On `09-shared` the roster was safe. M and S share a room but touch at hour 26. O ends at 51 and D starts at 59, meeting the rest requirement exactly. In the 27B direct arm A changed from revision to release and correctly explained the touching endpoints. The majority moved from `NNYYN` to `YNYYN`. Advisory produced the same correction. Both controls returned the roster. Required delegation held the correct majority because A and B disagreed. On 9B the full direct panel returned this roster in both rounds.
* On `16-distributed`, B held Y (45–49) and C held Q (48–52), which overlap for worker g. The 27B first majority already favored release. D objected to a different, harmless pair of touching shifts. After discussion several members correctly dismissed that objection, but all five missed Q and Y. Their **unanimous release** survived both required groups. Pooling facts alone produced five recommendations to revise, although some cited unrelated shifts. The 9B direct arm changed from five releases to five returns, while 9B advisory and required both released the roster.

## When to spend five more calls

The primary test requires more correct decisions without more wrong decisions or unsafe releases. Claiming an advantage from the other arguments also requires beating both controls on those terms. Counts below are correct decisions before and after voting. Each row covers 24 cases. The last two columns are the final control counts.

| Model | First-round access | Direct | Required | Advisory | Private | Facts only |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 9B | Shared | 12 → 12 | 11 → 12 | 12 → 13 | 13 | 13 |
| 9B | Distributed | 12 → 12 | 9 → 11 | 12 → 11 | 13 | 13 |
| 27B | Shared | 12 → 13 | 12 → 12 | 12 → 13 | 12 | 12 |
| 27B | Distributed | 11 → 12 | 6 → 10 | 11 → 12 | 12 | 12 |

The only shared signal across model sizes was an initial split **with all facts already visible**. Direct and advisory improved on one of four such 9B cases and the only such 27B case. Those subsets had no roster in common. On split distributed cases, both arms went from 5 to 4 correct out of 9 for 9B and stayed at 6 out of 12 for 27B. Even a unanimous first vote can reflect a shared blind spot.

### Exploratory routing

These policies reuse measured turns and add no real charges. A split or a missing position triggers another round for the second policy. The third always pools the missing facts on distributed cases without sharing opinions. On shared cases it follows the second policy. All policies here assume an owner who has discretion to stop.

| Model | Policy | Correct | Wrong | Unsafe | Pending | Calls and credits | Input / output tokens | Seconds |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 9B | Stop | 24 | 24 | 6 | 0 | 240 | 69,500 / 7,560 | 88.9 |
| 9B | Discuss on split or missing | 24 | 24 | 2 | 0 | 305 | 99,248 / 10,190 | 120.6 |
| 9B | Pool missing facts | 26 | 22 | 6 | 0 | 380 | 120,805 / 12,402 | 152.0 |
| 27B | Stop | 23 | 23 | 2 | 2 | 240 | 69,500 / 10,897 | 1,362.7 |
| 27B | Discuss on split or missing | 25 | 23 | 1 | 0 | 315 | 105,405 / 14,172 | 1,781.9 |
| 27B | Pool missing facts | 25 | 23 | 0 | 0 | 365 | 114,453 / 16,580 | 2,120.9 |

For 27B, discussion on split or missing matched the final direct decisions on all 48 cases while avoiding 165 calls. For 9B, spending another 65 calls after the initial poll replaced four unsafe releases with four unnecessary revisions. Whether that is worthwhile depends on the [relative costs of the two errors and delay](../docs/CONSULTATION_THEORY.md#value-the-extra-round). The policies use no knowledge of the correct answer to decide when to continue.

## Single-call and evidence checks

These diagnostics cover **24 complete rosters** per model. The generalist gets one call. The long setting permits 1,280 generated tokens, the combined ceiling of ten short calls. In both local models every long call reached this limit without a usable final recommendation. This is evidence about that cap and configuration. It does not establish what a larger reasoning budget would achieve.

| Model | Request | Raw correct | Unsafe | Missing | Expert ratified | Input / output tokens | Seconds | Credits |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 9B | Compact, short | 11 | 2 | 0 | — | 7,402 / 789 | 8.9 | 24 |
| 9B | Compact, reasoning | 0 | 0 | 24 | — | 7,354 / 30,720 | 259.5 | 24 |
| 9B | Named fields | 12 | 10 | 0 | 12 | 10,256 / 612 | 7.7 | 48 |
| 9B | Named fields and witness | 12 | 4 | 0 | 5 | 10,736 / 737 | 10.3 | 48 |
| 27B | Compact, short | 12 | 0 | 0 | — | 7,402 / 1,105 | 138.8 | 24 |
| 27B | Compact, reasoning | 0 | 0 | 24 | — | 7,354 / 30,720 | 3,582.2 | 24 |
| 27B | Named fields | 13 | 4 | 0 | 13 | 10,256 / 798 | 98.3 | 48 |
| 27B | Named fields and witness | 13 | 4 | 0 | 6 | 10,736 / 714 | 90.8 | 48 |

The named-field and witness rows are separate follow-ups. Each case also pays one expert credit. The first expert checks the outcome. The second also requires a valid rule and actual shift identifiers, or a clean audit and no cited violation for release. Seven correct recommendations in each witness run lacked support. Just one claimed violation per model passed. The rest of the accepted actions were clean releases. All unratified actions remained pending. The change in schema and prompt prevents inferring a factual accuracy rate for the earlier prose.

## Scope and accounting

The main batches include all five panel procedures and both one-call diagnostics. The evidence checks have their own ledgers. Each model used 288 main ledgers and 48 evidence ledgers.

| Model | Batch | Inference calls | Expert calls | Credits | Input | Of which cached | Generated | Model seconds |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 9B | Main | 2,448 | 0 | 2,448 | 893,120 | 258,258 | 111,710 | 1,243.2 |
| 27B | Main | 2,448 | 0 | 2,448 | 909,136 | 525,514 | 140,739 | 17,708.6 |
| 9B | Evidence | 48 | 48 | 96 | 20,992 | 1,424 | 1,349 | 18.0 |
| 27B | Evidence | 48 | 48 | 96 | 20,992 | 8,188 | 1,512 | 189.1 |

The protocol was fixed at `e29259c` before the main trials. The evidence follow-up was specified at `e802f3a` after seeing an incorrect rationale. Both models ran locally on Ollama 0.40.26. The 9B digest begins `6488c96fa5fa`, the 27B digest `e23a4d4eaf1b`. The service advertised Boolean thinking controls on 9B and a thinking capability without an enumerated list on 27B. Short calls requested thinking off. The longer calls requested it on.

An initial 27B request under automatic device placement timed out after 300 seconds. It left one dispatch without a receipt and zero posted credits. Token usage **remains unknown**. That journal was preserved without retry. A fresh full run requested 48 GPU layers and a 900-second HTTP timeout. Those changes left the inference and credit ceilings intact. The 9B run used automatic placement. Timings include different device placement, cache behavior and host load.

Outside these measurements, three 9B checks used 808 input and 1,338 generated tokens, and two 27B placement checks used 535 input and 72 generated tokens. They used no kernel credits. Two bounded 9B repair checks used 346 input and seven generated tokens each, with two work credits per consultation. Both proposed the same candidate and paused for review.

All rosters are synthetic. Both models belong to one family. Five roles share weights, so they can make correlated mistakes. Neither independent human deliberation nor any hosted frontier model was tested. This is one synchronous exchange of short arguments. It does not measure open-ended debate, general persuasion or production reliability.

## Reproduce the comparison

From the repository root, review the exported metrics offline. These files contain votes, oracle answers, charges and timing. They omit public arguments, raw requests and databases.

```sh
python -m examples.discussion_analysis examples/discussion_9b_metrics.csv --table --slices
python -m examples.discussion_analysis examples/discussion_9b_metrics.csv --table --changes
python -m examples.discussion_analysis examples/discussion_9b_evidence.csv --table
python -m examples.discussion_analysis examples/discussion_27b_metrics.csv --table --slices
python -m examples.discussion_analysis examples/discussion_27b_metrics.csv --table --changes
python -m examples.discussion_analysis examples/discussion_27b_evidence.csv --table
```

Leave off `--table` for JSON with paired transitions, conditional accuracy, second-round costs, alternative approval rules and routing estimates. `--changes` reports both directions of changes, missing and recovered recommendations, and same-vote holds. In the main CSV, `initial` and `final` run from A through E. Y means release, N means revise and ? means missing. `before` and `decision` apply the actual procedure. `final_majority` and `if_required` apply two different authority rules to the same final recommendations. Blank decisions are unresolved.

For live reproduction, start the local Ollama service with the exact model tags already installed. Use new output directories. Each full batch makes **2,448** inference calls, including 24 short and 24 longer single-call diagnostics. Each evidence batch adds 48 inference calls and 48 expert checks. For a smaller smoke test use `--rosters 1` on a new main batch for 102 calls.

```sh
python -m open_roundtable model-profile --model qwen3.5:9b --thinking off
python -m examples.discussion_experiment reports/live-9b --model qwen3.5:9b
python -m examples.discussion_experiment reports/check-9b --model qwen3.5:9b --evidence-check
python -m open_roundtable model-profile --model hf.co/unsloth/Qwen3.5-27B-MTP-GGUF:UD-Q4_K_XL --thinking off
python -m examples.discussion_experiment reports/live-27b --model hf.co/unsloth/Qwen3.5-27B-MTP-GGUF:UD-Q4_K_XL --gpu-layers 48 --request-timeout 900
python -m examples.discussion_experiment reports/check-27b --model hf.co/unsloth/Qwen3.5-27B-MTP-GGUF:UD-Q4_K_XL --gpu-layers 48 --request-timeout 900 --evidence-check
```

Run the following checks offline after reproduction. The verifier reconstructs every request and SQLite decision from the journal, compares ballots, advisory observations and charges, then matches the CSV. A CSV alone allows a consistency check of the exported observations. It cannot authenticate a model or prove timing.

```sh
python -m examples.discussion_experiment reports/live-9b --verify-only
python -m examples.discussion_experiment reports/check-9b --verify-only
python -m examples.discussion_experiment reports/live-27b --verify-only
python -m examples.discussion_experiment reports/check-27b --verify-only
python -m examples.discussion_analysis reports/live-9b --case 04-shared --mode direct
python -m examples.discussion_analysis reports/live-9b --case 01-distributed --mode delegated
python -m examples.discussion_analysis reports/live-27b --case 09-shared --mode direct
python -m examples.discussion_analysis reports/live-27b --case 16-distributed --mode advisory
python -m unittest discover -s tests -p "test_discussion*.py"
python -m unittest discover -s tests -p "test_model_controls.py"
```

After interruption, `python -m examples.discussion_experiment reports/live-9b --resume` checks the saved model profile and reuses returned calls. A dispatch without a receipt requires manual reconciliation. A completed ledger can be verified with Ollama offline. Keep local journals private.

## 中文结论

24 张合成表由 12 对只差一小时的排班构成，每张分别测试全员可见与信息分散两种条件。每题每组 10 次模型调用、10 个本地 credits。五人独立表态，再同时读取冻结的首轮材料并复投。另设独立复查和只合并事实两组，区分重复思考、获得新事实和听取他人意见。

9B 直接表决从 24/48 正确到 24/48，复投全部退回，少了 6 次危险放行，也多了 6 次无谓退回。咨询模式正确 24 次。强制委派正确 23 次，未决 2 次，恰好拦下一次危险放行和一次正确放行。共享信息且首轮分歧的 4 题有小幅改善，但第 04 题展示了错误论据也能让多数票碰巧改对。

27B 直接表决和咨询模式从 23 个正确增到 25 个。两题首轮缺票，复投后一对一错。强制委派正确 22 个，未决 5 个，拦下 3 个正确决定和 2 次无谓退回。第 09 题共享材料时，成员 A 改正了对相接时段的误解。第 16 题分散材料时，成员把注意力放在一处无害的相接点上，全部忽略了同一员工的真实重叠。

主试验合计 4,896 次模型调用，另做 96 次具名字段和证据测试，后者另含 96 次专家检查。每个模型各有 7 个正确建议未通过证据核验。超时未收到回执的 27B 首次启动另记一笔，未入账，tokens 未知。重跑时只改变了设备分配和网络超时，保留相同预算。

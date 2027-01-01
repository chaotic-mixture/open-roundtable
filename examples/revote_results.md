# When is a second vote worth buying?

Phase 3 · New six-seat trial · 2027-01-01 · [中文摘要](#中文摘要) · [Protocol](../docs/REVOTE_PROTOCOL.md) · [Pre-dispatch registration](revote_registration.json)

**Give everyone the checked facts first.** If the decision still needs a fourth vote, another poll can be useful. With both cards available the selective policy spent 18 extra calls, settled two of three ties and introduced two errors. A blanket second vote spent 72 extra calls, fixed one tie and lost one existing majority. Neither review policy met the registered test for repeatable gains against one informed poll on any issue.

The same trigger performed poorly as a test for missing information. Voting stopped on 11 of the 12 split first polls. The selective path eventually settled all 12 policy choices but left 128 of 216 facts unknown. **A majority does not establish that voters saw the evidence.**

## Results by information condition

The two blocks use the same 12 pooled polls. A row shows what one path actually used, including its first vote. Never add path costs. C/W/U are correct, wrong and unknown checks. W→C is a factual correction, C→W a new error and U→C a newly answered question. The last three compare the same voter with their own first ballot. In each block the denominator is the intersection of valid seats across all required polls. Each official decision still needs four votes.

| First evidence | Path | C/W/U | W→C | C→W | U→C | Switched | Pending | Missing | Calls | Credits | Known tokens | Request s |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Both | Pooled | 183/11/16 | – | – | – | – | 3/12 | 0/72 | 72 | 72 | 46,169 | 311.044 |
| Both | Full | 189/10/11 | 5 | 3 | 14 | 16 | 3/12 | 2/72 | 144 | 142 | 99,666 | 692.591 |
| Both | Selective | 190/13/7 | 0 | 2 | 9 | 5 | 1/12 | 0/72 | 90 | 90 | 59,658 | 401.588 |
| Split | Pooled control | 189/11/16 | – | – | – | – | 3/12 | 0/72 | 72 | 72 | 46,169 | 311.044 |
| Split | First poll for reference | 58/19/139 | – | – | – | – | 1/12 | 0/72 | 72 | 72 | 45,302 | 350.534 |
| Split | Full | 194/19/3 | 9 | 2 | 129 | 23 | 1/12 | 0/72 | 144 | 144 | 101,671 | 773.725 |
| Split | Selective | 71/17/128 | 2 | 0 | 11 | 3 | 0/12 | 0/72 | 78 | 78 | 49,741 | 391.049 |

The same pooled responses scored 189/11/16 on all 216 checks. Two missing full reviews reduced the ready comparison to 210 checks, removing six correct pooled answers from that comparison. All split trials were complete. A change in the denominator explains the two pooled rows.

### Where the extra round helped

* **A tie with incomplete evidence.** On the fourth swimming trial the split first vote tied, with 5 correct, 2 wrong and 11 unknown checks. Both live reviews switched three voters to A, reached 6–0 and got all 18 checks right. The one-round pooled control had already resolved the choice with 17 correct and one unknown. The strong improvement concerns the choice after a split first vote. Providing complete evidence up front was cheaper.
* **A tie over service priorities.** Both repair options reached 1,080 priority residents. Informed voters tied three times. The selective samples settled two ties but changed two correct judgments of “more than 1,080” into errors. The full samples settled one tie with no new error. A second vote can help choose between fixed desks and mobile workshops. Use an exact comparison to evaluate the threshold.
* **Close numbers with a majority.** The language options served 1,300 and 1,320 priority households. Full review improved factual results in all three complete ready trials. Repeat 2 had a missing ballot, so the result fails the four-complete-trial requirement. The choice stayed B throughout. This is a reason to test a numerical check even when voters agree.
* **A settled choice with sufficient evidence.** The informed swimming first polls all chose A. Full review corrected no wrong answers, changed three correct answers to errors on “fewer than 1,050” when the count was exactly 1,050, and lost one decision. The incomplete 3–2 result retained the six-seat threshold. The missing vote alone cannot explain how the others changed their minds.

With split evidence, 123 of the 129 unknowns filled correctly by full review involved the missing card or a comparison requiring both. Another 10 unknowns became wrong. Since the new evidence and peer preferences arrived together, this cannot isolate the effect of hearing peers. In the ready condition a fresh sample can change a vote even without new facts.

### What the trigger actually changed

The dispatcher stopped 20 times and requested four fresh selective polls. Every trigger was a 3–3 tie. These are the four cases in which both branches paid for six new votes with identical prompts.

| Trial | First A/B | Full A/B | Selective A/B | First C/W/U | Full C/W/U | Selective C/W/U |
| --- | --- | --- | --- | --- | --- | --- |
| Repairs, ready 2 | 3/3 | 3/3 | 1/5 | 15/0/3 | 17/0/1 | 17/1/0 |
| Repairs, ready 3 | 3/3 | 1/5 | 2/4 | 15/0/3 | 18/0/0 | 17/1/0 |
| Repairs, ready 4 | 3/3 | 3/3 | 3/3 | 15/0/3 | 15/0/3 | 18/0/0 |
| Swimming, split 4 | 3/3 | 6/0 | 6/0 | 5/2/11 | 18/0/0 | 18/0/0 |

Both reviews start from the first poll. Neither sees the other review. Their new samples differed on 3 of 24 choices and 5 of 72 factual checks. One pair differed on whether the issue was settled. That difference arose on a trial where both policies had made the **same** decision to review.

In the 20 stopped trials, selective voting retained every first majority by construction and used 120 fewer calls. Full review lost two of those majorities. On the 11 stopped split trials, however, continuing produced 123 additional correct answers, two more errors and 125 fewer unknowns. On the nine stopped ready trials, continuing produced just one net extra correct answer and one fewer error on matched seats, with two missing ballots. The value of stopping depends on what voters already know.

One separately [registered priority check](revote_priority_registration.json) was designed after observing the first eight decisions. Its [eligibility rule](../docs/REVOTE_PRIORITIES.md) required fewer than four triggers in the main study. Exactly four occurred. The check made **zero** live requests. Its synthetic regression fixtures supply no observations for this report.

## Receipts and limits

| Recorded stage | Attempts | Valid | Model credits | Known tokens |
| --- | ---: | ---: | ---: | ---: |
| First polls, both conditions | 144 | 144 | 144 | 91,471 |
| Full reviews only | 144 | 142 | 142 | 109,866 |
| Selective reviews only | 24 | 24 | 24 | 17,928 |
| Unique work | **312** | **310** | **310** | **219,265** |

* Each seat received 52 requests. The 260 external and 52 local attempts produced 183,636 known input and 35,629 known output tokens. Request times summed to 1,597.375 seconds. Elapsed journal time was 1,696.068 seconds including pauses. The 120 skipped positions did no work.
* Three original calculation messages used three more internal credits, for **313 credits** in total. SQLite recorded 52 citations. Relative to reposting once per open poll this avoids 49 repeated posts. The three local computations took 0.1404 ms excluding validation and storage. All paths received the expert's visible counts. There was no live control without the expert, so these data cannot measure its causal accuracy benefit.
* Two DeepSeek full-review submissions returned transport errors, on language access 2 and swimming 3 with both cards ready. Their fees and tokens are unknown. Neither missing vote was filled from the first poll. No inference was retried. Restricting ready comparisons to the ten complete trials gives pooled/full/selective pending counts of 3/2/1 and errors of 9/7/11. Holding observed answers fixed, the two missing ballots could lift full review from 189 to at most 195 correct answers. This bound says nothing about missing speakers' influence.
* Nine Gemini receipts reported 513–812 output tokens against the request for 512. The call and internal credit ceilings held. Equal ceilings do not guarantee equal use. Restricting matched seats to those with usage within the requested limit leaves ready C/W/U at 174/11/16, 180/10/11 and 181/13/7 in pooled/full/selective order. The error counts are unchanged.
* The 52 observable relay wallet windows around the GPT seat showed a combined decrease of USD 0.00525154. Fifty metered direct replies imply CNY 0.02138396 at the checked rate. There is no complete invoice or charge attribution for the other relays, unmetered attempts or local hardware. The two currencies stay separate.

These results cover a small fixed panel on synthetic, closed ballots. Anonymous priority codes express limited reasons. No open debate, independent operator identities, causal persuasion or population-level effect was verified.

## What was tested

The [previous comparison](evidence_results.md#conditional-reviews) asked what might have happened if a decision to review had been made earlier. Here the dispatcher **committed the decision in SQLite before either review**. An eligible selective branch requested fresh votes even when the full branch had already returned its answers. Each branch saw only the first poll and the registered evidence. A skipped review had no model request.

The trigger was fixed locally at **03:34:29 UTC**. The first slot started at **04:00:11 UTC** on the same day. This ordering is recorded in the private journal. The public fingerprints can be checked offline, but do not provide an external timestamp.

| Policy | First poll | What happens next |
| --- | --- | --- |
| Pooled upfront | Both public reports and calculated counts for everyone | Stop after one poll |
| Full review | Split or ready | With at least two valid first voters, invite each of them back |
| Selective review | Same first poll as full | Invite those voters back only if at least two voted and neither option reached four |

The original panel was GPT-6.2 Sol, Claude Sonnet 4.6, Gemini 4 Neon, GLM-5.3 Flash, DeepSeek Flash and local Qwen3.5 4B. A choice always required four votes. The first four used the original relays. DeepSeek used the configured off-peak direct route. The local model digest had to stay fixed. Provider labels do not establish who operated the underlying models.

Three new fictional choices cover language access, neighborhood repair services and swimming provision. Each ran four times under both information conditions. Each trial allowed up to **12 model calls and 12 model credits per path**. Every seat had a requested limit of 512 output tokens. A non-voting expert computed both counts for each issue once. Its three credits came from a shared setup account. No path had to pay again for the same source.

* In **split**, three voters saw the A card and three the B card. Every seat received each side twice per issue. Review supplied the missing card and peers' anonymous A/B choices and priority codes.
* In **ready**, all voters saw both cards at the start. Review added peer preferences and the opportunity to reconsider. The ready first poll also serves as the pooled baseline for both conditions.
* Each pair of reviews used the same prompts, in separately issued requests. Arms and initial conditions alternated in order. A missing review stayed missing. Stopping retained the first ballots. A failed call was never resent.

Scores use three factual checks per seat valid on every compared path in that trial. Each condition can have a different set of matched seats even though it uses the same pooled ballots. Official decisions and missing votes include every seat. A wrong answer corrected is distinct from an unknown filled in. Unknown can be appropriate with incomplete evidence. A/B expresses a preference and has no answer key. The [theory note](../docs/CONSULTATION_THEORY.md#what-a-live-trigger-changes) separates the effect of stopping from differences between two new samples after the same trigger.

## Reproduce offline

Use Python 3.11+ from the repository root. The following commands need no accounts, network, model server or third-party packages. Choose unused paths for the report folders and archives.

```sh
python -I -B examples/revote_verify.py
python -m examples.revote_report --out reports/revote-offline --bundle reports/revote-offline.zip
python -m examples.revote_report --language zh --out reports/revote-offline-zh --bundle reports/revote-offline-zh.zip
python -m unittest discover -s tests -p "test_revote*.py"
```

Open `index.html` in a generated directory. Filter by issue, evidence at the first poll, review decision or ballot coverage. Change the pair of policies to compare gains, losses, savings and incomplete trials. Select one trial to see each vote, priority and graded claim. The spending section always shows the whole cohort. Extract the archive and run `python -I -B verify.py` inside `phase3-revote` for an independent calculation without the project.

| Public file | What to check |
| --- | --- |
| [Registered plan](revote_plan.json) | Exact briefs, numerical inputs, key, voter order and instructions |
| [First decisions](revote_gates.csv) | 24 first counts, digests of valid ballots, dispatch cutoffs, permissions and actual review attempts |
| [Turn records](revote_turns.csv) | All 432 scheduled positions, including explicit skips, measured failures and valid votes |
| [Path metrics](revote_metrics.csv) | 96 rows covering the three policies plus each condition's first poll for reference |
| [Consumption](revote_usage.json) | Unique physical calls, timing, expert citations, missing receipts and separate monetary measures |
| [Standalone verifier](revote_verify.py) | Recompute the request fingerprints, trigger decisions, outcomes and charges using only the standard library |

A **new paid run** requires the original routes, local configuration, a fresh registration and explicit authorization. See the [live commands and restart rules](../docs/REVOTE_PROTOCOL.md#commands). After completion, verify the private journal against the reconstructed ledger with `python -m examples.revote_report --journal reports/new-review --registration reports/new-registration.json --out reports/new-reviewed`. The journal, local identity and service configuration stay private. Sampling again need not reproduce these ballots.

### Read the evidence

* `arm` records a physical stage. `first`, `full` and `selective` refer to the actual first poll and the two separately requested reviews. `path` includes its first poll. `pooled` reuses the ready first poll of the same issue and repetition. The extra `first` path is a reference point. A skipped position with zero attempts costs no inference. Missing final ballots are calculated after applying the stop rule.
* `C`, `W` and `U` mean correct, wrong and unknown. In the metrics file, `WC` is wrong to correct, `CW` is the reverse, `UC` fills an unknown correctly and `UW` fills it incorrectly. `CU` and `WU` are withdrawals. `AB` and `BA` count changes of choice. These transitions compare each policy to its own first poll. `pair_` uses all available before/after pairs. `within_` restricts the common panel to seats with usage within the requested limit. `all_` uses every valid final vote.
* `pending` includes complete ties and incomplete polls with no four-vote majority. `missing` counts vacant final seats even if the policy was resolved. `settled`, `lost` and `reversed` compare actual decisions. For a repeatable gain, all four trials of a given issue and condition must be complete, at least three must improve and none may worsen. Improvement means more correct checks, fewer errors or fewer pending decisions with no loss on any other measure.
* `attempted` counts inference submissions. The internal ledger charges once for a vote or a metered reply. An attempt without either remains in the call count. Wallet changes measure observation windows and can include unrelated activity. For direct receipts with cache counts the estimate uses CNY 0.02 per million cached input tokens, 1 per million uncached input tokens and 4 per million output tokens at the observed off-peak rates. [DeepSeek price schedule](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/) Neither measure establishes a final bill. Summed call time includes checks around the requests. Journal time also spans pauses and excludes final reconstruction.

## 中文摘要

**优先一次给齐核算过的材料。** 材料已齐时，按需复投比一次投票多花 18 次调用，将未决从 3/12 降至 1/12，但错误从 11 项增至 13 项。它补对了 9 项未知，也把 2 项正确判断改错，没有纠正原有错误。全面复投多花 72 次调用，纠正 5 项、改错 3 项，未决仍为 3/12。两种复投都没有在任何一题上稳定优于一次给齐。

**材料分散时，先补证据。** 只看票数会让 11 组提前结束。按需组最终 12 组都形成了决议，但仍有 128/216 项未知。全面复投纠正 9 项，补对 129 项未知，其中 123 项需要另一张材料或两张一起看。补材料与听取同伴偏好同时发生，无法把改善全部归因于讨论。

四次平票里，三次来自材料齐全的社区维修题，一次来自材料分散的游泳题。后者两个分支都从 3 比 3 变成 6 比 0，18 项全对。维修题按需组解开两次平票，但两次都把恰好 1,080 判成超过 1,080。阈值交给规则复核，讨论可以集中在固定服务点和流动教学的取舍。语言服务题全面复投在三次票齐时均改善，另一次缺票，未达四次票齐的验证条件。

主实验共 312 次推理，310 张有效票。两次 DeepSeek 全面复投出现传输错误，保留缺票，无用量与最终费用记录。已知 219,265 tokens，模型扣记 310 credits，专家另记 3 credits。三份核算被引用 52 次。九份 Gemini 回执的输出超过请求的 512 tokens。累计请求耗时 1,597.375 秒，含中断的实验跨度 1,696.068 秒。仅 GPT 席位的 52 个窗口观察到钱包净减少 0.00525154 美元，50 次直连用量估算 0.02138396 元，无法据此确认全体最终扣费。另行登记的优先级补充检验要求主实验触发不足四组，本批正好四组，未调用。

原六席、每条路径每组上限 12 次模型调用和 12 个模型 credits。三个新议题各重复四次，每次分别测试首轮材料分散、首轮材料齐全。按需复投只看首轮有效票数和四票门槛。两张以上有效票且双方均未达到四票才复投。全面组只要求至少两张有效票。先记录决定，再向原席位分别发出请求，失败不补发。三份专家核算独立列账。

运行上面的中文报告命令后打开 `reports/revote-offline-zh/index.html`。页面可区分补材料、改错、误改、缺票和主动回答未知。实际总量只计一次共用的首投。三条路径不能相加，内部 credits、中转钱包差额和直连估算分列。

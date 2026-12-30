# Phase 3 · Six models, three ways to vote

**Ask for missing evidence when it matters. Keep routine checks local.** Hearing peers yielded 12 more correct factual answers than a private revote on 216 comparable checks. Ten of those 12 came from the Gemini seat on the two issues with split surveys. Across the whole study, stopping and discussing both left six issues unresolved. No topic met the predeclared repeatability test.

[中文摘要](#中文摘要) · [Study design](../docs/CIVIC_PROTOCOL.md) · [Reproduce offline](#reproduction)

## Paired comparison

The public [protocol](../docs/CIVIC_PROTOCOL.md) fixes six members, three repeats of each of six issues, four votes to decide and a common ceiling of 12 calls and 12 credits per path. We chose the six seats that completed both ballots in the earlier bus pilot. There are no substitutions. The same independent first ballots feed both reviews. The private branch gets only the original material and its own vote. The peer branch also gets the anonymous first answers of the other voters.

Only 72 of 108 seat-trials had valid votes on all three paths. The fact and change columns below use these same members, with 216 graded checks per path. Pending counts use the full six-seat decision rule over all 18 panels, including failures.

| Path | Changed from first | Correct / wrong / unknown | Wrong → correct | Correct → wrong | Unknown → correct / wrong | Pending | Ties / incomplete |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stop at first | — | 149 / 17 / 50 | 0 | 0 | 0 / 0 | 6/18 (33.3%) | 3 / 3 |
| Private revote | 4/72 (5.6%) | 158 / 13 / 45 | 7 | 2 | 4 / 2 | 11/18 (61.1%) | 2 / 9 |
| Hear peers | 7/72 (9.7%) | 170 / 11 / 35 | 9 | 2 | 15 / 3 | 6/18 (33.3%) | 1 / 5 |

## By issue

Each row covers three repeats. Correct counts use the matched checks in the matched checks column. The three numbers in each comparison follow the order first, private, peers. Extra calls and tokens compare the peer path with stopping. Unknown token counts are omitted.

| Issue | Matched checks | Correct | Wrong | Pending | Extra calls | Extra known tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| bus | 39 | 34 / 35 / 36 | 2 / 4 / 2 | 2 / 2 / 1 | 16 | 23,323 |
| library | 42 | 39 / 39 / 40 | 3 / 2 / 1 | 0 / 0 / 0 | 17 | 23,678 |
| training | 27 | 25 / 27 / 26 | 2 / 0 / 1 | 0 / 1 / 1 | 18 | 27,793 |
| energy | 30 | 25 / 28 / 29 | 5 / 2 / 1 | 1 / 3 / 1 | 16 | 26,352 |
| shade | 45 | 16 / 17 / 23 | 4 / 5 / 5 | 1 / 2 / 1 | 18 | 24,066 |
| internet | 33 | 10 / 12 / 16 | 1 / 0 / 1 | 2 / 3 / 2 | 18 | 24,879 |

### When to spend another round

* **Direct facts.** On library access, the bookmobile won all nine votes across procedures and repeats. Seventeen more calls bought one additional correct check. On bus access, discussion resolved the first and third panels but lost the second majority. Check the figures first. A close first result does not guarantee a useful review.
* **Calculations.** The two review paths each got 55 of 57 checks right. Private review led by one on training, discussion by one on energy. A deterministic check of unique students, relative rates and net energy savings is available from the full brief. Use it before funding more arguments. This was a three-path trial, so we did not measure a fourth model-plus-checker strategy.
* **Distributed evidence.** Across 78 checks the three paths had 26, 29 and 39 correct responses. Peer review improved on the private review on five trials and tied on one. Both reviews corrected two false assertions and spoiled two correct ones. Peers moved 14 unknowns to correct and two to wrong, versus three and zero privately. On the subquestion needing the other survey alone, correct answers rose from two privately to nine after listening. On the comparison needing both surveys they rose from five to nine. For one's own survey they fell from 22 to 21.
* **Concentration.** The Gemini seat produced 6, 6 and 16 correct responses on the distributed issues. Excluding it from the individual counts leaves 23 correct responses under each review there. This arithmetic check keeps the original exposure to Gemini's opinions. It cannot predict the result of removing a voter. Prioritize exchanging source figures and checking them before asking for a final choice.

### How much depends on missing ballots?

Only one of 18 panels returned all 18 valid ballots. No issue had three complete repeats. A stable improvement remains unestablished even where directional results look promising. The complete panel was the second shade trial. It favored street trees both initially and after discussion. Private reconsideration led to a tie.

The peer branch resolved four initially pending trials and left four initially decided trials pending. Neither branch reversed a majority directly into its opposite. Under a secondary tally restricted to the same valid voters on all three paths with the threshold still at four, pending counts were 13, 12 and 9. This restriction can by itself rule out a majority where fewer than four complete voters remain. Keeping only the 63 matched seat-trials with three known outputs within 512 tokens gave 130, 136 and 148 correct responses out of 189 checks.

The two branches are parallel. Directly comparing their 72 matched ballots, five choices differed. Of the 216 checks, eight answers wrong privately were correct with peers, seven correct privately were wrong with peers, 14 unknown privately were correct with peers and three correct privately became unknown with peers. These differences cannot be read as a sequence of mind changes.

### Paying only on a trigger

These exploratory replays reuse outcomes already recorded. They do not change any member's rights. Reviewing only the six split-survey trials would use 144 calls and 142 credits, saving 67 calls versus always reviewing. It would give 162 correct checks, 18 wrong and six unresolved. Reviewing only the three initial 3–3 ties would spend 126 calls for 155 correct checks, 18 wrong and five unresolved. A conflict between T and F triggered 17 times, saving only five calls. A trigger should be tested prospectively on different issues before use.

## What the calls cost

| Path | Calls | Credits | Input | Output | Known tokens | Summed seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Stop at first | 108 | 108 | 95,073 | 14,124 | 109,197 | 621.123 |
| Private revote | 209 | 209 | 196,945 | 34,843 | 231,788 | 1351.354 |
| Hear peers | 211 | 209 | 226,041 | 33,247 | 259,288 | 1439.035 |
| Physical experiment | 312 | 310 | 327,913 | 53,966 | 381,879 | 2169.266 |

The physical experiment counted the first poll once. Both two-round paths include it. Of 312 attempts, 266 used remote services and 46 ran locally. Two inference attempts lack usage. For 27 receipts the provider reported more than the requested 512 output tokens. Credits count returned work, including invalid answers. Seconds include per-turn checks and exclude gaps while the batch was stopped.

Observed relay wallet decreases total USD 0.00553728 over 54 readable windows. 52 direct DeepSeek receipts imply about CNY 0.0298088 at [published off-peak rates](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/). Other wallet changes are unavailable. Wallet movement can reflect delayed settlement or unrelated activity. There is no verified all-provider price.

Out of 324 slots, five invalid initial ballots led to ten skipped reviews. Two direct price lookups failed before inference. Two GLM peer calls timed out after dispatch. Neither was resent. Of the 310 metered returns, 270 were valid and 40 were rejected by the ballot parser. The relay reported 20 above-limit outputs for Claude and seven for GLM. Claude accounted for 250,276 known tokens. The reported output may include work outside the short public answer.

### Separate format diagnostic

After the run, 46 actual local prompts were replayed on Qwen with paired seeds. Plain JSON produced 26 valid ballots (16 content failures and four unexpected field sets). A three-field schema produced 46. The two variants used 21,337 and 20,738 tokens, respectively, across 92 local calls in total. Four earlier local shape probes used 1,247 tokens. All diagnostics are outside the reported paths, consumed no panel credits and sent no new cloud requests. They show a way to improve acceptance on this local model. They cannot establish better judgment or repair missing ballots retroactively.

## How to read an individual switch

The following illustrations come from the accepted public reasons in the local journal. The CSV verifies the structured votes and claim codes. It omits the sentences. These examples were selected after inspection and carry no weight in the quantitative score.

* **Shade, repeat 1.** Gemini initially knew that the streets would reach 1,200 children. Its first and private ballots both marked the two checks needing school figures as unknown. After hearing the other members it used the reported 1,440 children at school, answered both correctly and still favored street trees. New information did not require a preference change.
* **Shade, repeat 2.** DeepSeek received the missing figure. Its peer answer treated 1,200 as greater than 1,440. The private answer had marked that comparison false. A numeric comparison would have caught the error. Neither vote changed.
* **Energy, repeat 1.** DeepSeek's formal answers improved from FTT to TFF under **both** reviews. Its private explanation still assigned 734,160 kWh to the targeted option. The peer explanation used the correct 685,440. A three-item score misses this distinction in the prose.

All three comparisons are conditional on the same original ballot. A peer effect here combines more input, different content and a chance to reconsider a specific objection. The design controls for a second call with one's own ballot. It cannot isolate the effect of additional text length or separate learning a number from accepting another speaker's conclusion.

## Reproduction

From a source checkout, use Python 3.11 or later. No credentials or inference are needed for these commands.

```sh
python -m examples.civic_report --out reports/civic-review
python -m unittest discover -s tests -p "test_civic*.py"
```

Open `reports/civic-review/index.html` for an offline English/Chinese viewer. The same directory contains per-trial measurements, transition tables, coverage, selective review estimates and a JSON summary. The [protocol](../docs/CIVIC_PROTOCOL.md) documents the paid run and original SQLite verification. List prices and model IDs cannot authenticate upstream model identity. Sampling, caching, timing, output validity and account responses can vary across runs.

* [Scheduled turns](civic_turns.csv) include missing receipts and reviews skipped for invalid first ballots.
* [Decision paths](civic_metrics.csv) charge the first poll on each path. Add only the physical phases to count total actual work.
* [Usage and fingerprints](civic_usage.json) separate partial relay balance changes from direct price estimates.
* [Local format checks](civic_format.csv) measure the same frozen prompts with two output controls. Their results are excluded from the experiment.

## 中文摘要

六席固定，六题各三次。每条路径上限为 12 次调用、12 credits，首投结果只实际获取一次。108 条成员记录里有 72 条三票齐全，共 216 项可配对的事实判断。政策偏好本身没有标准答案。

| 路径 | 答对 / 答错 / 未知 | 改票 | 错转对 / 对转错 | 未决 | 调用 / credits | 已知 tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 首投即停 | 149 / 17 / 50 | — | — | 6/18 | 108 / 108 | 109,197 |
| 独立复投 | 158 / 13 / 45 | 4/72 | 7 / 2 | 11/18 | 209 / 209 | 231,788 |
| 听取同伴后复投 | 170 / 11 / 35 | 7/72 | 9 / 2 | 6/18 | 211 / 209 | 259,288 |

**先交流缺失信息，再核对数字。** 遮阴和上网补贴题里，同伴复投比独立复投多答对 10 项，净增全部来自 Gemini 这一席。两种复投各纠错两项，也各把两项正确答案改错。收益主要是把原来的未知补成正确答案。培训和节能题的两种复投都答对 55/57 项，宜优先用规则复核。图书馆题九次表决结果相同，没必要为形成多数再讨论。

讨论让四组从未决变成有决议，也让四组反向变化。只有一组收齐全部选票，不能认定存在可稳定复现的优势。固定四票门槛、只用三票齐全的成员复算时，三条路径分别未决 13、12 和 9 组。两笔中转请求超时，三条中转无法读取钱包，因此总费用未知。正式实验实际调用 312 次、记账 310 credits，已知 381,879 tokens。额外本机格式诊断单列，不补票。

# Phase 3 · What changes a vote when reports are incomplete?

**When sharing is permitted and the two reports are ready, give voters both before the first vote.** In 12 trials this took 72 calls, settled all 12 choices and returned 149 correct answers on 180 matched checks. Spending 142 calls on a first poll and a second vote with both reports and peer priorities saved one factual error, left three more checks unknown and two decisions pending. The shade case is worth a fresh test of peer input. None of the three cases met the predeclared standard for a repeatable gain.

[中文摘要](#中文摘要) · [Fixed protocol](../docs/EVIDENCE_PROTOCOL.md) · [How the comparisons work](../docs/CONSULTATION_THEORY.md#what-did-the-other-voters-add)

## Reading the six paths

The previous [mixed-model discussion](civic_results.md) suggested that voters sometimes learned missing facts from arguments. The new design separates a second look, a second report and other people's preferences. Three fictional choices cover street or school shade, vouchers or public Wi-Fi and breakfast or weekend meals. Each is repeated four times, with three voters on each side of the evidence split. Each member gets each side twice.

* **First** records six initial votes with one source each. **Private** lets voters review that same material.
* **Facts** adds the other original report. **Views** adds the other valid first choices and a priority such as reach or fairness. **Both** adds these two inputs together. All four reviews start from the same first ballots. No peer receives another person's answers to the three factual questions.
* **Pooled** is an independent, one-round poll with both records available before voting. Its differences from first are differences between two samples. Only the four reviews are actual revotes.

Each decision path can use up to 12 calls and 12 credits. The threshold remains four of six. A 3–3 split and failure to reach four because of missing votes both count as pending. The first and pooled paths use at most six calls each. The reports are fictional and free to share by construction. Acquiring and authorizing them in a real service could add time or cost.

The six seats were GPT-6.2 Sol, Claude Sonnet 4.6, Gemini 4 Neon and GLM-5.3 Flash on fixed relay routes, direct DeepSeek Flash during the off-peak period, and local Qwen3.5 4B. The labels identify the requested services. We cannot independently confirm upstream identity or ownership. The peer exchange was limited to one option and one priority per valid peer. These results say little about novel arguments in an open debate.

## Twelve measured trials

Of 72 member-trials, 60 supplied a valid ballot on all six paths. Each contributes three factual checks. Correct, wrong and unknown (U) use the full records as the answer key. U can be appropriate on a partial brief. Every decision uses the valid ballots on that path, including votes outside the matched sample. A and B are value choices with no answer key.

| Path | Correct / wrong / U | Different vote / priority | Pending | Calls | Credits | Known tokens | Seconds |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| First | 66 / 12 / 102 | — | 6/12 | 72 | 70 | 87,940 | 514.667 |
| Private | 63 / 14 / 103 | 16 / 17 | 7/12 | 142 | 140 | 196,667 | 1,257.609 |
| Facts | 146 / 20 / 14 | 28 / 29 | 2/12 | 142 | 138 | 191,900 | 1,234.273 |
| Views | 58 / 18 / 104 | 17 / 17 | 4/12 | 142 | 138 | 191,358 | 1,327.594 |
| Both | 147 / 17 / 16 | 31 / 31 | 2/12 | 142 | 139 | 193,459 | 1,250.628 |
| Pooled | 149 / 18 / 13 | 25 / 23 | 0/12 | 72 | 72 | 85,341 | 448.330 |

Differences use first as the reference. Pooled is a separate sample, so its 25 differences cannot be interpreted as 25 changes of mind. Pooled selected street trees, public Wi-Fi and school breakfast on all four repeats of their respective questions. A stable majority does not establish a correct policy.

### Where did the extra correct answers come from?

| Revote compared with first | Wrong → correct | Correct → wrong | U → correct | U → wrong | Correct → U | Wrong → U |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Private | 3 | 3 | 5 | 3 | 8 | 1 |
| Facts | 5 | 4 | 89 | 10 | 10 | 1 |
| Views | 2 | 6 | 2 | 5 | 6 | 3 |
| Both | 5 | 6 | 90 | 7 | 8 | 3 |

* **A source filled gaps.** Against private review, facts gained 83 correct checks and added six errors. There were 86 comparisons with U in private and a correct answer in facts, three in the opposite direction, and five wrong-to-correct versus five correct-to-wrong differences. With peer priorities visible, adding the report gained 89 correct and removed one error. On first ballots, 100 of 102 U answers lacked at least one necessary record. Fourteen of 66 correct answers lacked one too.
* **Preferences affected decisions in the absence of a second source.** Views had three fewer pending decisions than private, five fewer correct answers and four more errors. Adding preferences when both sources were already available gave one more correct, three fewer errors and two more unknowns. Both and facts left two decisions pending each. They settled different meal trials and chose opposite policies on the third meal trial.
* **A second vote was expensive.** Pooled used 70 fewer calls and 106,559 fewer known tokens than facts, with three more correct answers and two fewer errors. Against both, pooled saved 70 calls and 108,118 known tokens but had one more error. These comparisons include different samples and prompt lengths.

Using the [loss calculation](../docs/CONSULTATION_THEORY.md#pricing-a-factual-error), price one unknown as one unit. For both to beat pooled on the observed aggregate, the cost of one wrong answer must exceed **3 + 2p + 3m + 70k**. Here p prices a pending decision, m a missing final ballot and k a call. The two paths differ by three unknowns, two pending decisions, three missing ballots and 70 calls. This is an exploratory cost comparison. Provider bills, retrieval costs and the social value of choosing A or B are outside it.

### Which case merits a second look?

Each cell gives correct / wrong / U, followed by pending polls out of four. The three rows have 66, 57 and 57 matched checks respectively.

| Case | Reports upfront | Add report on review | Add report and priorities | Extra calls for review |
| --- | --- | --- | --- | ---: |
| Shade | 54 / 10 / 2 · 0 | 54 / 8 / 4 · 0 | 57 / 4 / 5 · 0 | 23 |
| Internet | 47 / 3 / 7 · 0 | 46 / 8 / 3 · 0 | 45 / 9 / 3 · 0 | 23 |
| Meals | 48 / 5 / 4 · 0 | 46 / 4 / 7 · 2 | 45 / 4 / 8 · 2 | 24 |

**Shade** is the strongest candidate for a follow-up. Adding peer priorities to the same two-report review reduced errors by four and improved both fully observed trials. The other two trials had missing ballots. **Internet** favored providing both reports immediately. The extra round yielded fewer unknowns but more mistakes and the same decisions. **Meals** contains an equality boundary. The two-round paths saved one error each at the expense of two pending polls. The strict comparison itself can be checked by a script.

### What survives missing replies?

Only three trials returned all 36 valid ballots. A repeatable gain requires four such trials for a case, improvement on at least three and no deterioration on the fourth. Each case had missing ballots. On the three complete trials, pooled and both each got 44 of 54 checks right. Both made seven errors against eight for pooled at twice the calls. No complete trial covered meals.

The source benefit in correct answers survived removing any one member from individual scoring. Facts gained 59 to 88 correct checks over private under those exclusions. The effect of preferences was more sensitive. Excluding Claude's six matched records left both and facts with 17 errors each. Without Qwen's 12 records the pooled lead of three correct answers over facts became a deficit of six. These exclusions preserve the original exposure and decisions.

Holding all submitted answers fixed, filling missing ballots in any way leaves facts ahead of private by 75 to 111 correct checks on the full panel. For both versus facts the range spans −12 to +18. These are separate arithmetic bounds. They cannot capture changes in later answers had an absent first voter participated. Among the 47 matched member-trials with all six reported outputs at or below 512 tokens, pooled had 114 / 14 / 13, facts 110 / 17 / 14 and both 109 / 17 / 15.

## Conditional reviews

After inspecting the checkpoint we added two exploratory rules to the [offline report](evidence_report.py). Review only if no option received four first votes, or only if a factual claim received both T and F. Both rules require at least two valid first ballots. Unknown answers alone never count as disagreement. For each rule the four competing review branches are replayed separately. If a review failed, the failure still counts. The pooled poll is available only before buying a first vote. See the [timing argument](../docs/CONSULTATION_THEORY.md#when-can-we-decide-to-review).

| Trigger | Review | Correct / wrong / U | Pending | Calls | Credits | Known tokens |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Unresolved first poll, 6 trials | Private | 66 / 13 / 101 | 5/12 | 106 | 104 | 144,529 |
| Unresolved first poll, 6 trials | Facts | 106 / 16 / 58 | 1/12 | 106 | 104 | 139,865 |
| Unresolved first poll, 6 trials | Views | 62 / 16 / 102 | 2/12 | 106 | 102 | 136,072 |
| Unresolved first poll, 6 trials | Both | 101 / 14 / 65 | 1/12 | 106 | 104 | 138,546 |
| T and F conflict, 7 trials | Facts | 117 / 15 / 48 | 5/12 | 114 | 111 | 150,158 |
| T and F conflict, 7 trials | Both | 117 / 13 / 50 | 5/12 | 114 | 111 | 150,390 |

If a first vote has already happened and the goal is to break deadlocks, the unresolved rule with the extra report is a candidate for prospective testing. It settled five of six unresolved decisions for 34 additional calls. Adding priorities also settled five, with two fewer errors and seven more unknowns. The unresolved rule cannot reopen a decision by construction. Compared with always choosing both, it saved 36 calls, missed four corrections and avoided four regressions. It also left 49 more unknowns. Use full evidence for fact review even when a majority has already formed. All eight replay rows and the selected trials are in the generated report.

## Arithmetic as a non-voting source

For a separate offline check, use the original pooled ballots and three pairs of public records. The [script](evidence_citations.py) accepts only the registered survey formats, parses their counts and percentages and evaluates the three operators for each issue. It verifies its results against the independent scoring key. The decision table cites the expert table's resolved proposal. Only the original six model seats can vote on policy. Different claims or records require a new registration.

| Case | Calculation needed for the comparison | Result of the strict claim |
| --- | --- | --- |
| Shade | 4,800 × 25% = 1,200 children on streets. 1,800 × 80% = 1,440 at school. | A > B is false |
| Internet | 6,500 × 40% = 2,600 newly connected by public Wi-Fi. 2,600 × 90% = 2,340 by voucher. | B > A is true |
| Meals | 3,600 × 45% = 1,620 priority children at school. 2,000 × 81% = 1,620 on the weekend. | A > B is false |

This is a reconstruction in a fresh ledger. The live voters never saw these citations. It can flag discrepancies without predicting how they would vote on reading a correction. Publishing the same calculation once per case uses three expert credits for twelve references. Posting once per poll would cost twelve expert credits under this local convention. Real savings depend on checking that the scope, versions, inputs and permission to reuse them still match.

Across **all 72 pooled ballots**, the checker found 181 correct, 21 wrong and 14 unknown answers. The 216 checks include 36 outside the paired population. A read-only audit reproduced all twelve decisions and 75 replay credits, of which 72 reconstruct existing work. No new model calls were made. The [local arithmetic study](arithmetic_results.md) separately tests when narrowing a question or running a calculation helps.

## Recorded work and recovery

The shared first polls count once in the physical total. The 432 positions have 410 valid ballots, seven invalid replies, seven transport errors and eight skipped reviews after two missing first votes. The 72 six-credit SQLite poll accounts posted **417 credits** and retained 15. The separate six-seat format exercise used six credits, 7,010 tokens and 44.267 request seconds.

| Requested service | Attempts | Credits | Known tokens | Missing usage | Over 512 output tokens | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.2 Sol | 72 | 72 | 31,239 | 0 | 0 | 303.436 |
| Claude Sonnet 4.6 | 72 | 72 | 318,439 | 0 | 19 | 314.894 |
| Gemini 4 Neon | 72 | 72 | 32,211 | 0 | 0 | 1,203.768 |
| GLM-5.3 Flash | 68 | 63 | 151,127 | 5 | 62 | 1,903.147 |
| DeepSeek Flash | 68 | 66 | 30,308 | 2 | 0 | 178.576 |
| Qwen3.5 4B | 72 | 72 | 31,581 | 0 | 0 | 70.612 |
| Physical total | 424 | 417 | 594,905 | 7 | 81 | 3,974.433 |

There were 352 external and 72 local attempts. Known input and output totalled 437,897 and 157,008 tokens respectively. Eighty-one provider counts exceeded the requested output limit. Actual token work varied considerably under identical call and credit ceilings. Summed request time includes route checks and excludes the long pause. All seven invalid replies were metered and cost one credit each. Missing usage can still correspond to a provider charge.

Seventy-two relay wallet windows showed a combined decrease of USD 0.00574938. These windows may include unrelated activity. The 66 direct receipts with cache readings yield an estimate of CNY 0.02762826 at the [DeepSeek off-peak rates](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/) used for the run. The other relay bills and failed-request costs remain unknown. There is no verified all-provider total.

The offline [turns](evidence_turns.csv), [trial scores](evidence_metrics.csv), [contrasts](evidence_comparisons.csv), [format exercise](evidence_probe.csv) and [usage manifest](evidence_usage.json) reproduce the paired report. The private receipt journals and SQLite ledgers were reconciled separately. A second read checked each position and posting against the public rows, with no duplicate positions or debits. The four CSV files retain the original checkpoint data as byte-for-byte prefixes.

### Frozen checkpoint

The first five finished trials have 30 pooled votes. The arithmetic script found 74 correct, ten wrong and six unknown claims among all 90 recorded answers. The smaller paired comparison retains only the 23 voters with ballots on all six paths in their trial. Five citations used three expert credits plus 30 reconstructed model credits. These are replay entries. No voter was called again.

The next scheduled GLM first vote failed after dispatch. Its usage is unknown. We preserved that receipt and the five finished trials when two original relay directories returned empty listings. No seat or key was replaced. The listings returned during a direct-provider peak window. We resumed at position 182 in the next permitted window. Further transport failures at positions 350 and 413 were retained, then collection continued from the following position in each case. No recorded request was retried. The runner now pauses before reserving a Flash slot when the two price checks and inference timeout could cross the configured peak boundary. This safeguard cannot guarantee the provider's billing time.

## Reproduction

From a checkout, use Python 3.11 or newer. The following commands are offline. Select fresh output paths. Add `--language zh` to the first command for the Chinese interface.

```sh
python -m examples.evidence_report --out reports/evidence-review
python -m examples.evidence_report --bundle reports/phase3-evidence.zip
python -m examples.evidence_report --prompt shade 1 both qwen3.5:4b
python -m examples.evidence_citations --save reports/evidence-review/citations.sqlite3
python -m examples.evidence_citations --verify reports/evidence-review/citations.sqlite3
python -m unittest discover -s tests -p "test_evidence*.py"
python -m unittest discover -s tests -p "test_arithmetic*.py"
```

To inspect the frozen checkpoint independently of any subsequent progress, use the following commands. The verifier needs only the standard library and the five exported files in its directory.

```sh
python -I -B examples/evidence_checkpoint/verify.py
python -m examples.evidence_report --checkpoint --out reports/checkpoint-review
python -m examples.evidence_citations --checkpoint --save reports/checkpoint-review/replay.sqlite3
python -m examples.evidence_citations --checkpoint --verify reports/checkpoint-review/replay.sqlite3
```

The viewer in `reports/evidence-review/index.html` works without a server. Use its cost controls to compare assumptions about the cost of a wrong answer, a missing vote, an unresolved decision and an extra call. A correct answer to a claim can still be an unsupported guess. The Markdown and JSON summaries include the matched population, the complete-trial check, source groups, decisions, member exclusions and physical work by seat. To verify the portable archive without this repository, extract the ZIP and run `python -I -B verify.py` in the extracted directory. The verifier recomputes the scheduled positions, paired totals, decisions, trial signals and costs from public tables. It cannot verify the upstream provider or authenticate a dispatch.

The [live commands](../docs/EVIDENCE_PROTOCOL.md#reproduce) require explicit paid authorization. To inspect a live journal safely, run `python -m examples.evidence_report --progress reports/evidence-new`. The command checks the recorded prompt sequence against the plan and returns counts and usage without answers. An open reservation may still be executing. A reservation with no receipt after a crash blocks automatic replay. A saved error is not retried. Keep journals private.

### Verification on 2026-12-30

All 405 repository tests passed on Windows with OpenSSL enabled for loopback TLS. The [export tests](../tests/test_evidence_exports.py) independently count the initial votes, missing rows, factual judgments and recorded work. The [archive tests](../tests/test_evidence_report.py) also change a trial label and recompute the CSV hash. The standalone verifier still rejects that inconsistent result.

The bilingual viewer passed 2,016 combinations of language, scope, comparison, trial and member. A separate run with only public files, socket access disabled and credential files blocked reproduced the same report, the citation audit and all three local arithmetic summaries. On the same Python runtime, the Chinese-default ZIP reproduced byte for byte. Its SHA-256 was `165f4873bf037ff3c3debb3f16733b7a0672ee421c487eb263f8ac8113c3de6d`. Compression versions can change the archive bytes. Compare the normalized CSV fingerprints in the [manifest](evidence_usage.json) when checking other environments.

## 中文摘要

**两份资料已齐且允许共享时，优先在投票前给齐。** 原六席跑完三道虚构议题，每题四次。每种路径每组最多 12 次调用、12 credits。每组仍需原六席中的四票通过，缺席不降低门槛。72 个“成员 × 轮次”里，60 个在六条路径上都有有效票，构成 180 项配对判断。政策选项没有标准答案。

| 路径 | 对 / 错 / 未知 | 未决 | 调用 / credits | 已知 tokens |
| --- | --- | ---: | ---: | ---: |
| 单份资料首投 | 66 / 12 / 102 | 6/12 | 72 / 70 | 87,940 |
| 独立复投 | 63 / 14 / 103 | 7/12 | 142 / 140 | 196,667 |
| 只补原始资料 | 146 / 20 / 14 | 2/12 | 142 / 138 | 191,900 |
| 只看同伴选项和优先事项 | 58 / 18 / 104 | 4/12 | 142 / 138 | 191,358 |
| 补资料并听取偏好 | 147 / 17 / 16 | 2/12 | 142 / 139 | 193,459 |
| 一次给齐资料 | 149 / 18 / 13 | 0/12 | 72 / 72 | 85,341 |

四条复投分支沿用同一份首投，分别有 16、28、17、31 次改票。只补资料相对首投把 89 项未知变成正确，纠正了 5 项错误，也把 4 项正确答案改错。一次给齐资料是另一次独立采样，与首投不同的 25 票不能视作改票。

* **树荫议题值得再测。** 补资料并听取偏好比一次给齐资料多用 23 次调用，多答对 3 项、少错 6 项、增加 3 项未知。与同样补资料的复投相比，加入偏好后少错 4 项。只有两轮收齐全部票。
* **上网服务优先一次给齐。** 相比补资料并听取偏好，少用 23 次调用，多答对 2 项、少错 6 项。四轮均选公共 Wi-Fi。
* **餐食议题先按规则验算。** 两边都是 1,620 人，“严格多于”不成立。相比一次给齐，两种补资料复投均少错 1 项，多花 24 次调用，多留 2 组未决。

若首投已经发生，探索性回放显示，只给六组未决议题补资料复投，就能解决其中五组。总计 106 次调用，较每组都补资料省 36 次，但少答对 40 项。加入同伴偏好同样解决五组，错过四次纠错也避免四次把正确答案改错。回放规则是在看到检查点后加的，仍需新议题前瞻复验。仅三组收齐 36 张有效票，三道议题都没有达到预设的稳定优势标准。

正式实验共 424 次调用，含 352 次外部、72 次本机，扣 417 credits，已知 594,905 tokens，累计请求 3,974.433 秒。7 次传输错误缺用量回执，7 张无效票有计量，另 8 个复投位置因首投失败跳过。81 次报告输出超过请求的 512 tokens。部分中转余额变化与直连估价见[用量核对](#recorded-work-and-recovery)，无法核实全部实付。六次格式样题和[本机配对复验](arithmetic_results.md#中文摘要)单列。

中转恢复后从第 182 个位置继续，全程保留原席位，无换钥或重发。[五组检查点](evidence_checkpoint/README.md#中文摘要)的 181 条原始记录与最终文件开头逐字相同。运行 `python -I -B examples/evidence_checkpoint/verify.py` 可单独核对旧检查点。运行 `python -m examples.evidence_report --out reports/evidence-zh --language zh --bundle reports/evidence-zh.zip` 可生成完整中文报告和独立复算包。解压后在包内运行 `python -I -B verify.py`。

另在新 SQLite 账本中引用三份专家核算结果，共引用 12 次、扣 3 个专家 credits。专家不参与政策表决，原票和决议保持不变。模型投票时没有看到这些核算结果，无法据此推断收到纠错后会如何改票。

本次工作区全量 405 项测试通过。只取公开文件，禁用网络和凭据读取，在同一运行环境中重建的中文默认 ZIP 与交付包逐字节一致。此处记录的是本地研究验收，不涉及发布新版本。

# Open Roundtable · Phase 3 checkpoint 181

**Five of twelve scheduled trials are finished.** This frozen snapshot includes all six original seats. One of the five trials returned all 36 ballots. The other four include missing or rejected replies. One additional attempt at the start of trial six failed without a usage receipt. Its call is included in work and excluded from paired outcomes.

[中文摘要](#中文摘要)

## Verify the snapshot offline

Extract the ZIP first. Inside the checkpoint directory, use Python 3.11 or later. No package installation, account, network access or model is required.

```sh
python -I -B verify.py
```

The script checks four CSV fingerprints, recomputes the three factual answers per case, matches members across all six paths, checks trial totals and path differences, and counts calls, credits, tokens, time and known financial readings. The hash manifest verifies consistency. It cannot authenticate provider identities, original dispatches or the full cost. Only the private journal can verify the original sequence. This checkpoint precedes final ledger reconciliation.

In the standalone bundle, open `index.html` and choose English or 中文. Select an issue, trial and voter to inspect their sources, ballots and the cost of each choice. The tables in `summary.md` cover the five finished trials. The JSON field `checkpoint.total_recorded_work` includes the extra attempt. In a source checkout, regenerate the same viewer with `python -m examples.evidence_report --checkpoint --out reports/checkpoint-view`.

## What the five trials show

Each of the 23 matched member-trials supplied three factual judgments. Every policy decision requires four votes from the original six seats. A missing answer can affect the decision. Policy preferences have no answer key. U means insufficient evidence, which can be appropriate when a report is missing.

| Path | Correct / wrong / U | Pending | Calls | Credits | Known tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| First vote with one report | 22 / 5 / 42 | 3/5 | 30 | 29 | 38,428 |
| Private review | 26 / 6 / 37 | 2/5 | 59 | 58 | 92,153 |
| Add the other report | 59 / 10 / 0 | 2/5 | 59 | 57 | 83,586 |
| Share votes and priorities | 20 / 8 / 41 | 2/5 | 59 | 57 | 86,798 |
| Add report and priorities | 56 / 9 / 4 | 1/5 | 59 | 57 | 85,103 |
| Both reports before voting | 55 / 9 / 5 | 0/5 | 30 | 30 | 36,472 |

The four review branches reuse the same first vote. Each path includes its initial poll. The last path is a separate sample with no prior vote. Receiving both reports up front is a promising lower-cost option. Delaying the second report until review gained four correct answers, added one error and left two more cases pending at a cost of 29 more calls. The sample cannot establish repeatable gains.

Across all 181 recorded slots there were 177 inference attempts, 172 credits and 268,828 known tokens. Four slots were skipped. Five attempts lacked usage. Reported output exceeded 512 tokens on 37 calls. The six independent format probes used 7,010 tokens and six credits separately. Thirty relay windows showed a combined USD 0.00241052 decrease. Twenty-five direct price estimates total CNY 0.0114154 at [off-peak rates](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/). The all-provider charge is unknown.

## 中文摘要

仅统计前五组跑完的对照，另保留第六组首笔失败请求。30 组成员记录中 23 组六票齐全，共 69 项配对判断。首投后再补资料答对 59 项、答错 10 项、未决两组。资料给齐后只投一次答对 55 项、答错 9 项、没有未决，少用 29 次调用。只有一组收齐了全部 36 张票，不能据此判断稳定优势。

解压后打开 `index.html`，点击右上角的“中文”。在同一目录中运行 `python -I -B verify.py` 即可离线复算。181 条记录里含 177 次调用、172 credits 和 268,828 个已知 tokens。5 笔请求缺用量，实际总费用未知。样题、额外本机诊断和未执行的后续请求均不进入这五组对比。

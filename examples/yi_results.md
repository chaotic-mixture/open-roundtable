# Should a member send more evidence or ask for another vote?

Phase 3 research checkpoint · 2027-01-01 · [中文摘要](#中文摘要)

**Supply the available reports first. Check arithmetic with a script. Ask again when the remaining question is a choice.** In the six-seat replay, all 11 factual errors with both reports present were in polls that already had a majority. The three tied polls had no such errors.

**For these timing records, keep the ordinary event table.** Adding a correction helped under one framing convention. Packing the same table more tightly let it recover every answerable check at both budgets where the conditional approach helped. The two local models often asserted answers from missing data. Giving each answer a name helped substantially.

## Reproduce offline

Use Python 3.11 from the checkout root. Run `python -m examples.yi_report` as often as needed for verification alone. To write the viewers and the ledger, choose a fresh destination. No model, service or key is needed.

```sh
python -m examples.yi_report --out reports/phase3-yi
```

Open `index.html` or `index.zh.html` in that directory. Compare the same traces across byte budgets, change the estimator or receiver, inspect all 12 questions of a local trial and review the 24 first polls. The directory also contains `summary.json`, `advice.json` and an independent `replay.sqlite3`.

The command verifies the recorded [file checksums](yi_data/receipt.json), both local design records and the public voting export. It regenerates synthetic observations, transmissions, decisions and prompt identities and rescores the archived answers. The checksums detect drift relative to the recorded copy. They provide no independent timestamp or proof of a physical run. Offline code cannot reconstruct inference latency, token counts or a provider invoice. Separate local replication instructions are in [YI-002](../docs/YI-002-2027-01-01.md#reproduction) and [YI-003](../docs/YI-003-2027-01-01.md#reproduce).

## First votes and evidence

The [advisory function](../open_roundtable/evidence.py) receives a fixed roster, typed comparisons, verified counts, the fields visible to each voter, valid first ballots and the remaining call and credit limits. It independently evaluates comparisons, reports missing fields and checks the preference threshold. The [SQLite replay](evidence_route.py) uses only the first poll of each [earlier six-seat trial](revote_results.md). Later ballots contribute nothing to its advice.

| First material | Majority | With evidence, correct / wrong / U | Without evidence, definite / U | Advice |
| --- | ---: | ---: | ---: | --- |
| Both reports | 9/12 | 189 / 11 / 16 | 0 / 0 | Consider review in 3 ties |
| One report per voter | 11/12 | 55 / 9 / 8 | 13 / 131 | Supply missing evidence in all 12. Hold the tie. |

Each row covers 72 ballots and 216 factual questions. In the split group a voter could check just one of three claims. Of the 13 definite answers lacking evidence, three happened to be correct. The two original reports taken together allow the organizer to check all three claims. A voter should never be credited with seeing a report that another member held.

Among informed first polls, the language-service questions account for eight numerical errors and swimming for three. Every informed repair poll had zero wrong comparisons. This is where all three preference ties occurred. The advice proposes a review by six eligible voters per tie, 18 calls in all. **No new vote was sent.** A recommendation to share a field grants no permission to send it.

The isolated database accounts for 144 recorded first responses and three calculation posts, giving 147 replay credits and 24 citations. The historical votes, accounts and expert source identities are preserved. There is no new external charge.

## Pilot with a uniform header

[YI-002](../docs/YI-002-2027-01-01.md) · [Registration](yi_registration.json) · [1,024 cells](yi_data/scores.csv) · [Calibration](yi_data/calibration.json)

Four seeds, two patterns and 24 traces per seed and pattern gave 192 traces. Each sender saw pulses and each receiver saw marks. All compared inboxes closed before question selection. Each trace had nine answerable checks and three with missing evidence. The last relation compared signed lags across two windows. Calibration saw no marks, queries or labels. Neither the pulses nor the coefficients come from a model's hidden states.

The most favorable case for the correction was a regular pattern with a position estimator, four frames and 176 bytes per trace. Each row below uses the same 96 traces. All rule-based receivers also retained U for all 288 incomplete questions.

| Encoding | Correct / wrong / U out of 864 | Lag comparisons correct / 288 | Sent / delivered B per trace |
| --- | ---: | ---: | ---: |
| No message | 0 / 0 / 864 | 0 | 0 / 0 |
| Concise text | 131 / 0 / 733 | 12 | 176 / 176 |
| Event table | 819 / 45 / 0 | 272 | 176 / 176 |
| Ordinary summary | 683 / 181 / 0 | 232 | 176 / 176 |
| Summary with correction | 864 / 0 / 0 | 288 | 176 / 176 |
| Valid frame with a different correction | 658 / 206 / 0 | 227 | 176 / 176 |
| Standalone numerical coefficients | 770 / 94 / 0 | 253 | 176 / 176 |
| Last half disconnected | 362 / 0 / 502 | 62 | 176 / 88 |

The correction fixed 181 summary errors. Swapping its contents while retaining the original base and a valid checksum cost 206 right answers. The gain over the table was 11, 11, 9 and 14 checks across the four seeds. These observations establish dependence on signal content in the numerical decoder.

The result was fragile. Reversing the pattern gave the correction **104** correct and 760 abstentions against 824 correct and 40 wrong for the table. Replacing the position estimator with a straight line on regular traces reduced the correction to **209** correct and 655 abstentions. At the same total 176 bytes in a single transfer, the table solved all 1,728 answerable checks. No budget and schedule pair met the prior adoption rule across both estimators and patterns.

The shared 64 reference blocks occupy 2,048 raw bytes. Another 32 validation blocks occupy 1,024. The two parameter cards occupy 167 and 143 bytes. The position estimator's mean absolute error was 1.73 ticks with a maximum of four. The line's was 10.97 with a maximum of 27. The fits took 1.40 and 1.52 ms. At 176 streaming bytes, the table spent 80 on headers, 88 on payload and eight on padding. The correction spent 80, 92 and four. The pilot took 4.29 seconds elapsed and 4.20 seconds of process time on one installation, excluding model calls.

## A stronger ordinary table

[YI-003](../docs/YI-003-2027-01-01.md) · [Registration](yi_followup_registration.json) · [1,152 cells](yi_data/frames.csv)

The follow-up used 288 new traces and added a mixed pattern. Removing an unused reference identifier and tag reduced the table header to 15 bytes. Inferring the fixed payload length reduced it to 13. At 176 bytes, both ordinary tables recovered all 2,592 answerable checks. The 13-byte version already achieved this at 156 bytes.

For narrower budgets, the sender tried the ordinary table first. It sent a correction only when the table would lose information and the correction reproduced the current block exactly. The receiver could withhold a judgment whenever compatible values implied opposite answers. At 148 and 152 bytes it obtained the following counts with the position estimator. They are identical at the two budgets because the extra byte per frame bought no additional bit plane.

| Pattern | Table with 13-byte header | Choose per block | Additional answers in the four seeds | Blocks using a correction / 384 |
| --- | ---: | ---: | --- | ---: |
| Regular | 758/864 | 798/864 | 13, 4, 8, 15 | 160 |
| Mixed | 771/864 | 803/864 | 6, 9, 6, 11 | 100 |
| Reversed | 772/864 | 772/864 | 0, 0, 0, 0 | 0 |

All conservative judgments in the follow-up were correct and all missing inputs stayed unknown. This guarantee depends on the stated uncertainty intervals, integer predicates and a conforming encoder. With a point estimate on regular traces at 148 bytes, switching methods fixed 15 wrong answers but introduced three errors. The conservative comparison avoided both false confidence and the cancellation of errors across two windows. Mean local encoding, decoding and conservative evaluation took about 207 µs per trace for the 13-byte table and 746 µs for conditional transmission in that cell.

**Post hoc packing check.** After seeing these cells, we tested a [simpler ordinary encoding](yi_packing.py) on the same follow-up traces. Versions and encoding types fit in two four-bit fields, as do the block number and block count. The revision, trace ID and checksum remain. With 11 header bytes and 26 bytes for a six-bit event table, four frames cost exactly 148 bytes. At 152 the extra four bytes are padding.

This ordinary encoding recovered **2,592/2,592** answers and **864/864** justified unknowns at each budget with no calibration. The generator's largest possible within-block spread is 56 ticks and the construction accepts up to 62. It refuses larger spreads. The packing check is a feasibility result on reused data, outside the registered arms. It removes the apparent need for a supplemental channel in this domain. More variable observations and stronger ordinary codecs are appropriate controls for a future test.

### One answer at the boundary

In regular trace `6029004`, question 10 asks whether a pulse and mark are at most two ticks apart. In window 58, counting from zero, the pulse was **95** and the mark was **97**. At 148 bytes the 13-byte table decoded the pulse as 94. Comparing 94 with 97 gave the wrong answer. The transmitted bin allowed either 94 or 95, so the conservative receiver correctly withheld judgment. The conditional correction recovered 95 and answered true. The 11-byte ordinary frame also recovered 95 and answered true. These three decisions use the same question and the same total wire budget.

## Replacing the local receiver

Both model stages used owner-operated Qwen3.5 4B and 9B, thinking off, temperature zero, seed 1307 and a 4,096-token context. Local model metadata matched across the two SQLite journals. The models received plain decoded pairs. The sender, decoder and scoring remained scripted. No model-to-model hidden-state transport, private records, cloud inference or paid provider calls were involved.

In the [224-request pilot](yi_data/local.csv), a single constrained string carried twelve answers. With all pulses absent, 4B asserted a definite answer on 175 of 192 checks and 9B on 192. With the correction, 4B got 60 of 144 originally answerable questions right, only 36 with complete decoded inputs. The corresponding 9B values were 79 and 44. Counting lucky guesses can overstate what was transmitted.

The [448-request follow-up](yi_data/questions.csv) separated a perfect event record from a completely missing pulse record on eight new traces per model. Each table trial contains nine answerable checks and three gaps. With no pulses, all twelve checks require U. Calls, tokens and seconds in this table cover **only the exact-table condition**.

| Receiver | Response format | Correct / wrong / U out of 72 | Correct U on table gaps / 24 | Correct U with no pulses / 96 | Table calls | Table tokens | Table seconds |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4B | Letter string | 33 / 34 / 5 | 5 | 7 | 8 | 2,548 | 1.90 |
| 4B | Named fields | 37 / 30 / 5 | 24 | 91 | 8 | 3,723 | 5.62 |
| 4B | Single question | 36 / 29 / 7 | 24 | 96 | 96 | 15,323 | 13.57 |
| 9B | Letter string | 34 / 38 / 0 | 0 | 0 | 8 | 2,551 | 2.48 |
| 9B | Named fields | 43 / 27 / 2 | 24 | 96 | 8 | 3,819 | 8.58 |
| 9B | Single question | 51 / 21 / 0 | 24 | 96 | 96 | 15,293 | 17.97 |

Named fields improved handling of missing evidence at unchanged call counts, with more generated tokens. Splitting an exact-table request into twelve bought eight more correct judgments for 9B and one fewer for 4B than named fields. The deterministic comparison solved all 72. Prefer direct verification wherever the predicate is known. For model-only interpretations, keep named fields and explicitly validate missing inputs before accepting a definite answer. The format interventions changed instructions and output structure together. These two related model sizes and eight traces do not establish effects for other models or natural-language tasks.

## Local consumption

The v0.0.10 public export rounds the local `started_utc` field down to the UTC minute. Each row still falls after the corresponding registration. The [projection](yi_report.py) leaves request identities, coded answers, elapsed durations and token counters intact. The [receipt](yi_data/receipt.json) fingerprints the projected files. The publication check compared them with the original SQLite journals locally. Minute-level fields do not establish the order of requests in the same minute.

| Stage | Requests | Input tokens | Output tokens | Sum of request seconds |
| --- | ---: | ---: | ---: | ---: |
| Pilot | 224 | 63,050 | 3,823 | 70.548 |
| Response controls | 448 | 74,384 | 9,660 | 109.765 |
| Total | 672 | 137,434 | 13,483 | 180.313 |

All 672 responses were valid in shape, with all usage fields present. The local service reported 150,917 tokens and 177.005 seconds of service time. Client request time includes transport and parsing. The sums exclude unrelated setup and ledger work. No new kernel inference credits or provider fees were incurred. Electricity, hardware and operating costs were unmeasured.

## 中文摘要

**先补材料、用脚本核算，再判断是否需要复投。** 六席历史首投回放中，材料齐全时的 11 项算错全部发生在已有多数的议题。需要考虑复投的 3 组都是维修服务平票。材料分散时有 11 组过半，仍有 13 项缺少依据的确定回答。独立 SQLite 账本记录 144 份首投和 3 次专家核算，24 次引用。未改动原始投票，也未发送新选票。

**在本次合成时序任务上继续使用普通事件表。** 先导实验用 192 条记录，复验另用 288 条。对比采用 13 字节报头的表，按需附加残差在 148 和 152 字节两档下，对规律和混合数据各多确定 40 和 32 题。事后保留相同字段并压缩报头到 11 字节后，普通表在两档都正确还原全部 2,592 道可答题，另有 864 道缺证题正确保留未知。该构造依赖每段时刻跨度不超过 62 个刻度。

例如记录 `6029004` 的第 10 题问两个时刻是否相差至多 2。原值是 95 和 97。压缩后第一个值被读成 94，直接相减就会误判。保守判断发现它可能为 94 或 95，先保留未知。附加残差和精简报头都能在同样的预算下还原 95。

**逐项标号有助于识别缺证，精确判断仍交给规则。** 完全缺少脉冲时，4B 的正确弃答从 7/96 增至 91/96，9B 从 0/96 增至 96/96。精确表的 72 道可答题中，逐项标号时分别答对 37 和 43 道，逐题请求分别答对 36 和 51 道，规则全部答对。两批本机测试共 672 次调用、150,917 tokens，累计请求约 180.3 秒。只传递合成数字，未接入云端，未交换隐藏状态。本轮仍在 Phase 3，正式协议保持原样。

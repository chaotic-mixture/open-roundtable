# Phase 3 · When a calculator should finish the comparison

**Have the script compare the numbers when the operator and inputs are known. Leave policy choices to the voters.** Giving Qwen3.5 4B and 9B the two computed counts did little to help them use a strict inequality on a five-field ballot. On the same data, a direct question with just two integers produced 17 and 18 correct pairs out of 18. The difference is large enough to change how we design the interface. It does not identify a single cause.

[中文摘要](#中文摘要) · [Initial design](../docs/ARITHMETIC_ADVICE_PROTOCOL.md) · [Seed check](../docs/ARITHMETIC_SENSITIVITY.md) · [Question scope](../docs/ARITHMETIC_FOCUS.md)

## Why pairs matter

A shade proposal reaches 4,200 people, with 31% children. Its alternative reaches 1,800 people, with 70% children. The counts are 1,302 and 1,260. Change just 31% to 30% and the counts tie. The statement that the first proposal reaches **more** children changes from true to false. A voter that always says false gets half the questions right while missing every change.

We used three fictional issues and six such pairs per issue. Nine pairs include equality. The others switch from a strict lead to a strict deficit. Each pair counts as a success only if both answers to the comparison are correct. Policy preferences have no answer key. These figures are separate from the [six-member source study](evidence_results.md).

## Initial study on 4B

In the original local study, the raw ballot gave both reports up front. Extract repeated the same totals and percentages in a table. Counts added the two computed target counts. All three asked for a choice, priority and three factual checks. An expert supplied each table from a separate one-credit account. Only the model could vote on policy.

| Path | Both comparisons right | Third check correct / wrong / unknown | All checks correct / wrong / unknown | Calls | Model + expert credits | Tokens | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw | 0/18 | 12 / 11 / 13 | 42 / 43 / 23 | 36 | 36 + 0 | 14,422 | 17.486 |
| Extract | 0/18 | 14 / 17 / 5 | 53 / 44 / 11 | 36 | 36 + 36 | 15,916 | 12.546 |
| Counts | 0/18 | 11 / 14 / 11 | 52 / 41 / 15 | 36 | 36 + 36 | 16,484 | 12.351 |

Extract and counts produced different policy choices from raw on eight and nine of 36 cases. These are separate samples. None of the three paths passed the paired discrimination test. Script preparation and SQLite writes are outside the request timer. Time differences include model loading and do not measure sustained throughput.

## Was this just the common seed?

We reused the same prompts and varied seeds and model size in a separate diagnostic. Each model saw each pair twice. All 432 ballots across the four batches were valid. Each model used the same installed artifact for both series. We also recombined the answers across the two seeds without any new calls. Each row below has 36 comparisons of pairs under each assignment.

| Model | Format | Both right / both reversed with matched seeds | Both right / both reversed with crossed seeds | Identical answers with matched seeds |
| --- | --- | ---: | ---: | ---: |
| 4B | Raw | 0 / 0 | 2 / 2 | 34 |
| 4B | Extract | 0 / 1 | 1 / 2 | 33 |
| 4B | Counts | 0 / 1 | 1 / 2 | 33 |
| 9B | Raw | 0 / 0 | 0 / 0 | 34 |
| 9B | Extract | 0 / 0 | 0 / 0 | 36 |
| 9B | Counts | 0 / 1 | 1 / 0 | 26 |

The crossed assignment manufactured five apparent successes and six fully reversed pairs using the very same single answers. A seed pairing can change the pair metric while preserving every marginal score. This is a sensitivity check on dependent observations. The planned gain criterion was not met. Directly applying the strict operator to computed counts gave 36/36 correct items, or 18/18 pairs. This checks a known formula with typed inputs. No policy choice is inferred.

## What happens when we narrow the task?

The original instruction named only the reports and brief as sources. A voter might disregard a separate calculation. We first explicitly authorized the calculation, then requested one judgment with the same user material, then asked the numerical question alone. These probes reuse the first seed series. The first row for each model reuses the measured counts ballot. The other rows are new diagnostic calls.

| Model | Question | Both right | Both reversed | Identical | Correct / wrong / unknown | Tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 4B | Original counts ballot | 0/18 | 1 | 16 | 11 / 14 / 11 | 16,484 |
| 4B | Explicitly authorized table | 0/18 | 0 | 17 | 13 / 14 / 9 | 17,052 |
| 4B | One claim, full material | 3/18 | 0 | 9 | 15 / 11 / 10 | 12,344 |
| 4B | Two integers only | 17/18 | 0 | 1 | 35 / 1 / 0 | 2,991 |
| 9B | Original counts ballot | 0/18 | 0 | 14 | 8 / 8 / 20 | 16,490 |
| 9B | Explicitly authorized table | 2/18 | 1 | 10 | 12 / 9 / 15 | 17,258 |
| 9B | One claim, full material | 3/18 | 0 | 15 | 20 / 14 / 2 | 12,366 |
| 9B | Two integers only | 18/18 | 0 | 0 | 36 / 0 / 0 | 2,996 |

The 4B numeric error was a claim that 1,600 is strictly greater than 1,600. Equal counts must fail a strict comparison. The short question has already selected and ordered the right numbers for the voter. It removes policy context, record identification, unit selection and much of the text. Neither a general arithmetic limitation nor the isolated effect of any one of these changes follows from this test. Both models used thinking off, temperature 0.5 and a schema. Other settings may behave differently.

## Resource accounting

| Physical work | Calls | Input | Output | Total tokens | Local work credits | Request seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Four model and seed batches, including the first | 432 | 175,760 | 11,574 | 187,334 | 432 model + 288 expert | 184.544 |
| Question-scope probes | 216 | 61,896 | 3,111 | 65,007 | No ledger posts | 67.172 |
| All local checks | 648 | 237,656 | 14,685 | 252,341 | 720 | 251.716 |

There were no cloud calls in these checks. Electricity and hardware costs were not measured. The first attempt to start the 9B study checked the wrong local model tag and stopped before any inference. The guard was corrected to check the selected tag. A new journal was used for the full run. There was no duplicate call. The original 4B study and both seed diagnostics retain the original prompts.

## Reproduction

The commands below use normalized public rows without model access. The linked protocols document the live commands. Public exports check consistency and allow reconstruction of the prompts. They do not authenticate provider execution.

```sh
python -m examples.arithmetic_report
python -m examples.arithmetic_sensitivity
python -m examples.arithmetic_focus
python -m examples.evidence_citations --sources-only
python -m unittest discover -s tests -p "test_arithmetic*.py"
```

[Original pairs](arithmetic_pairs.csv) · [First study usage](arithmetic_usage.json) · [Four batches](arithmetic_sensitivity_pairs.csv) · [Sampling and usage](arithmetic_sensitivity.json) · [Scope probes](arithmetic_focus.csv)

## 中文摘要

三类议题共 18 对，每对只改一个百分比，比较结果随之翻转。两题都答对才算通过。4B 和 9B 各跑两组种子。完整选票下，直接读材料、重列数字、提供已计算人数三种方式，每组都只通过 0/18 对。跨种子重配原答案会得到 5 对全对和 6 对全反，单题总分完全没变。

进一步缩小任务后，保留全文只问一个判断，两种模型都通过 3/18 对。只给两个已经选好顺序的整数，4B 和 9B 分别通过 17/18、18/18 对。4B 唯一的错误是把 1,600 判断为严格大于 1,600。固定脚本直接比较人数，18/18 对通过。这只验证既定公式，不代表模型能从任意文本中正确提取数字，也不替代政策选择。

**可明确写成公式的判断，让脚本算到底。** 本机共调用 648 次，252,341 tokens。四个正式本机批次记 720 credits，另有 216 次诊断调用未写入表决账本。没有新增云端调用。

# Does another table improve the schedule?

[Decision rule and study design](../docs/CONSULTATION_THEORY.md) · [中文结论](#中文结论)

The original planner ranks a finite menu. A search specialist can look outside it. An hourly reviewer checks the selected schedule against worker overlap, room overlap, minimum rest and maximum continuous work. The planner and reviewer use the same declared priority order. These experiments use deterministic programs on synthetic rosters, with zero model calls and zero model tokens.

## Same capabilities, different organization

We recorded the [comparison criteria](../docs/CONSULTATION_THEORY.md#paired-experiment-design) in local commit `fcadc94` before running the trials. There are 81 cases on 27 rosters. Each case has four SQLite ledgers per budget. All 648 proposed schedules passed the independent hourly check. Within each budget, direct, delegated and selective review produced identical schedules and status on every case.

| Additional visit limit | Approach | Improved over ranking | Search undecided | All flags true | Changes | Work credits | Visits | Seconds |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10,000 | Ranked | — | — | 34 | 863 | 81 | 0 | 34.02 |
| 10,000 | Direct | 3 | 1 | 37 | 864 | 243 | 19,185 | 36.71 |
| 10,000 | Delegated | 3 | 1 | 37 | 864 | 243 | 19,185 | 47.59 |
| 10,000 | Selective | 3 | 1 | 37 | 864 | 139 | 19,185 | 45.01 |
| 200 | Ranked | — | — | 34 | 863 | 81 | 0 | 45.03 |
| 200 | Direct | 1 | 14 | 35 | 863 | 243 | 3,963 | 50.37 |
| 200 | Delegated | 1 | 14 | 35 | 863 | 243 | 3,963 | 50.18 |
| 200 | Selective | 1 | 14 | 35 | 863 | 139 | 3,963 | 50.18 |

Each row totals 81 runs. Changes count shifts moved relative to each input, including provisional schedules. All improvements in these two batches were completed and approved. The ranked baseline makes no global optimality claim. A three-credit ceiling applies to every run. Each work message costs one credit. Visits count only the extra search for priority improvements. Timings include planning and writing local ledgers, with one measurement per case and approach. The offline verifier runs outside that interval. Elapsed time varied even for the unchanged planner across batches.

Selective review skipped 52 consultations, saving 104 of 243 credits (42.8%) compared with unconditional delegation. The skipped reviews needed no search visits in these runs. The saving represents 52 fewer searcher reports and 52 fewer hourly reviews. It did not reduce the total visit count. On the 200-visit run, all 14 paused child tables together had already used 28 credits awaiting parent settlement. Counting only settled work would understate consumption.

### Where the extra work mattered

| Case | Starting flags → reviewed flags | Changes before → after | Visits | Result at 200 |
| --- | --- | --- | ---: | --- |
| 701 coupled | 1110 → 1111 | 5 → 5 | 163 | Improved |
| 706 coupled | 1110 → 1111 | 9 → 9 | 343 | Undecided |
| 708 coupled | 1110 → 1111 | 18 → 19 | 835 | Undecided |

The fourth priority puts D on day 1. For 701 and 706, an extra search met it without increasing the number of changes. For 708, it cost one additional change. The same specialist on a flat table found all three gains. The extra organizational layer contributed no further gain on this workload.

At the larger limit, the 29 escalations produced three improvements, 25 confirmations of the original flags and one unresolved case. All 17 escalations for fixed starts were confirmations. The forced exception profile contains a contradiction by design. All 18 exception cases attained their relaxed upper bound without meeting every flag. A gate that only stopped when every flag was true would have requested 18 unnecessary consultations.

## Can the planner rule out unnecessary reviews?

After inspecting the first batch we recorded a [follow-up design](../docs/CONSULTATION_THEORY.md#follow-up-design-after-inspecting-the-first-batch) in local commit `0ef4db8`. On development case 707 the basic method used 157 visits to exclude the third preference and exhausted its remaining 9,843 visits on the fourth. Putting tightly constrained shifts first ruled out the third in two visits and found a witness for the fourth in 1,096 more. It changed 20 starts, the same number as the original proposal.

We then held the review limit at 10,000 and ran four selective strategies on 18 other rosters with four profiles each. All 288 schedules passed the hourly checks. Each approach returned the same priority flags on all 72 cases. The two unresolved basic cases were fixed starts on 902 and 904.

| Strategy | Reviews requested | Improvements | Undecided | Work credits | Visits | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Basic | 26 | 2 | 2 | 124 | 29,146 | 41.91 |
| Pair checks only | 2 | 2 | 0 | 76 | 3,378 | 39.58 |
| Tightest domains first | 26 | 2 | 0 | 124 | 1,384 | 34.71 |
| Combined | 2 | 2 | 0 | 76 | 1,273 | 36.78 |

The pair check removed 24 reviews. Search order reduced the work inside the reviews. Compared with basic selection, combining the changes saved 38.7% of the work credits and 95.6% of the additional search visits. These percentages describe this case mix. The timing includes substantial work outside the search and does not decrease proportionally.

Only the coupled profiles on 903 and 907 needed the combined review. On 903 it preserved C's start, moving from `1100` to `1110` in 105 visits with five starts changed. On 907 it placed D on day 1, moving from `1100` to `1101` in 1,168 visits with 20 starts changed. Both kept the planner's change count.

**Same score, different consequences.** On 907, ten starts differed between the basic and combined results. Summed absolute displacement from the original rose from 737 to 750 hours, even though both met the same priorities and changed 20 shifts. These numbers measure displacement of start times across a week. They are not hours worked. The verifier reports the differing shift IDs in `different_plans_at_equal_priority`. A requester who cares about the distance of a move needs to price or constrain that change explicitly.

The single-case command defaults to `combined`. The first experiment fixes `basic` for all four modes to retain the original comparison. The second runs each strategy explicitly. Both experiments use the same generator. The second batch tests different seeds within that generator, so generalization to operational schedules remains open.

## Can a tied plan disrupt fewer shifts?

The [draft policy](../docs/CONSULTATION_THEORY.md#a-second-objective-after-the-priority-decision) was recorded in local commit `c373583` before running this batch. It moves one shift at a time while keeping all flags fixed, including the false ones. On the earlier diagnostic case 907 coupled, 1,143 checks found no such move. A different plan with a smaller total can put some individual shifts farther from their original starts.

We made 72 decisions on 18 new rosters with the combined strategy. All 72 completed, using 84 work credits once. We generated two drafts independently from each decision. All 144 passed hourly verification, kept every flag and left each shift no farther from its original start. The drafts used local computation and no additional work messages, model calls or credits. They did not change the decisions or inherit their votes.

| Checks allowed per draft | Lower total displacement | Fewer shifts moved | Smaller worst move | Unfinished | Shifts moved | Total displacement (h) | Checks used | Seconds |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original decision | — | — | — | — | 763 | 21,871 | 0 | — |
| 200 | 15 | 3 | 5 | 44 | 758 | 21,622 | 12,191 | 0.29 |
| 10,000 | 18 | 3 | 12 | 0 | 758 | 21,346 | 45,455 | 1.38 |

At 10,000 checks, 8 of 24 seven-shift cases improved, as did 7 of 24 eleven-shift cases and 3 of 24 twenty-two-shift cases. At 200 checks, all 24 large cases reached the limit with no improvement. A cutoff says little about the remaining opportunity. The longer runs saved 525 displacement hours in total. Three profiles on roster 1106 contributed 78 hours each to that sum. Those are repeated observations on one roster. On 1208 coupled, displacement fell from 846 to 805 hours with the same 20 moves.

Timings cover draft generation and checking after the initial replay. The verifier recomputes the schedules and metrics and checks the format of the reported times. Elapsed time cannot be reconstructed from the schedules. The measure of disruption ignores effects such as crossing a date boundary, changes to childcare or a worker's preferred direction of travel.

## Reproduce

From the source checkout with Python 3.11 or later, choose fresh output directories. Running each command creates the per-case ledgers, verifies them and writes `metrics.csv`. Append `--verify-only` to check the corresponding directory again without writing. Use the same limit and comparison options.

```sh
python -m examples.priority_benchmark reports/priority-full
python -m examples.priority_benchmark reports/priority-small --review-nodes 200
python -m examples.priority_benchmark reports/priority-holdout --compare-strategies
python -m examples.priority_benchmark reports/priority-holdout --compare-strategies --verify-only
python -m open_roundtable verify-priorities reports/priority-full/708-coupled-selective.sqlite3
python -m examples.disruption_benchmark reports/priority-disruption
python -m examples.disruption_benchmark reports/priority-disruption --verify-only
python -m open_roundtable reduce-disruption reports/priority-disruption/1106-original.sqlite3
```

The CSV records flags in priority order. A `first_gain` of 4 means the fourth flag was the earliest improvement. Zero means no improvement. An `unknown` row includes the best plan retained when the limit was reached. The flags after `optimal_prefix` describe that plan and can still change.

### Fresh run with recorded funding

After adding a separate record of each opening grant, we exported local commit `14124bd` to an isolated directory. Its verifier accepted the 1,008 earlier databases. We then reran the four batches into fresh directories. Each of the 1,008 new databases contained one opening grant of three credits. Matching root and child roles in place of their randomly generated IDs gave identical topic states, balances, rosters, messages, proposals, votes and delegations for every pair. All 1,080 CSV rows agreed on every field except elapsed time, which we excluded from the comparison. The draft experiment contributes two CSV rows per database. Timing figures above refer to the first runs.

## 中文结论

在 27 张合成班表、81 组需求上，同层复核和委派子圆桌选出的排班逐组相同。额外搜索上限为 10,000 次时，701、706、708 三组组合偏好得到改善，其中 708 需多改一个班次。按需委派跳过 52 次复核，节省 104 credits，搜索访问总数保持相同。预算降至 200 次后只有 701 改善，14 组保留可行提案并暂停。实验只比较已编码偏好与程序专家，无法推断真实员工满意度。

另取 18 张班表、72 组需求，加入班次成对检查后，只需对 903 和 907 的组合偏好发起追加会诊。先搜索可选时间少的班次后，组合策略总计访问 1,273 个位置，消耗 76 credits，保留两次改善。907 的两份同分方案有 10 个班次的开始时间不同，说明同样的改动班次数仍可能带来不同影响。

再取 18 张新班表做 72 组实验，原会诊消耗 84 credits。保持每项偏好不变，在每份草案最多检查 10,000 个候选时间时，18 组减少累计偏移，12 组缩小最大偏移，3 组减少改动班次。总偏移从 21,871 降到 21,346 小时，其中 234 小时来自同一张表的三组需求。这个指标衡量开始时间相对原表的移动距离，不能解释为节省工时。新草案只在本地计算，没有额外扣费。

独立源码快照回放了 1,008 份旧账本，并从头生成带拨款凭据的 1,008 份新账本。按父子角色对齐随机编号后，提案、选票、发言和资金记录一致。核对 1,080 行指标时排除了耗时。

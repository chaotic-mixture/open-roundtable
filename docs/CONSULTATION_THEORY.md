# When can another roundtable improve a decision?

[中文摘要](#中文摘要) · [Project charter](../PROJECT_CHARTER.md) · [Open questions](DECISIONS_AND_OPEN_QUESTIONS.md)

This is a testable proposal for one class of decisions. The charter leaves the choice of participants, voting rules and resource policy open. Here the requester supplies an ordered list of conditions that can be checked on a proposed answer.

## Separate three effects

Suppose a planner has a feasible answer and a finite menu. Another member can contribute by finding a better answer outside the menu, correcting the ordering inside the menu, or checking whether the answer should be used at all. Relaying the same choice through a child table can change the budget and the voting procedure even when it leaves the choice unchanged.

For example, two members supporting a proposal and one opposing it form a majority at a flat table. Put the two supporters in a child table, give that table one parent seat and keep the dissenter at the parent. The same individual preferences now yield a tie at the parent. When evaluating delegation, hold the information, work and decision rule fixed where possible. Measure the schedule, the ballots and the cost separately.

## A stopping rule for ordered priorities

Let F be the nonempty set of schedules satisfying the hard rules. For each schedule x let b(x) be its vector of true/false preferences in priority order. A true flag beats a false flag at the first difference. The requester must explicitly choose that order. For example, keeping a pickup deadline can outrank any number of lower-priority requests. Count changed shifts separately.

The planner knows a feasible schedule x. To bound what else could happen, drop worker and room interactions and allow each shift any start within the week that preserves its duration. For each condition in order, restrict its shift's remaining start hours to those meeting the condition if any exist. Otherwise record false and leave that shift's domain unchanged. This produces an upper bound U.

Each condition reads only one shift. The relaxed domain therefore remains a product of independent start sets. At each step, a nonempty restriction retains exactly the starts attaining the best flag available with the preceding choices. An empty restriction proves that flag impossible under those choices. Induction gives the best relaxed vector. Since the relaxation contains F, every feasible vector is at most U. If b(x) equals U, an additional search cannot improve its priority vector. This says nothing about the smallest possible number of shift changes or the meaning of uncoded text.

When a gap remains, inspect the priorities from first to last. Keep the current schedule as a witness. A true flag needs no new search. For a false flag, ask whether a hard-feasible schedule can meet that condition together with every earlier true condition. An earlier false flag was already ruled out under a weaker or equal set of requirements, so it cannot become true here. A witness strictly improves the vector, even if it sacrifices later flags. An exhaustive negative result fixes this bit at false. A node limit leaves the bit undecided and ends the review.

After each decided bit, the witness has the best attainable prefix of that length. This follows by induction from the two possible outcomes of the feasibility query. At interruption the witness is still feasible and at least as good as the starting vector. A complete prefix proves optimality of the flags subject to the hard-rule solver's correctness. The independent hourly checker can reject a bad witness. Checking a positive example alone cannot establish that an alternative is impossible.

Counterexample to unconditional escalation: two shifts fixed to the same room at the same time can each retain their start in isolation. The relaxed upper bound permits both. Hard feasibility prevents the second success under the first. A gap in the bound is a reason to investigate, with no guarantee of improvement.

## What a credit measures

A work message consumes local test credits. Funding a child reserves part of the parent's balance. Settlement posts an inclusive delivery and returns unused credits. In the ledger of a funded root, with no transfer outside the tree, the following quantities must agree.

1. Root balance plus posted root costs plus outstanding child reservations.
2. Sum of available balances throughout the tree plus the costs of all work messages, excluding parent deliveries.

To see why, expand each open reservation into its child's balance, work and further reservations. Replace each settled delivery by the work it includes. The unused part of a settled allocation has already returned to the parent. Counting both the delivery and its source messages overstates consumption. Counting only delivered work understates it during a pause. For a subtree read after settlement, add the amount returned to its parent on both sides. The current kernel reconstructs this total from surviving entries. An independent funding record is needed to detect a consistently altered root balance.

## Paired experiment design

Define the comparison before running the new batch. All four modes start with the same ranked repair and receive a maximum of three credits. A planner costs one. A search specialist costs one. An independent hourly reviewer costs one. The two additional roles are deterministic programs. No model calls are required.

| Mode | Work | Question |
| --- | --- | --- |
| Ranked | Original candidate ranking | How good is the starting plan? |
| Direct | Planner, prefix search and reviewer at one table | What changes with extra expertise? |
| Delegated | Same searcher and reviewer at a funded child | What changes with the hierarchy? |
| Selective | Delegate only below the relaxed upper bound | Which reviews can be skipped without losing priority? |

Use seeds 501–509 with the original two criteria as a historical control. Use fresh seeds 701–709 and 801–809, with three rosters each of 7, 11 and 22 shifts per batch. Apply four profiles to each fresh roster. Compare results within each roster and profile. These are 81 paired cases on 27 distinct synthetic rosters. Multiple profiles on one roster are dependent observations.

| Profile | Priorities, highest first |
| --- | --- |
| Original | Keep A's start, start B before noon. |
| Coupled | Keep A's start, start B before noon, keep C's start, start D on day 1. |
| Exception | Keep A's start, move A exactly one hour later, start B before noon. The second condition conflicts with the first by construction. |
| Fixed starts | Keep the original start of each of A, B, C and D, in order. |

Use 10,000 additional search visits per review, shared across all prefix queries. Repeat with 200 visits to test interruption. Keep the original planner budget unchanged. Rotate execution order. Record first differences, full and partial results, changed shifts, work costs, unresolved reservations, search visits and elapsed time. Timings include local SQLite work and exclude offline verification. Zero visits can still involve computation.

Reject the policy on any invalid witness, regression in priority order, inconsistent credit total, or difference in the proposed schedule or certification status between direct and delegated review. Selective review must match delegated priority and status and spend no more credits. A successful saving requires at least one skipped review. Count an improvement after interruption as a provisional proposal only. Report the number of completed improvements separately.

## 中文摘要

这是一个待检验的会诊策略，适用于明确列出优先顺序且每条偏好只涉及一个班次的任务。先忽略人员和房间之间的冲突，算出理论上能满足的最好偏好组合。如果现有合法方案已经达到这个上界，继续搜索无法改善偏好排序。否则按优先级逐项查找更好的可行方案。搜索超限时保留当前见证和已确定的前缀，未查明的条件保持未知。

实验将新增搜索能力、改变组织层级和按需调用分别对照。子圆桌尚未结算时也会产生实际消耗，结算后不能重复计入父子两层。票决状态、方案质量和资源使用分别报告。即使所有偏好都已达到可行最优，也可能存在改动更少的方案。此策略只处理显式编码的条件。

# Research organizations made of agents

[中文研究笔记](#规模化智能体研发组织)

What does an organization retain when a model session ends? Open Roundtable can ask that question at a small scale. A handoff can carry a result, its source, the conditions under which it holds and the cost of checking it. A recipient should be able to reject stale work.

## Read counts in context

Anthropic reported about 43,000 agents active at a time on its most used internal platform in October 2026. It also described overhead from approval and coordination processes. These are observations about one internal deployment. [Anthropic platform report](https://www.anthropic.com/institute/scaling-agents)

METR studied interactions among groups of agents over an investigation period. Counting groups encountered over time answers a different question from measuring concurrent agents. Neither statistic tells us how many independent sources contributed to a decision or how many outputs a person could verify. [METR assessment](https://metr.org/blog/2026-12-22-anthropic-alignment-assessment/)

Two narrower accounts motivate controls. Anthropic describes how dependencies between subtasks affect the value of parallel search. A research preprint evaluates changes to an agent on a bounded set of tasks. Results on previous tasks alone cannot establish transfer. [Research system engineering report](https://www.anthropic.com/engineering/multi-agent-research-system), [recursive improvement study](https://arxiv.org/abs/2609.26457)

## Questions we can test

| Proposed change | Control | What to measure |
| --- | --- | --- |
| Divide a problem by evidence source | Same seats and budget with shared inputs | Independent facts recovered, correlated errors, disagreements left unresolved |
| Allow members to exchange information | Private revote and one call with the complete record | Corrections, regressions, missing votes, review time and message cost |
| Reuse a calculation | Recompute once per recipient, then change one input | Duplicate charges avoided, stale references rejected, time to check the source |
| Route a task through a specialist catalog | Fixed rule filter and unchanged membership | Eligible services found, wrong assignments, work delivered and cost of handoff |
| Carry a process into the next batch | Fresh, held-out requests at the same budget | Quality gain after maintenance, time spent reading and discarding obsolete work |

The [split-report experiment](../examples/evidence_results.md) tests information exchange. Its [citation replay](../examples/evidence_citations.py) checks accounting on a new database. [Capability discovery](CAPABILITY_REUSE.md) separates finding a service from changing the roster. [Organizational adaptation](ORGANIZATIONAL_ADAPTATION.md) proposes further controls. Human review time, long-term transfer and optimal team size remain open.

## 规模化智能体研发组织

圆桌要研究的问题是，一次会诊结束后，下一组成员能否低成本核对并复用结论。交接时需要保留来源、适用条件、核验方法和成本。输入改变后，旧结论应当失效。

上方的两份公开调查使用不同分母。平台某一时刻的并发量、调查期内接触的群组、消息数和独立证据数必须分开。仅靠规模数据无法推定合适的组织大小，也无法估算人工能核验多少产出。

- 分工时固定席位和预算，区分独立来源、同源转述和相关错误。共享底座或转述同一份报告不能重复增信。
- 比较直接通信、独立复投和一次读齐材料，分别计量信息补全、新错误、缺票、消息成本和人工审阅负担。
- 复用核算时检查来源、适用范围和重复收费。发现能力时先固定成员，再研究是否值得调整组织。
- 经验继承要在未见任务上复验，并扣除维护、查阅和淘汰旧流程的成本。成功复算一次账本仍不足以证明长期净收益。

本页整理公开研究和待检验假设。现有小规模结果的范围见[分片材料实验](../examples/evidence_results.md)和[能力复用](CAPABILITY_REUSE.md)。本页不改变章程、表决门槛或阶段验收条件。

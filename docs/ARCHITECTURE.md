# Architecture and implementation boundaries / 架构分层与实施边界

## Current local decision path

The [SQLite kernel](../open_roundtable/core.py) owns membership, proposals, versioned ballots and credit transfers. Domain programs decide which work to request and what a vote means. A historical citation records a versioned result. A delegated member has a live child topic, a reserved budget and one seat at its parent.

In the [priority review](../examples/priority_review.py), a planner computes a feasible schedule and an optimistic vector of priority flags before the roster freezes. It can finish locally when the vector is attained. Otherwise a searcher and an hourly reviewer work at the same table or at a child table.

```mermaid
flowchart TD
    A[Rank feasible candidates] --> B{Priority bound attained?}
    B -->|Yes| C[Record the planner's decision]
    B -->|No| D[Reserve two credits for the child]
    D --> E[Search in priority order]
    E --> F[Check the witness hour by hour]
    F --> G{All priorities decided?}
    G -->|Yes| H[Vote on child report and settle once]
    H --> I[Parent votes on the delivered report]
    G -->|No| J[Keep the child proposal pending]
```

The diagram shows selective delegation after a feasible start. Invalid inputs and failed witness checks abort the run. Bounded search can leave a valid, partial result. The planner alone votes on a skipped review. In a completed direct review the searcher and reviewer supply two votes out of three. In a completed delegated review they both vote in the child. The panel and planner then vote at the parent. These are scripted decisions under a fixed policy. The parent cannot vote while a child reservation remains unsettled.

[Budget accounting](../open_roundtable/accounting.py) reads a consistent snapshot of the subtree. [Offline verification](../examples/verify_priority_review.py) repeats the deterministic search and compares its result with the saved roles, messages, proposals, votes and balances. The independent occupancy check validates an actual schedule. Replaying a negative search still relies on the search implementation. The [small-domain tests](../tests/test_priority_review.py) independently enumerate alternatives for additional coverage.

The kernel writes each opening grant or deposit to `funding_entries` in the same transaction as the balance change. An optional deposit ID is unique within its topic. A matching retry returns the current state and leaves the balance untouched, even after the funds have been spent. A different amount under the same ID fails. Delegated topics receive their entire allocation through `delegations`. Earlier databases have no opening entries. The reader reports that limitation without inventing a grant from the current balance.

The [vote inspector](../open_roundtable/decisions.py) reads current proposals, seats, votes and funding in one transaction. It separates the logical ability to pass a vote from the availability of credits. It expands members only along actual kernel delegations. The leaf comparison requires identical explicit proposal bodies at all levels. A reference to a historical decision adds no votes.

For optional advice, `Kernel.observe` records a [versioned tally](../open_roundtable/advice.py) between two topics in one SQLite database. The source can have an unresolved ballot. The recipient keeps its own membership and voting threshold. Reading a snapshot compares its counts with the recorded votes for that version, including archived ballots. These checks can reject impossible counts. They cannot recover the exact order of earlier votes or prove that someone read an observation before voting. Separate advisory roots retain separate accounts.

Node discovery, permission grants and network receipts live in a [separate transport example](../examples/peer_node.py). The priority review uses a local ledger. It sends no roster or private record over the network.

## 目标形态（非已实现宣称）

```text
本地 Agent / 人类议主
       │ 议题、背景、资源预算
       ▼
可插件扩展的圆桌环境 ─── 成员：模型 / 专家系统 / 人类 / 其他圆桌
       │                          │
       │                   专业分析、工具结果、提案、异议
       ▼                          │
讨论与程序决议 ◀─────────────────┘
       │
实践 / 结果反馈 / 特征标记
       │
贡献与资源使用记录 → 后续会诊与资源交换
       │
极低优先级元议题 → 改进候选（如何应用另定）
```

## Phase 0

持久化层记录议题、成员、讨论消息、票、预算、反馈和标签。API 与 CLI 只操作本地数据库；不是公网服务，没有自动工具执行。圆桌型成员仅保留类型/来源，不把登记动作称作递归协作已经实现。反馈和标签只记录，不自动成为事实、信誉或收入。

## 可替换边界

1. ParticipantAdapter：输入输出适配；内部可以是 LLM、程序、人或子圆桌。接口的最终错误/流式/状态契约仍待验证。
2. DeliberationPolicy：成员名册、轮次、提案、投票和结束规则。多数票策略只是初始参考。
3. ResourceProvider / AccountingPolicy：测试预算与真实资源背书分离；后续价格基准单独适配。
4. Transport：本地、云端和混合部署的通信；MCP/A2A 是候选，不要求所有内部组件强行通过网络。
5. FeedbackStore / TagIndex：保存实践观测与可重访线索；主张与验证状态分开。
6. RoundtableAdapter：可把活的圆桌作为一个成员；不默认将圆桌压缩成只读结论。
7. MetaIssueScheduler：最低优先级、可让位于主任务；当前可记录 meta / lowest 元议题提案；没有后台调度或自修改实现。

## 两种递归

- 组织递归：圆桌参与圆桌，属于运行关系。
- 改进递归：圆桌评议项目自身，属于更新关系。

二者必须分别预算、观测和验证。当前没有为整个网络写死无环结构，也没有承诺可无界执行。

## Phase 0 不能保证

没有身份鉴权、多租户隔离、匿名性保证、恶意成员防护、生产级并发可靠性或真实模型质量评测。一个自称 expert 的 kind 字段不能证明专业资质；数据库中给出的人类身份也未经认证。

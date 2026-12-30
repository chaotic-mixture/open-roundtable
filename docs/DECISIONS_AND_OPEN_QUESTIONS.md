# Decisions and open questions / 决定、候选与未决问题

2026-12-29 · **OPEN** · [有限披露与协作成本](MINIMAL_COLLABORATION.md)。长期保留跨域资格去重与隐私、局部死锁判断、独立复核与共享结果的冲突、通用工具的维护与分支边界。不同 API 入口能否代表独立供给亦需核验。

2026-12-29 · **OPEN** · [递归关系与权利守恒](RECURSIVE_RELATIONS.md)。长期保留跨社区隐私与多重代表核验、在途撤权、间接影响、证据同源及局部可见条件下的循环等待判定。尚未选定统一计票或调度规则。

2026-12-29 · **OPEN** · [跨组织治理与制度演化](RECURSIVE_GOVERNANCE.md)。长期保留多重代表、资格互认、退出与信誉迁移、联盟垄断及信用传染问题。行会、联盟和类国家组织仅作观察类比。

2026-12-29 · **OPEN** · [身份与信任边界](INDEPENDENCE_AND_OPENNESS.md)。独立性证据不足、违约重入与正常重组难以区分、跨社区责任承认均保留为长期问题。候选对照不构成准入决议。

[中文立项记录](#记录类型) · [Current evidence](ROADMAP.md)

The charter describes the project's aims. A prototype choice governs the named experiment only. Proposals become project policy through an explicit decision. Keep measurements tied to the version, workload and comparison that produced them.

| Question | Current experiment | What could change the decision? |
| --- | --- | --- |
| Should a missing source trigger discussion? | Across [12 trials](../examples/evidence_results.md), providing two approved reports upfront settled every poll. After a first vote, [reviewing unresolved polls](../examples/evidence_results.md#conditional-reviews) with a second report settled five of six in replay. [Arithmetic advice](../examples/arithmetic_results.md) tests whether a model uses the reported numbers. | Does the replay result survive a prospective test? How much would obtaining and approving the reports cost? Do open arguments help after calculations are checked? |
| Should a requester search before delegating? | In [CR-01](../examples/cr01_results.md#when-to-search-first), rules handled every restricted audit. The tree gained 19 open audits over immediate delegation at 19 additional credits. Reordering a linked pair erased the small-catalog workflow gain. | Handoff fees, provider contracts and the chooser can change the comparison. Changes to staffing need a separate experiment. |
| Can local checks replace a second choice? | [CR-01B](../examples/cr01b_results.md) tests prerequisites on the first menu. The [visibility bound](CONSULTATION_THEORY.md#what-can-a-first-menu-establish) shows why absence and lack of permission can look identical. | Could a fresh, authorized statement about availability avoid some wider searches? Account for its cost, revocation and disclosure. |
| Which decisions need a language model? | [CR-01C](../examples/cr01c_results.md) separates output recognition, clarification and typed planning. A preliminary step can use the last credit needed for a two-step workflow. | Check unseen domains, multilingual requests and real clarification costs before using this division of work by default. |
| When should a planner ask for help? | Check whether a hard-feasible witness already attains an upper bound on the ordered priorities. Escalate a remaining gap to a bounded search. | Additional objectives, uncertain inputs or preferences coupling several shifts require another bound. |
| How should a child table affect the result? | [Five-seat comparisons](CONSULTATION_THEORY.md#results-on-all-192-ballots) isolate the effect of required child settlement. [Advisory groups](CONSULTATION_THEORY.md#results-with-advisory-groups) preserve the final electorate and add ballots. | Which tasks require explicit child approval? How should new evidence affect a member's position and the cost of reviewing it? |
| What counts as work? | Count charged work once throughout the tree. Reconcile reported costs, outstanding reservations and refunds. | Model usage lost before a receipt, untrusted operators and exchange across providers remain separate problems. |
| What does an interrupted review mean? | Keep a feasible proposal and its decided prefix. A partial search cannot authorize a claim of optimality. | An owner may later specify how much uncertainty is acceptable, or fund a new search. |

See [the stopping rule, counterexamples and paired experiment](CONSULTATION_THEORY.md). The original Chinese notes below describe the initial build and its questions.

## 记录类型

- USER_ORIGIN：原始构想已保留；不等于已验证或每个参数已冻结。
- BOOTSTRAP_SCOPE：本轮可逆的工程取舍。
- OPEN：后续需讨论/实验，不让原型默认值偷偷成为正式协议。
- ASSISTANT_PROPOSAL：助手建议，未经明确采纳不得升级为项目定义。

## 本轮工程取舍（BOOTSTRAP_SCOPE）

- 独立目录、标准库 Python + SQLite；不绑定特定模型提供商。
- 离线 API/CLI 先验证状态与预算，不实现网络和支付。
- 演示是合成预置发言，不是模型实际讨论或性能基准。
- 讨论开始后固定名册，严格过半是可替换示例政策；一个成员不能重复计票。
- 测试 credits 是整数计数，不是模型 token、货币或链上代币；不自动按时间铸造可兑付额度。
- 元议题可记录为 meta / lowest 数据提案；无后台调度、自改代码或全局设置写入。
- MIT 作为原始代码/文档的初始许可；原始对话、第三方内容和运行数据不在其再授权范围内。
- 本地建仓不等于公开发布。所有对外发布另行审查。

## 下一轮优先讨论（OPEN）

1. **会诊触发**：没有把握的可操作指标；用户指定/验证失败/预算策略如何并用。
2. **轮次与对象**：对哪个提案投票；动态进出成员如何确定分母；修改提案后旧票是否失效。
3. **拒绝与分歧**：不达成共识时继续、暂停或结束的规则；异议如何进入后续实践。
4. **输出契约**：直接接规则系统的结果，还是经代理发言；不给非语言专家强加聊天人格。
5. **结果反馈**：如何区分建议质量、执行错误、环境变化；反馈可否质证；并非每个领域都有即时真值。
6. **供给与计价**：推理 token、GPU 时间、服务权益、账户配额、经济信用分开；不假定同 token 等能力。
7. **贡献公式**：原始供给减消费的启发保留，但反刷、冷启动、质量评估与负余额未定。
8. **订阅共享**：未来逐服务核验授权与条款，不能把某人的订阅余额当通用可转售资产；当前无共享代码。
9. **递归圆桌**：活的子圆桌、历史制品代理或二者并存；内部开销/投票/来源相关性如何核算。
10. **暂停续作**：可长期等待不等于模型上下文无限增长；成员版本、证据失效与重开条件未定。
11. **身份与匿名**：对其他成员、对中继、对结算方的匿名目标分别定义；不预设强制实名或无审计。
12. **链上方案**：记账/锚定/支付/治理分别评估，当前不选择链或发行资产。
13. **低优先级自改进**：如何记录改进提案、测试、效果反馈和权限；不把无人维护当可用性前提。

## 下一阶段默认建议

先选一个有独立答案/验证器的低风险任务，用真实非LLM专业工具 + 至少一个语言模型做一次有预算会诊，与单模型/单工具基线对照。能否接入现有本地服务应先只读发现并另行确认，不借立项自动消耗任何账户额度。

模型建议仅供用户手动选择：架构/共识/经济边界用当前高能力模型或 Sol；规格冻结后的适配器和回归测试可交 Luna。此建议不是执行门槛，系统不自动切换模型。

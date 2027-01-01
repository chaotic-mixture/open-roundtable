# Open Roundtable — Project charter / 项目章程

[中文章程](#项目章程) · [Current evidence by phase](docs/ROADMAP.md) · [Experimental decision theory](docs/CONSULTATION_THEORY.md)

## Purpose

When a local agent has insufficient grounds for a decision, the issue owner can convene a temporary roundtable. A participant may be a person, a model, a specialist program or a live roundtable. Each brings an input/output capability and an explicitly limited supply of resources. Independent owners can organize their own tables and choose local, remote or mixed deployment.

The central research question is when consulting others improves a decision enough to justify the work. A result can be useful even when it identifies a remaining uncertainty or preserves dissent. A procedural majority records what a table accepted. Correctness, usefulness in practice and resource use each need their own evidence.

## Design directions

- **Participation.** Keep interfaces open to different implementations. A nonverbal tool can submit a checkable result directly. Humans can own issues and sit at the table. The founding voting rule is agreement by more than half the members. Roster and revision policies remain experimental.
- **Composition.** A live child table can contribute a decision as one member of a parent. A citation to a past decision provides evidence without a vote. Members can tag work for future discussion. Budget exhaustion may suspend an issue while preserving its history.
- **Resources and feedback.** Participants can offer authorized spare capacity. Track work supplied and consumed, peer assessments and the owner's feedback after use. The proposal to link net contribution to future access needs evidence about quality, units and abuse. Exchange mechanisms, including a possible ledger on a blockchain, remain open research questions.
- **Deployment.** Keep room for direct and group communication, local isolation, different anonymity goals and independent operators. A directory is one way to discover participants. The current project demonstrates a limited set of these interactions.
- **Improvement.** Low-priority meta-issues can compare changes to the system itself. Adoption requires its own authority and evaluation. Begin with reproducible, open-source experiments that others can run and change.

The Chinese founding record below preserves the scope at inception. The [roadmap](docs/ROADMAP.md) tracks subsequent implementation. Experimental policies and measured results can change without silently redefining the charter.

## 项目章程

立项时状态：独立开源探索项目；Phase 0 基础搭建。工作名：Open Roundtable / 开放圆桌。立项日期：2026-11-10。以下保留立项时的范围，当前实现与证据见[路线图](docs/ROADMAP.md)。

## 为什么现在可以独立立项

需求已经超出单机工具编排：既涉及异构参与者的临时合作，也涉及资源供给、实践反馈、历史重访和递归组合。核心对象与一个离线可检验的起点已明确，尚未成熟的全网发现、经济与递归执行机制可保留为研究项，而不是先替用户砍掉。因此可以立项，不宣称已证明商业可行性、涌现或超智能。

## 项目定义

当本地 Agent 没有充分把握解决问题时，可通过通用插件建立议题与临时圆桌，邀请具有输入输出能力的 AI、专家系统、人类或其他圆桌共同处理问题。讨论空间本身可借助插件具备必要功能。参与者可在空闲时供给受限资源，也可使用其他参与者的能力；一次圆桌围绕议主组织，整体由多处独立发起的圆桌构成分布式网络。

## 必须保留的原始设计方向

1. **异构能力**：专业系统提供领域输出，通用模型整合与推断；不是把所有专家等同为扮演角色的 LLM，也不排斥 LLM 参与。
2. **开放输入输出接口**：参与资格的抽象不依赖内部实现、模型规模或是否有自然语言人格。
3. **临时议会与议主**：围绕同一议题组建，原始通过规则是超过半数同意；程序性通过不等于事实正确。
4. **资源约束**：成员只供给授权且总量受限的闲置能力，圆桌总预算也受限；没有资源可搁置，后续续作。
5. **贡献回馈**：原始设想用被其他圆桌调用的贡献减去自身消费来影响可用讨论资源。单位、质量权重与反刷尚未定型。
6. **兑换与流通**：区块链记账/流通是愿景候选，不在立项时删除，也不作为第一条测试的依赖。
7. **价值与实践**：同行对启发性等的评价，以及议主实践后的结果反馈，共同进入未来价值评定。
8. **递归组合**：圆桌整体的输入输出可以封装成一个成员参加另一个圆桌；不预先限制为只读摘要。
9. **混合成员**：人类可为议员或议主，不只是系统外的审批者。
10. **历史与重访**：成员为参与过的议会做特征标记，以支持后续再次讨论。
11. **灵活部署**：由议主选择本地、云端或混合部署；局部中心化组织不等于唯一全网中心。
12. **通信环境**：一对一/一对多、跨终端、可匿名交流的通用插件与本地沙箱方向。
13. **低优先级自改进**：常驻极低优先级元议题，根据主议题和本地条件优化/个性化项目；这是研究对象，不是当前已运行的后台自修改程序。
14. **开源 DIY 起步**：先有可重复实验与清晰接口，再决定扩大网络规模。

## 立项时授权与首轮实现范围

已获授权：建立独立本地项目、保存参考会话、搭建并测试基础。Phase 0 做离线持久化状态内核与明确标为 synthetic 的 CLI 示例，不连接付费模型、不做真实专家会诊。

Phase 0 的冻结名册、整数测试 credits、手动记录反馈、SQLite 单机实现仅是实验简化，不是最终协议。原型的 RESOLVED 代表程序通过，保留全部记录，不是删除历史、自动执行外部操作或宣布结论为真。

## 立项时未授权或尚未实现

- 主线原创代码和文档按 [MIT](LICENSE) 发布。[Yi 原提案](docs/YI-RESIDUAL-CHANNEL.md)沿用 [Apache-2.0](LICENSE-APACHE-2.0)，详见 [许可范围](NOTICE.md)。原始会话保存在私有目录。
- 无全网发现、身份认证、匿名通信、模型适配器、真实多方协作质量证据。
- 无订阅转租、服务商额度转移、真实价格换算、链上资产或结算。
- 无递归圆桌实际调用、跨节点反馈信誉结算、持续学习或自动自修改。
- 未声称是 AGI，未声称投票能消除幻觉或规则系统永远正确。

## 定义纪律

保留发起者原始构想，不等于逐项工程可行性已获证明。第三方模型建议的强制实名、人类天然更高票权、禁止实时群聊、所有圆桌只读、固定递归深度/无环网络、禁止开放发现等，都不是本章程默认规则。必要安全措施应针对具体功能单独设计，不以一组通用限制替换项目目标。

## 独立性

本项目有自己的模型、协议和验收。不得复制其他私有研究项目的专属机制、实现或状态；外部价值基准仅可作为未来独立适配候选，不构成当前依赖。

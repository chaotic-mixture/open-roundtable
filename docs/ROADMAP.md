# Roadmap / 路线图

[v0.0.10 · When is another round worth it?](V0.0.10.md) · [Offline reproduction](V0.0.10.md#reproduce-offline)

**Phase 3 · Evidence before another vote, 2027-01-01.** The [first-vote replay](../examples/yi_results.md#first-votes-and-evidence) identified 11 informed errors in settled polls and three ties with no arithmetic errors. The [Yi pilot](YI-002-2027-01-01.md) and [sensitivity checks](YI-003-2027-01-01.md) compared 480 synthetic timing records and 672 local requests. A tighter ordinary table eliminated the apparent need for a correction at 148 and 152 bytes. Named fields helped both local receivers retain unknowns. These are offline routing recommendations and a synthetic communication experiment. The voting and network protocols remain unchanged.

**Phase 3 remains open.** Next, compare authorized evidence completion with a fresh independent vote and a vote after hearing peers. Hold the verified facts and spending limits fixed, distinguish judgments from missing replies, and measure whether the final choice improves. A future Yi test needs observations for which an efficient ordinary encoding actually loses relevant information.

**Phase 3 · Prospective reviews, 2027-01-01.** The [new experiment](../examples/revote_results.md) took the [v0.0.9 replay](V0.0.9.md#reproduce-offline) into 24 first polls with the same six seats. Four ties triggered fresh requests. Informed selective voting spent 90 calls and left one of 12 decisions pending, compared with 72 calls and three pending after a single vote. It also introduced two threshold errors. With split evidence the rule stopped 11 times before voters had both reports. Three calculation posts supported 52 live polls.

The [subsequent replay](../examples/yi_results.md#first-votes-and-evidence) checks claims independently and tests a separate trigger for evidence gaps. The effect of delivering new material in a live review remains open. Broader claims about independent operators, team size or durable learning need separate trials.

**Phase 3 · Separating measurements and preferences, 2026-12-30.** All 12 [six-seat trials](../examples/evidence_results.md) finished on the original routes, preserving the [first 181 positions](../examples/evidence_checkpoint/README.md). Providing both reports upfront took 72 calls and settled every poll. Revealing the other report and peer priorities on review took 142 calls, reduced errors by one on 180 paired checks and left two polls unresolved. Only three trials returned every ballot. No case met the repeatability criterion. A prospective follow-up should test the [unresolved-poll rule](../examples/evidence_results.md#conditional-reviews) and the shade result on new cases. [中文摘要](../examples/evidence_results.md#中文摘要)

**Phase 3 · Calculations as evidence.** In a [separate local test](../examples/arithmetic_results.md), 4B and 9B each got both sides of three of 18 comparisons right when given the full material and asked just one question. Supplying just the two target integers raised those counts to 17 and 18. In a separate SQLite replay, three [non-voting calculations](../examples/evidence_results.md#arithmetic-as-a-non-voting-source) supported 12 references without altering any recorded decision.

**Phase 3 · Mixed-model review, 2026-12-30.** In the [earlier six-seat comparison](../examples/civic_results.md), hearing other voters produced 170 correct factual checks versus 158 after private review and 149 at the first vote. The two distributed surveys accounted for ten of the twelve extra correct checks over private review, all ten from one model. Discussion left as many issues pending as stopping. Only one panel returned all 18 valid ballots. This motivated the separate format exercise and source comparison above. [Protocol](CIVIC_PROTOCOL.md) · [中文摘要](../examples/civic_results.md#中文摘要)

**Phase 3 research, 2026-12-29.** [CR-01](../examples/cr01_results.md) compares bounded retrieval, a full listing and immediate delegation under one common budget. The [design](CR01_PROTOCOL.md) holds membership fixed. [CR-01B](../examples/cr01b_results.md) tests local repair and delegation with controlled menus. [CR-01C](../examples/cr01c_results.md) separates intent recognition from execution. The staffing experiment, evidence of net reuse and learned routines remain open.

2026-12-28 · [组织能力固化与自适应演化](ORGANIZATIONAL_ADAPTATION.md)完成提案整理。Phase 3 拟比较缩编与按需会诊，Phase 4 核算复用净收益，Phase 5 检验休眠与恢复。尚未试验，不改变当前优先级与验收条件。

2026-12-29 · [能力发现与复用研究计划](CAPABILITY_REUSE.md)将 Phase 3 的[固定成员对照](../examples/cr01_results.md#中文说明)与组织缩编拆开。Phase 4 的复用依据与 Phase 5 的经验固化仍待验证，原阶段验收条件不变。

The phases below track separate research questions. The linked experiments give the scope of each result. The [Chinese roadmap and dated evidence](#路线图) also record follow-up trials.

[v0.0.8](V0.0.8.md) extends the [v0.0.7 checkpoint](V0.0.7.md) with live discussion, a prospective check on first-poll disagreement and explicit local model controls. Phase 3 remains open. The 27B result needs a test with other members and tasks.

| Phase | What the project has demonstrated | What remains open |
| --- | --- | --- |
| 0 · Persistent decisions | A synthetic topic survives a restart. An independent reader checks the SQLite balance, participants, messages, ballots and feedback. [Kernel verifier](../tests/verify_core.py) | Accounting uses local integer test credits. |
| 1 · Expert and model consultation | A local model and a scheduling expert check conflicts and propose repairs. Nine-roster comparisons measure preference satisfaction and costs. [Experiment results](../PROJECT_INDEX.md#scheduling-experiment-results) | How well the results transfer to operational rosters and new preferences. |
| 2 · Independent nodes | Same-host nodes discovered each other over mutual TLS and recovered saved results after a disconnect. In a separate trial, the receiver lost the model reply. A surviving observer measured one call while both ledgers showed zero posted credits. [Saved receipt recovery](#live-recovery-and-independent-receipt-comparison-2026-12-01) · [Independent usage measurement](#receiver-interruption-with-independent-model-usage-2026-12-01) · [Tagged release evidence](V0.0.6.md) | Recovery on separate physical hosts. Accounting when the upstream call is cancelled or its usage record is lost. |
| 3 · Roundtables as members | A parent delegates a budget and receives a child decision after settlement. In 18 model comparisons the proposed repairs matched and all paused. Specialist comparisons and 384 fixed-position trials isolate the effects of capability and organization. A [live discussion comparison](../examples/discussion_results.md) tests two local models with private first polls and revotes. [Model comparison](../PROJECT_INDEX.md#does-delegating-the-repair-change-the-decision) · [Specialist comparison](../examples/priority_results.md) · [Voting results](CONSULTATION_THEORY.md#results-on-all-192-ballots) | How people or independently operated models respond to new evidence, when optional discussion transfers to new tasks and how to measure the cost of extra ballots in practice. |
| 4 · Resource exchange | Nodes reconcile consumption and contribution, limit admissions and record private feedback against a receipt. [Node commands](../examples/peer_node.py) | Verifying entitlements across providers and preventing one participant from claiming rewards under multiple identities. |
| 5 · Testing proposed improvements | An experiment registered its acceptance criteria before comparing ranking policies on nine fresh rosters. Preference points rose from 32/63 to 44/63. Both policies passed the hard constraints. [Experiment](../examples/meta_consult.py) | Authenticating multiple operators and applying approved changes across nodes. |

### Phase 3 · When extra work helps

At 10,000 additional search visits, specialists improved 3 of 81 ranked scheduling proposals. Flat and delegated specialists selected the same schedules. On another 72 cases, checking pairs before delegation and ordering the most restricted shifts first reduced the number of child reviews from 26 to 2, retaining both improvements. The [study design](CONSULTATION_THEORY.md) and [reproduction guide](../examples/priority_results.md) separate the effects of search, organization and stopping. These deterministic trials use one machine and synthetic rosters.

On 72 further cases, [single-shift drafts](../examples/priority_results.md#can-a-tied-plan-disrupt-fewer-shifts) reduced displacement on 18 while preserving all priority flags. A [separate ballot comparison](CONSULTATION_THEORY.md#results-on-all-192-ballots) found that grouping the same people can prevent a flat majority from approving an identical motion. In one five-seat layout, changing the independent participant's position could never change approval.

An optional local [advisory snapshot](../README.md#keep-the-final-voters-and-record-advice) preserves dissent without taking a seat. In the [follow-up](CONSULTATION_THEORY.md#results-with-advisory-groups), retaining the five final voters preserved every flat decision. The cost in additional ballots varied by grouping.

The [two-round study](../examples/discussion_results.md) added a short public argument and a chance to revise each recommendation. On 48 issue views, direct and advisory decisions were correct 24 times with Qwen3.5 9B and 25 times with 27B. Required approval left two and five unresolved respectively. The [discussion protocol](DELIBERATION_PROTOCOL.md) includes private rechecks and pooled facts as controls. [Model settings](MODEL_CAPABILITIES.md) separate reasoning budgets from the number of consultations.

In a [prospective check on 96 fresh shared rosters](../examples/discussion_results.md#does-the-initial-split-signal-hold-up), the 27B first poll split on 11. Direct and advisory each gained two correct decisions over the initial vote and one over the controls. The 9B screen produced no splits. The next open question is whether the benefit survives using independently operated members with reliable evidence.

### Phase 2 · Recovered decisions

In a separate Phase 2 trial with ordered preferences, the sender recovered a paused decision after replay. The selected schedule missed the pickup deadline while preserving the late shift's start. An offline revision met the higher priority with one changed shift and remained pending a second vote in its own ledger. [Reconcile and revise a recovered decision](../README.md#reconcile-two-nodes-receipts-offline)

### Live recovery and independent receipt comparison (2026-12-01)

On one host, two nodes and a directory used temporary mutual TLS credentials with a local `qwen3.5:9b` model. After the consultation result was saved, the provider stopped before posting the network charge and returning its receipt. Two deliveries produced one expert call, one model call (346 input and 7 output tokens) and two settled credits. The scheduling decision remained `PAUSED`. The audit checked private markers from A, B and the directory and found none in the recorded traffic.

To reproduce from the source checkout, choose a fresh output directory and run the commands below. Replace `openssl` with its executable path if needed. Copy `request_id` from the verification output into the final command.

```sh
python -m examples.two_node_demo run reports/live-review --language en --with-criteria --bind-offer --fault before-receipt --temporary-tls openssl
python -m examples.two_node_demo verify reports/live-review
python -m examples.peer_node reports/live-review/A statement B reports/live-review/A-to-B.json --read-only
python -m examples.peer_node reports/live-review/B statement A reports/live-review/B-to-A.json --read-only
python -m examples.compare_statements reports/live-review/A-to-B.json reports/live-review/B-to-A.json --require-job REQUEST_ID
```

Each export contained one entry. The independent comparison returned one matched job, zero differences and a positive match for the requested ID.

In a separate same-host run at `bafd787`, the provider stopped after saving the result and before returning the receipt. After replay, independent local privacy checks inspected 18 traffic rows on A, 18 on B and 6 on the directory. Each checked two private fields from its own store and reported zero matching rows. The receipt reviewer matched job `8ed516b78a4eeb205421da84192fac0f39b0280b2581c9d1ef093513fc988185` to provider B and two settled credits on both statements. Two deliveries used one expert call and one model call (346 input tokens and 7 output tokens). The proposal remained paused.

### Receiver interruption with independent model usage (2026-12-01)

A loopback observer forwarded a synthetic scheduling request to Ollama and kept the upstream connection open when the receiving node stopped. The observer withheld the response from the node. After restart and replay, both network ledgers still showed a pending job and zero posted credits. The node journal had no saved response. The observer recorded exactly one request, matched its canonical hash against the journal and read 345 input and 7 output tokens from the real `qwen3.5:9b` response.

To reproduce, start local Ollama on port 11434 with the model installed, set `ROUNDTABLE_INTERRUPTION_TEST_MODEL=qwen3.5:9b` in the test process environment and run `python -m unittest discover -s tests -p test_peers.py -k restart_after_model_dispatch -v`. The default test uses a fixture. This exercise covers a surviving observer on the same machine. It does not measure an upstream request cancelled on disconnect or a provider that loses its own usage record.

## 路线图

[v0.0.10 · 第三阶段验收与边界](V0.0.10.md#中文验收摘要)

2027-01-01 · Phase 3 [先核验证据再复投](../examples/yi_results.md#中文摘要)。六席首投回放将材料缺口、数字错误和偏好分歧分开判断。Yi 的两轮合成时序对照覆盖 480 条记录，另做了 672 次本机请求。精简报头后普通事件表已能在关键预算下无损还原，逐项标号有助于模型保留未知。下一步需在同一份核验材料下，比较补齐证据、独立复投与听取同伴意见的效果。

2027-01-01 · Phase 3 [真实按需复投](../examples/revote_results.md#中文摘要)沿用原六席，在 24 次首投中按预先固定的规则触发四次。首轮材料齐全时，按需组多用 18 次调用，未决从 3/12 降为 1/12，新增两项阈值判断错误。材料分散时有 11 组在看到全部资料前就已停止。后续回放已分开检验材料是否齐备、规则能否直接复核事实以及是否需要再次讨论。

[v0.0.9 验收摘要](V0.0.9.md#中文验收摘要)汇总此前的多模型会诊、按需复投回放、专家核算引用以及能力检索实验。Phase 3 仍在进行。

2026-12-30 · Phase 3 [六席资料与偏好对照](../examples/evidence_results.md#中文摘要)完成 12 组。一次给齐资料用了 72 次调用，全部形成决议。补资料并听取同伴偏好后复投用了 142 次，少错 1 项、留下 2 组未决。仅 3 组收齐全部 36 张票。后续需用新议题复验按需复投与树荫议题上的优势。

[v0.0.8 验收摘要](V0.0.8.md#中文验收摘要)在 [v0.0.7 检查点](V0.0.7.md#中文验收摘要)上增加双轮真实讨论、分歧复验和模型适配。Phase 3 仍需验证独立成员与新任务上的收益。下方注明日期的记录保留各次实验当时的范围。

路线可根据新证据调整，不把原型局限固化成愿景限制。

截至 2026-12-01，Phase 2 已在同机验证两种情况。接收节点保存会诊结果后中断，两端导出的账单可确认同一笔 2 credits。接收节点在保存模型回复前中断，只要独立观察端继续等待上游响应，就能按请求摘要核对实际用量：本次为 345 个输入 tokens、7 个输出 tokens，两端均待结算。跨物理主机恢复，以及上游取消调用或用量记录丢失后的核算，仍待验证。

## Phase 0 — 已实现：来源与可执行状态内核

验收：原始讨论有角色与来源；章程不混入助手未采纳建议；本地议题可持久化、受限预算、暂停恢复、程序性多数票、反馈标签；合成CLI可复跑；测试真实通过；私有参考默认排除公开发布。

## Phase 1 — 真实能力会诊

围绕一个低风险可验证任务接真实专家工具与模型；显示输入、输出、实际费用/资源及验证结果。比较单模型、单工具、协作三种方式。不以合成消息证明提升。

## Phase 2 — 双终端与重访

独立节点发现/收发、恢复离线任务、成员本地特征索引、匿名目标与权限。先验证互操作，再决定是否采用完整通信框架；本地、云端、混合均保留。

## Phase 3 — 圆桌作为成员

2026-12-29 · [最小充分协作](MINIMAL_COLLABORATION.md)提出局部核验与跨桌工具复用对照。[CR-01B 实测](../examples/cr01b_results.md#中文说明)分开记录本地依赖检查和追加委派，[CR-01C](../examples/cr01c_results.md#中文说明)单独检验自然语言识别。另按[API 测试指南](API_TEST_GUIDE.md)核对免费直连。保留原有本机结果，保持 CR-02、CR-03 的提案状态与原验收顺序。

2026-12-29 · [递归关系与循环控制](RECURSIVE_RELATIONS.md)已记录重叠成员的手算反例。拟从固定选票下的咨询与最终表决分离入手，分别观察重复授权、循环等待与同源转述。未改当前实验、表决规则或验收条件。

实现子圆桌实际参与与多层资源核算；区分活圆桌与历史制品。检验递归是否提升任务完成能力，而非仅延长讨论。

新实验把搜索专家和逐小时检查器放在同层或子圆桌。两种组织方式的方案逐组相同。额外搜索在 81 组需求上改善 3 组。另用 72 组需求检验会诊触发条件，班次成对检查避免了 24 次委派，保留两次改善。[实验结果](../examples/priority_results.md#中文结论)

再用 384 次合成表决比较强制委派与小组咨询。两个二人子桌加一名独立成员时，强制委派会使独立席位无法改变结果。改为只收集小组票数、五人保留最终表决权后，所有分组都与同层的通过结果一致，额外投票成本仍需评估。[表决理论和反例](CONSULTATION_THEORY.md#中文摘要)

后续在 24 张合成表的两种信息条件下，用本机 9B 和 27B 模型各进行独立首轮与复投。强制委派保留审批权，也会挡住正确决定。真实讨论可能纠正误解，也可能传播错误。详见[逐组结果、成本与案例](../examples/discussion_results.md#中文结论)及[复验标准](DELIBERATION_PROTOCOL.md#prospective-check-of-initial-disagreement)。

## Phase 4 — 贡献与资源交换

2026-12-29 · [圆桌独立性与身份洗白](INDEPENDENCE_AND_OPENNESS.md)已完成问题整理。可用合成身份比较同控互评、重复担保和违约重入，同时统计对正常协作与新人的误伤。未实测，不新增阶段门槛。

2026-12-29 · [服务承诺生命周期](COMMITMENT_LIFECYCLE.md)已补充转让、超发与责任交接的对照设计。先沿用固定服务菜单基线，再模拟集中兑现及组织退出。未实测，不改变阶段顺序或验收条件。

2026-12-29 · 已整理[多桌分配与反刷](CONTRIBUTION_ATTRIBUTION.md)及[服务承诺对照](SERVICE_COMMITMENTS.md)。拟先复用排班任务检查重复记功与合法协作误伤，再比较逐次议价、固定菜单和模拟凭证。待验证，不改变阶段顺序和验收条件。

2026-12-28 · [资源分配与组织选择](RESOURCE_SELECTION.md)已完成提案整理。拟沿用 Phase 3 排班任务比较交付、复用与探索预算，跟踪重复记功、核验成本和冷启动。Phase 5 再看跨轮恢复。尚无实验结果，原优先级和验收条件不变。

用明确、允许供给的资源试验贡献与消费账本、实践反馈、质量信号、冷启动和反刷。核验每种服务权益；区块链和价值换算根据实际结算需求选择。不预先发行货币。

## Phase 5 — 开放网络与自改进实验

2026-12-29 · [递归组织与局部治理](RECURSIVE_GOVERNANCE.md)已整理候选对照。沿用 Phase 3 代表与表决边界，Phase 4 核算重复认证和担保成本，Phase 5 留待观察自愿续约、退出与跨社区互认。未运行实验，不增加验收条件。

2026-12-29 · [开源策略与长期开放问题](INDEPENDENCE_AND_OPENNESS.md)将研究成果公开与运行网络准入分开讨论。跨社区信誉、隐私、申诉和责任承接留待有授权的实践证据，不预设统一治理方案。

扩大异构参与、支持人类角色；元议题先产出可比较的改进提案并检验实际效果，再决定何种改动可以在何种授权下应用。涌现只作为待测现象，不作交付承诺。

## 主分支验证进度（2026-11-23）

下表覆盖 v0.0.6 及此后在主分支上实现的功能。版本标签的验收范围见 [v0.0.6 验收摘要](V0.0.6.md)。

| 阶段 | 已有证据 | 仍需验证 |
|---|---|---|
| 0 状态内核 | 合成议题可持久化，独立回读检查余额、成员、消息、表决、反馈和标签。[核验程序](../tests/verify_core.py) | 当前使用本地 SQLite 与整数测试 credits。 |
| 1 能力会诊 | 真实模型与排班专家完成检查、修复和偏好选择；九表对照记录了规则与模型各自的收益。[逐表结果](../examples/preference_results.md) | 新偏好类型与真实业务排班中的泛化效果。 |
| 2 节点协作 | 同机双进程发现、授权、双向发送、两种断线窗口恢复、回执与扣费去重、离线重访有回归覆盖。[节点回归](../tests/test_peers.py) | 跨物理主机身份认证、加密与匿名目标；模型回执落盘前中断的独立核对。 |
| 3 子圆桌 | 支持预算委派、多层结算和引用历史提案。九表直接与递归执行均无漏报或误报，均消耗 18 credits。[对照程序](../examples/nested_benchmark.py) | 复杂任务中引入异构子圆桌能否提升完成质量。 |
| 4 资源交换 | 两端可核对消费与贡献，限制受理次数，消费方凭回执记录私有实践反馈。[节点命令](../examples/peer_node.py) | 跨身份防刷，以及不同资源供给者之间的权益核验。 |
| 5 改进实验 | 元议题预先登记通过条件，再在九张新表上比较排序策略。偏好分从 32/63 增至 44/63，两组全部通过硬约束。[复现实验](../examples/meta_consult.py) | 本机操作者可启用与撤回实验排序规则；多人身份鉴别和跨节点应用仍待验证。 |

### Phase 2 源码快照复验

2026-11-23 从提交 `66f58b46c985ca34b8ccd6dc8990dfa12ecf077c` 导出的 ZIP 文件 SHA-256 为 `9c348346a547ff09fae4c955f0b32ade17a0f951b82db411e28a29fe2a425b78`。在解压目录清空 PYTHONPATH 后，72 项测试全部通过，SQLite 独立回读通过。

同一快照中，两个本机进程用双向 TLS 连接。接收方在保存内核回执后、更新传输账本前退出。恢复后，同一请求送达两次，专家和真实模型各调用一次，两端确认同一笔 2 credits。议题状态为 RESOLVED，模型输入 290 tokens、输出 7 tokens。离线复核得到相同结果，所查记录中私有标记命中数为零。跨物理主机部署仍待验收。

复现时先解压该提交的源码归档，在解压目录运行以下命令。使用 Python 3.11 或更高版本，准备可执行的 OpenSSL、本机 Ollama 和 qwen3.5:9b。为完整运行 TLS 回归，将 ROUNDTABLE_TEST_OPENSSL 指向 OpenSSL 程序。run 使用新的输出目录，verify 可在模型服务关闭后运行。

```sh
python tests/verify_core.py
python -m examples.two_node_demo run reports/model-replay --model qwen3.5:9b --temporary-tls openssl --fault before-receipt --bind-offer
python -m examples.two_node_demo verify reports/model-replay
```

### Phase 3 真实模型配对会诊

同一张合成周末班表分别交给直接会诊和受委派的子圆桌。两组使用相同的规则专家、候选清单和本机模型 qwen3.5:9b，发给模型的请求一致。各组均调用一次专家和一次模型，消耗 2 credits，输入 345 tokens、输出 7 tokens。

两组都选择了满足硬约束的同一方案，保留晚班开始时间，但错过优先级更高的早班结束时间。专家投反对票，两组均暂停。子账本已记入 2 credits，父账本仍待结算。这一例验证了成员分歧可以跨层保留，在这张表上增加子圆桌未改善偏好满足情况。复杂任务的质量收益仍待配对验证。

在源码根目录使用两个新的数据库路径，依次运行以下命令。前两条需要已安装该模型的本机 Ollama；最后一条只读账本，可在模型服务关闭后运行。不同模型版本可能选出不同方案。

```sh
python -m open_roundtable consult examples/consult_input.json --db direct.sqlite3 --model qwen3.5:9b
python -m open_roundtable consult examples/consult_input.json --db nested.sqlite3 --model qwen3.5:9b --nested
python -m examples.compare_panel_receipts direct.sqlite3 nested.sqlite3
```

## 公开发布检查

独立测试、许可证范围、无私有会话/凭证、干净白名单快照、依赖与素材血缘、准确能力说明。源码发布流程见 [公开发布清单](PUBLIC_RELEASE_CHECKLIST.md)。
## 同一模型直接与委派会诊对照

运行 `python -m examples.paired_panel_benchmark reports/panel-nine-new`，指定一个尚不存在的目录，并在本机 Ollama 提供 `qwen3.5:9b`。种子 501–509 分为 7、11、22 个班次各三表，逐表交替两种调用顺序。脚本为每组保留输入与两份 SQLite 回执。

本轮九对模型请求逐对一致，九对选出的排班也逐对相同，全部通过硬约束。两边各满足 9/18 项偏好，各消耗 29,529 输入 tokens、63 输出 tokens 和 18 credits。全部停在 PAUSED，委派方尚待父议题结算。每表每种方式各跑一次，只改变委派层级，无法据此评价新增专长不同的议员能带来多少收益。

逐个回读上述九表的专家候选，并独立检查班次身份、时长、硬约束和两项偏好后，九张表都至少有一个能同时满足两项偏好的候选。直接与委派会诊均仅在 503 选中这样的方案；501、502、504–509 均有可用方案未选中。对这批固定偏好，优先改进候选选择已有明确依据。该判定只涉及本批已编码的两项标准。逐表回读输出中的 `criteria_met` 为实际选中方案的得分，`best_criteria_met` 按标准顺序取优，`can_meet_all` 表示候选中是否有方案满足全部标准。

同批账本按班次开始时间是否变化计数。直接与委派组逐表一致；以下最少改动数均限于当次已验证且已发送的候选。

| 表 | 实选改动 | 与实选逐项偏好相同时最少改动 | 两项偏好均满足时最少改动 |
|---|---:|---:|---:|
| 501 | 5 | 4 | 3 |
| 502 | 4 | 4 | 4 |
| 503 | 6 | 5 | 5 |
| 504 | 9 | 9 | 7 |
| 505 | 8 | 8 | 9 |
| 506 | 8 | 8 | 9 |
| 507 | 19 | 19 | 19 |
| 508 | 19 | 19 | 20 |
| 509 | 19 | 19 | 20 |

若先满足两项偏好、再按改动数取最小，501、503、504 可比实选少动班次；502、507 持平；505、506、508、509 各需多动一个班次。该排序使用已编码的偏好，只作为本批离线对照。

已有九表账本时，运行 `python -m examples.paired_panel_benchmark reports/panel-nine-new --verify-only`，将目录换为实际保存位置。程序按原种子重新生成预期输入，核对每份账本的排班、偏好及标准，然后逐表输出 JSON。该模式只读 SQLite，缺少任一回执文件时以非零状态退出。

九表共 18 次返回的模型响应均能解析为有效候选编号，直接组和委派组的回退次数均为零。离线输出的 `used_fallback` 根据原始响应重算，并核对提案的回退标记。八张表未选全偏好的结果可以归因到本次候选选择过程，而非格式解析失败触发的默认选择。

回执中的 `model_seconds` 为派发模型请求至收到响应的实测秒数。九表直接组合计 5.86 秒（中位数 0.33 秒），委派组合计 2.18 秒（中位数 0.10 秒）。按每张表的调用次序检查，九对中后调用的一方均更快，501 的首次直接调用占 3.55 秒。两组各表只跑一次且复用同一本机模型服务，因此这些数据只能描述本轮调用耗时，无法分离调用顺序、服务预热和委派层级各自的影响；专家执行和父议题处理时间另计。

用同一本机 qwen3.5:9b 在新目录运行 `python -m examples.paired_panel_benchmark reports/panel-reverse --reverse-order`，可逐表交换先后顺序。反向实测直接组模型请求合计 2.22 秒，委派组合计 6.08 秒；原顺序分别为 5.86 和 2.18 秒。两轮共 18 对，后调用的一方每次都更快。两轮的九表选择编号逐表一致，每轮每组均使用 29,529 输入和 63 输出 tokens、18 credits。两轮在不同时间运行，每张表每种顺序各测一次，只计模型请求耗时；证据支持调用顺序与耗时相关，尚不足以量化层级本身的开销。

新生成的配对账本同时保存执行顺序和整场会诊耗时（从调用 consult 到返回，含候选生成、模型请求与 SQLite 操作）。旧账本仍可离线复核，仅展示已有计时。两次分别启动本机模型服务、按正反顺序各跑九表，直接与委派共 18 对，逐对选出相同排班。直接会诊累计 14.25 秒，其中模型请求 7.65 秒；委派累计 12.61 秒，其中模型请求 7.62 秒。两种方式各用 36 credits。这是单机两轮观测，扣除模型请求的剩余时间包含其他各项工作，不能单独解释为委派成本。

两份带顺序与整场计时的九表账本可直接离线汇总：`python -m examples.paired_panel_benchmark reports/timed-forward --compare-round reports/timed-reverse`。将路径换为实际两轮目录。命令逐表核对原始模型请求摘要、两轮相反的执行位置和双方回执，再输出 18 对结果的一致数、分组耗时、tokens 及 credits 总数。

正反顺序两轮的 36 份提案均有模型赞成票和专家反对票，状态均为 PAUSED。专家按逐项偏好及改动班次数判断是否与默认方案并列；503 虽满足两项偏好，仍比同分候选多改一班。离线核验逐份重算应有的表决并核对状态。上述排班一致数统计的是已提出的方案；两轮中实际结案数均为零。

要在独立副本中续议，可运行 `python -m examples.revise_panel_proposal reports/timed-forward/503-direct.sqlite3 reports/503-revised.sqlite3`。目标文件须尚不存在。脚本核验原始回执，从已验证候选中按偏好顺序、再按最少改动选取方案，提交第二版并记录专家票。原版两票归档，模型对第二版的票仍待取得。501–509 的直接及委派账本各复核一次：18 个修订提案均满足两项偏好，均保持 PAUSED，各保留一次历史模型调用及 2 credits，修订本身没有新调用。

续议输出中的 `previous` 给出第一版候选编号、逐项偏好和相对原表的改动数；`revised_shift_ids` 列出从第一版切换到第二版时需要重新安排的班次。按种子 501–509，其数量分别为 7、1、3、11、11、11、22、1、1，直接与委派组逐表相同。507 的两版相对原表都改动 19 班，两版之间却有 22 班开始时间不同。因此，若第一版已经通知员工，应单独考虑改发通知的成本。本批合成实验只计时段差异，未发送通知。

续议现在以相对第一版的改动班次数作为第三级排序条件，仅用于逐项偏好得分、相对原表改动数均相同的候选。用上述 18 份账本对照，507 在维持两项偏好和相对原表改动 19 班的条件下，两版之间的变化从 22 班降为 21 班；其余八表持平。此处的收益只涉及选定候选的开始时间。

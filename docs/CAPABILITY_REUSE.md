# 有限上下文下的能力发现与复用

[从排班脚本到领域工具](MINIMAL_COLLABORATION.md)讨论复用的适用边界和维护成本。[云端对照建议](API_TEST_GUIDE.md)与本地 CR-01 分组记录。

**Phase 3 update · 2026-12-29.** [CR-01 results and reproduction](../examples/cr01_results.md) follow the [fixed-member protocol](CR01_PROTOCOL.md). The [staffing comparison](ORGANIZATIONAL_ADAPTATION.md) is separate. CR-02 and CR-03 remain proposals.

2026-12-29 补充。[CR-01 实验](../examples/cr01_results.md#中文说明)固定成员和授权，对照现有规则筛选、全量说明、树形目录、词面排序、语义检索和关系扩展，单列直接委派。缩编另行验证。下文保留最初提案与当时状态。

### Evidence from the fixed-member experiment

Separate three events before attributing success to discovery. Did the permitted menu contain a complete plan? Did the chooser select a valid path? Did the executor deliver the requested output? In the [order check](../examples/cr01_results.md#position-sensitivity-results) the same 18 linked menus produced 18 verified workflows in one presentation and none after a swap. This isolates a failure in plan assembly even with the required services in view.

The [fallback breakdown](../examples/cr01_results.md#what-the-second-decision-changed) motivated [CR-01B](../examples/cr01b_results.md), a separate test with new rosters and controlled menus. Check scope, permission, coverage and the remaining budget before using a visible prerequisite. A missing prerequisite can mean either that a child has the authorized producer or that nobody can supply it. The [paired bound](CONSULTATION_THEORY.md#what-can-a-first-menu-establish) explains why those cases cannot always be distinguished locally.

[CR-01C](../examples/cr01c_results.md) tests a different division of work. Infer the requested output from the sentence, then let a tool check for an authorized plan. Keep the type prediction separate from the final score. A mistaken type can still produce an appropriate refusal by coincidence. A request for counts misread as a request for evidence can produce unrequested detail even when the service itself works correctly.

把“候选中有完整路径”“模型选对路径”“实际执行结果正确”分开统计，才能定位失败。百项目录中，同样 18 组候选只交换前两项，组合任务便从全部成功变为全部失败。[后续实测](../examples/cr01b_results.md#中文说明)将可见依赖与缺失授权分开，再[单独检验需求识别](../examples/cr01c_results.md#中文说明)。判断输出类型、核对授权和执行工具是三个可独立出错的步骤。复用前仍需检查适用范围、授权、执行副作用和剩余预算。

### 原始提案

2026-12-28 · 提案写作时尚无实现或测量结果。[路线图](ROADMAP.md) · [项目入口](../PROJECT_INDEX.md)

## 从何时会诊到何时复用

沿用[会诊研究](CONSULTATION_THEORY.md)对额外工作收益的追问。给定相同任务、模型和总预算，先查现成能力，能否减少委派和重复开发，同时保持最终完成率？现有节点目录只能说明谁发布了登记，不能证明谁能完成某项任务。

将需求、能力和实现分开记录。例如“离线汇总扫描发票”需要识别、金额校验和汇总。远端识别即使更准确也不满足离线约束。若已有本地识别和汇总，只缺校验，应明确报告缺口。多个实现可以服务同一能力，保留精度、许可和平台差异。

## CR-01 · 有界发现（Phase 3）

1. 模型只提交目标、输入、期望输出和硬约束。目录先按权限和适用范围过滤，再查别名、类型与历史案例。必要时扩展语义近邻、依赖和可组合关系。
2. 首轮试设最多三张候选摘要。按需展开选中项的参数、限制和验证依据。摘要、展开、重试和咨询都计入预算。找不到时可选择拒答或委派，检索命中不授予执行权。
3. 用同一批任务比较全量说明、树形目录、词面加语义检索、再加关系扩展四组。历史反馈单独开关，只用早于测试的记录。目录从百项开始，逐级扩至千、万、十万。超窗记为失败并单列原因。

分别报告前三项召回率、最终完成率、无解时误选率、上下文用量、推理与检索总成本、延迟。用固定预算比较后三组，另报全量基线实际用量。先在小样本上确定可接受的完成率损失，再锁定独立测试集。

## CR-02 · 复用证据（Phase 4）

[贡献与资源交换提案](RESOURCE_SELECTION.md)延伸到复用后的归因与回馈。区分工具命中、实际使用与可核净节省，跟踪同一成果在多层委派中的重复记功。

开发前依次检查直接复用、组合、扩展和新增。记录候选版本、淘汰原因与缺失条件。内容核验方可提供“来源版本、两端片段范围、关系类型、核验状态”。缺少证据时仍可独立评估。文本相似仅用于召回，是否可替换由输入输出、约束和行为用例判断。

以同模板但权限不同、异名同功能、仅部分覆盖、必要备用实现作为反例。按人工预标的可复用任务统计重复新建率，另报错误替换次数及核验成本。不可把保留备用实现算作浪费。

## CR-03 · 经验固化（Phase 5）

[组织层面的延伸](ORGANIZATIONAL_ADAPTATION.md)将 CR-01 至 CR-03 用于比较活跃子桌、固化流程与按需复苏。能力可以沿用，席位与授权须单独核实。

对反复成功的调用序列提出组合建议，写明适用条件、失败例、版本与回退路径。先用留出任务比较原流程与候选流程，再由授权者决定是否采用。固定底层模型，比较有无历史积累时的净节省，计入整理、验证、维护和失败恢复成本。若收益只来自反复命中旧题，不能推断组织能力提高。

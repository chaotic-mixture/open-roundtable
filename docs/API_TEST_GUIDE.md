# API experiments and spending controls

## Fixed six-member comparison

The [prospective review study](REVOTE_PROTOCOL.md#commands) uses the same seats with a new schedule. Run `python -I -B examples/revote_verify.py` for an offline check. A paid run requires its own registration, explicit authorization and an unused folder. The ceiling is 360 external and 72 local model requests with no extra format probes. Each decision to review is saved before dispatch. Both review paths use fresh requests if both are active. The local calculation member never sends a message to an API on its own.

Use `python -m examples.revote_run --progress reports/new-review --registration reports/new-registration.json` to inspect the private journal without dispatching anything. A reservation may be present while a call is in flight. Never start a second writer. After a stop, retain failed receipts, inspect the reason and resume only unreserved work. If the final attempt has no receipt, this experiment refuses to resend it. An internal credit records a message, while the provider may charge even without a usable response.

新一批[按需复投实验](REVOTE_PROTOCOL.md#中文方案)需要重新登记。离线复核不调用模型。运行时出现预留位置可能表示请求仍在处理。中断后保留所有失败记录，无法确认是否已经派发的位置不重发。实际扣费须另核服务方账单。

Start with `python -m examples.phase3_report`. It needs no credentials or model server. The public [configuration example](CIVIC_PROTOCOL.md#operational-notes-and-reproduction) uses an inert hostname. The live panel accepts only the pinned original relay host and one matching settings section. The original local section name still works. Replacing the host, provider, model or a missing seat changes the experiment. A new checkout can reproduce the analysis offline. An exact live rerun requires independent access to the original routes, provider limits and local weights.

公开示例的地址为占位符。原有本机配置仍可使用。离线复算不需要密钥，也不会访问任何模型。重新采样须具备原路由的使用权限，并单独核对服务方限额和费用。

The [source follow-up](EVIDENCE_PROTOCOL.md#reproduce) uses the same six routes with a separate format exercise. A full live run can issue 360 external and 72 local inferences, plus five external and one local format probes. The new preference exchange includes only an anonymous vote and a priority code. A separate [arithmetic test](ARITHMETIC_ADVICE_PROTOCOL.md) uses loopback Ollama only. The report commands work from public rows and never require credentials.

Use `python -m examples.evidence_report --bundle reports/evidence.zip` for offline verification. In the [completed study](../examples/evidence_results.md#recorded-work-and-recovery), 81 of 424 attempts reported more than the requested 512 output tokens. Seven attempts lacked usage. Set provider spending limits separately. If a live study pauses, `python -m examples.evidence_report --progress reports/evidence-new` checks the saved sequence without dispatching a request. Use the actual private journal directory. A saved failure stays in the sample. A reservation without a receipt blocks resumption.

The [Phase 3 protocol](CIVIC_PROTOCOL.md) compares stopping after a first vote, a private revote and a revote after peer testimony. Run `python -m examples.civic_report --out reports/civic-offline` for offline tables and an English/Chinese interactive viewer. The [live commands and billing boundary](CIVIC_PROTOCOL.md#operational-notes-and-reproduction) are separate from CR-01 and the original transit pilot.

本研究默认只打印设计。带付费开关的主批次复用公交预试中交齐两轮有效票的四条中转、DeepSeek 直连和本机 Qwen。复投没有换钥或改模。原有 CR-01 研究的配置规则和历史记录保持不变。

## Two-round API discussion

Run `python -m examples.api_discussion reports/fresh` with local Ollama serving qwen3.5:4b. Choose a new output directory each time. Add `--live-free` for the BigModel free route and anonymous OpenRouter directory checks. Add `--deepseek` separately to authorize up to two paid Flash requests under the configured off-peak limits. Both flags can be combined. Each remote route reads the external local TOML described below.

The fixed seven-credit question is hypothetical. The SQLite discussion allocates two message credits per seat. Members first choose a vote and a predefined reason independently. Only valid first-round participants hear the other anonymous choices and vote again. Each metered reply costs one internal credit even for an invalid ballot. Inspect events.jsonl and result.json for failures, participant counts and usage. The kernel can close before all final ballots become ratification votes. Provider billing must be checked separately.

本例仅发送固定合成题和匿名选项。默认本地运行，两个云端开关分别授权。讨论记录保存在新目录，禁止覆盖重跑。中转目录查询不代表推理成功。

2026-12-29 · [CR-01 后续实验](CR01B_PROTOCOL.md)加入独立的本机与智谱免费直连预试。[实测报告](../examples/cr01b_results.md)将不完整预试与正式批次分列。其他平台仍为候选。该实验衔接[最小充分协作](MINIMAL_COLLABORATION.md)，保留 [CR-01 本地协议](CR01_PROTOCOL.md)和[原报告](../examples/cr01_results.md)。

## Read-only checks for relay services

Use `python -m examples.cr01_relay --configured` to check local settings offline. The output shows missing fields and policy flags. It omits account details, addresses, model names and keys. A completed form still needs separate review of the route, region, data handling, upstream model, price and fallback controls.

Use `python -m examples.cr01_relay --catalog` to check the exact public OpenRouter listing and its endpoints. This command reads no local credentials. It makes two anonymous GET requests to the [models directory](https://openrouter.ai/docs/api/api-reference/models/list-all-models-and-their-properties) and the [model endpoint list](https://openrouter.ai/docs/api/api-reference/endpoints/list-all-endpoints-for-a-model). Neither command can submit a prompt. A listed zero price does not establish availability, account permission or billing. A missing price stays unknown.

2026-12-29 实查智谱预试共四次 HTTP 提交，一次有用量回执，三次返回 429。其中两次为[模型繁忙 1305](https://docs.bigmodel.cn/cn/api/api-code)，一次未保存细分类别，已停止。没有按已返回的一题推断整组效果。指定的 OpenRouter 免费型号未列入当日目录，端点清单返回 404。未启用任何中转推理或付费回退。

## 本地密钥配置与费用控制

**接入范围。** 原 CR-01 运行器继续只用本机服务。新增的 [CR-01B 运行器](../examples/cr01b_run.py)只有显式选择 `--live bigmodel` 才允许使用智谱免费接口。本机推理、离线复算和账本重放均不需要云端密钥。付费模型、中转推理、改模和跨平台回退都未启用。下方的空闲窗口和其他平台条件是未来接入约束。

运行 `python -m examples.cr01b_transport` 只查看脱敏的配置状态。加 `--price` 会匿名读取[智谱官方价目表](https://docs.bigmodel.cn/cn/guide/start/pricing)，检查 GLM-4.7-Flash 的单独条目。公开零价和账户结算分列，前者不能证明后者。运行 `python -m examples.cr01b_usage reports/my-glm` 可核对一次本地批次中已返回、被拒绝和用量不明的请求。

正式派发只允许固定的公开合成消息，文案、顺序和请求参数均受完整集合摘要约束。直连[官方模型标准接口](https://docs.bigmodel.cn/cn/guide/models/free/glm-4.7-flash)，不使用代理、重定向、工具或自动重试。响应只保留受校验的卡片选择、状态和用量。遇到 [HTTP 429](https://docs.bigmodel.cn/cn/api/api-code) 停止。已确认的速率限制或服务繁忙可按[预试期间的修订](CR01B_PROTOCOL.md#transport-amendment-during-the-pilot-before-either-main-cohort)冷却后显式恢复。缺少回执、超时、权限不足、欠费与额度耗尽均不能按普通断点续跑。

### 填写与保管

A new Windows checkout can use this minimum configuration for the optional direct pilot. Keep the file in `%LOCALAPPDATA%\OpenRoundtable\api-keys.local.toml`, outside the repository. A blank key disables inference. If the file already exists, keep its other providers and restrictions intact. The public catalog check and all offline reports work without this file.

```toml
[policy]
skip_empty_keys = true
allow_paid_fallback = false
allow_unlisted_models = false
allow_cross_provider_fallback = false

[providers.bigmodel]
model = "glm-4.7-flash"
free_only = true
api_key = ""
```

1. 在项目外用本机文本编辑器打开 `api-keys.local.toml`。现有 Windows 配置可从资源管理器地址栏进入 `%LOCALAPPDATA%\OpenRoundtable`。该目录属于当前用户，不随仓库分发。文件为明文，只允许当前用户访问，避免同步、共享或复制到工作区。
2. 在下表对应的 `[providers.平台名]` 段只填写 `api_key` 双引号内的值。保留模型标识、地域和限制。未使用的平台保持空串。每个平台只用它自己签发的密钥，不要把直连密钥交给中转。保存为 UTF-8。
3. 保持 `[policy]` 下 `skip_empty_keys` 为真，`allow_paid_fallback`、`allow_unlisted_models`、`allow_cross_provider_fallback` 均为假。空值、模型不符或路由不明时跳过。配置没有总金额硬上限，开始前另核对平台侧的项目限额、剩余额度、自动充值和到期时间。
4. 禁止把配置原文、密钥片段、认证请求头、账户截图或含凭证的异常写进仓库、聊天、笔记、报告或日志。发生暴露时先在签发平台撤销旧密钥，检查用量和账单，再将替换值仅写入本机文件。仅覆盖本地值不能撤销旧密钥。

### 发出请求前的检查顺序

|配置段|模型|允许条件与停止条件|
|---|---|---|
|`providers.bigmodel`|`glm-4.7-flash`|仅免费。使用模型标准 API，核对免费资格与并发。没有免费权限、出现计费提示或额度耗尽就停，不换其他 GLM 版本。|
|`providers.siliconflow`|`Qwen/Qwen3-8B`|仅免费。确认精确模型名与当期零价，遵守账户请求和 token 速率上限。不能用付费版本或赠金抵扣替代免费。|
|`providers.openrouter`|`qwen/qwen3-8b:free`|仅免费。保留 `:free`，核对账户限额、免费端点和路由，禁用收费附加功能与付费回退。免费端点不可用就停。|
|`providers.deepseek`|`deepseek-flash`|仅直连空闲档，仍需付费。时间、价格和授权预算均须通过下方检查。|
|`providers.dashscope`|`qwen-flash`|按付费处理。仅北京地域与对应接入点。普通请求不能套用文件批量折扣。固定快照需另行明确列入允许范围。|
|`providers.aihubmix`|`qwen-flash`|按付费处理。检查币种、模型映射、倍率和额度，关闭自动改模、回退及额外收费工具。不能默认为百炼直连价格。|
|其他中转（`relays`）|由本机配置指定|未启用、接入点或模型为空时跳过。控制台地址不能代替 API 接入点。须逐项核实服务地区、可用模型、计费倍率、免费条件、上游与数据留存，再单独决定是否接入。多把密钥不代表多个独立额度，不轮换绕过限流。|

**免费组**的三个 `free_only` 均应为真。核对输入、输出、推理和附加服务的实际费率。免费试用余额、赠金和缓存命中均不等于模型永久免费。无法确认零费用时不发送。遇到 429 先暂停，区分速率限制和配额耗尽。只有在恢复、重试有上限且重新通过全部条件时才可重试。超时未返回时先查用量，避免重复扣费。

### DeepSeek 空闲窗口

保持 `off_peak_only` 为真，时区 `Asia/Shanghai`，`on_unknown_time_or_price` 为 `skip`。按[官方定价](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)和现有本机配置，采用以下较保守的窗口。起点包含，终点不含。

|北京时间|允许考虑发送|暂停|
|---|---|---|
|周一至周五，含落在工作日的法定节假日|00:00–09:00、12:00–14:00、18:00–次日 00:00|09:00–12:00、14:00–18:00|
|周六、周日|全天|价格不符或不能确认时暂停|

官方对法定节假日另有优惠，本地配置不放宽工作日窗口。09:00 和 14:00 停止发送，12:00 和 18:00 重新检查。每次实际派发、排队出队、子桌补救及重试均重新核时。临近高峰且不能确认计费时点时延期，不能凭任务开始时间放行整批。

按未命中缓存的输入和实际输出估算，`max_input_cny_per_million` 为 1，`max_output_cny_per_million` 为 4。单位均为人民币元每百万 tokens。任一超限、模型变更、时间或费率不明均跳过。单价上限不限制调用总量。预先核定整批最高费用，含补救与重试，余额不足时停止。该优惠及窗口不可自行套用到中转。

## 官方入口与预算

人民币每百万 tokens，按输入 / 输出列示。价格、模型别名、免费资格与限速可能调整，开跑前按目标地域、账号及模型页复核。

|提供方与密钥入口|模型与用途|公开口径和限制|
|---|---|---|
|[阿里云百炼 · 北京](https://bailian.console.aliyun.com/cn-beijing/model/settings/api-key)|qwen-flash，常规低成本对照。可用时另记固定快照 qwen-flash-2025-07-28|[短输入档](https://help.aliyun.com/zh/model-studio/qwen-flash) 0.15 / 1.5，Batch File 0.075 / 0.75。批量另组。[地域、密钥与接入点](https://help.aliyun.com/zh/model-studio/get-api-key)须匹配。|
|[智谱 BigModel](https://bigmodel.cn/usercenter/proj-mgmt/apikeys)|glm-4.7-flash，异构模型对照|[发布记录](https://docs.bigmodel.cn/cn/update/new-releases)列为免费模型。核对当前权限与并发，选择[模型标准 API](https://docs.bigmodel.cn/cn/guide/start/quick-start)，套餐密钥不通用。|
|[硅基流动](https://cloud.siliconflow.cn/account/ak)|Qwen/Qwen3-8B，弱模型与接口兼容性候选|[旧教程](https://docs.siliconflow.cn/docs/usercases/use-siliconcloud-in-minbricks)提及免费，不能据此假定当前免费。[控制台模型列表](https://cloud.siliconflow.cn/open/models?types=chat)核价，[快速开始](https://docs.siliconflow.cn/docs/userguide/quickstart)与[限速](https://docs.siliconflow.cn/docs/userguide/faqs/rate-limit-and-upgradation)。|
|[DeepSeek](https://platform.deepseek.com/api_keys)|deepseek-flash，跨模型参考|[官方价格](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)未命中缓存时空闲 1 / 4，高峰 2 / 8。北京时间非中国法定节假日周一至周五 9–12、14–18 点为高峰。默认思考，按[官方文档](https://api-docs.deepseek.com/zh-cn/)核对实际配置。|

假设每次 1,000 输入、64 输出，1 万次无缓存、无额外思考与重试的理论费用分别为百炼常规 2.46 元、文件批量 1.23 元、DeepSeek 空闲 12.56 元、高峰 25.12 元。调用数不等于任务数。实际预算另计失败、补救、思考与向量消耗。免费候选不预估可持续吞吐。

## 聚合中转候选（2026-12-29，未实测）

- [OpenRouter 创建密钥](https://openrouter.ai/settings/keys)。2026-12-29 核对 [qwen/qwen3-8b:free](https://openrouter.ai/qwen/qwen3-8b:free) 页面和[模型目录](https://openrouter.ai/api/v1/models)，未找到该精确型号的可用免费端点，未发起推理。将来需重新核对[账户限制](https://openrouter.ai/docs/api/reference/limits)和[上游路由、数据收集及回退设置](https://openrouter.ai/docs/guides/routing/provider-selection)。没有可用免费端点时记不可用，不静默切换付费模型。
- [AIHubMix 控制台](https://aihubmix.com/)的 API 密钥菜单可按[官方说明](https://docs.aihubmix.com/cn/console/api-keys)限制模型与额度。[Qwen Flash](https://aihubmix.com/model/qwen-flash) 在输入不超过 128K 时，输入与输出每百万 tokens 分别为 0.0205 和 0.2055 美元。按上文的一万次假设，纯文本约 0.33652 美元。与直连 2.46 元相比，实际每美元综合支出低于约 7.31 元才更便宜，未计固定费用。文件批量是另一档服务。

对照时记录实际模型版本、上游、回退、汇率、充值费用和失败消耗。无法确认上游时只报告平台表现。多个中转地址可能指向同一模型和服务商，不据此断言独立。两家均未验证账户级日志留存或删除条件，只考虑公开合成样例。优先使用独立限额密钥。

## 分组与记录

1. 保留本地 Qwen3.5 4B、MiniLM 和确定性规则路径。现有本地运行器使用回环服务，获取密钥不会启用云端。云端另建结果组，不补填中断的 9B 记录，不改变本地报告。
2. 每家先用原协议独立的五类预试，核对模型 ID、版本、权限、上下文、温度 0、关闭思考、64 输出 tokens 上限与 12,288 字节请求限制。无法匹配时标注差异、分组报告。不把超时、限流或空答算成正确拒绝。
3. 只考虑获准外发的合成请求与公开服务卡。排班明细、答案、私有目录、凭证与执行留在本地。先固定目录顺序、模型角色、检索路径和补救预算，单独换选择模型。后续再比较异构协作。批量仅用于预先确定且互不依赖的请求，不替代实时延迟测量。
4. 记录正确交付、无解误选、未完成、补救次数、延迟分布、实际计费 tokens 和费用。按正确交付数除以实付金额估算每元交付数，零付费组单报吞吐及限流。模拟 credits 与人民币分别列示。
5. 实测前按[本地密钥配置与费用控制](#本地密钥配置与费用控制)逐项核对。记录模型、计费档、时间、用量与停止原因，不记录账户或凭证。任何从免费转付费、切换平台或扩大预算的操作均需另行授权。

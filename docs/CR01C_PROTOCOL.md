# CR-01C · Who should identify the requested output?

2026-12-29 · Phase 3 · [Preceding comparison](CR01B_PROTOCOL.md) · Local inference only

## Decision before measurement

CR-01B gives the tool an explicit output field. An exploratory word match confused a request for totals with a request for individual incidents. Test the missing step with a separate local cohort. All routes start from the English sentence. Each then uses the same authorized, typed planner. The planner can check a wider menu after a miss. The model cannot choose services, inspect shifts or decide whether a service is available.

* **Words** uses the original CR-01 tree vocabulary and cosine overlap of token sets. Ties follow the original branch order. Map its "other" branch to wages. This route has no clarification option.
* **Model** makes one independent, stateless Qwen3.5 4B call per request, including repeated sentences. Return a single code for incident details, totals, a publication verdict, wages or clarification. Ask for clarification for ambiguous or multiple outputs. Charge the call even if the reply is unusable. An invalid choice stops the request without a correct outcome.
* **Gate** is an offline projection from these exact decisions. Use Words if exactly one branch has a positive overlap and no exclusion word is present. Otherwise ask the model after paying for the word check. The exclusion cues are no, not, without, omit, instead, except, skip, avoid and the contraction ending in n't. Never look at the answer, menu, tool output or confidence to choose the route.

Use the previous six rosters, four providers, rule scopes, authorization, two-level menus and seven credits per request. Reserve two for the child. One word check, model response, menu lookup, contract check or executed component costs one. Lookup and check both menus if needed. Never execute part of a plan when the rest is unaffordable. In particular, the gate can have only one credit left after requesting help from both the model and the child. Record this as blocked by budget. Projected calls and credits are separate from observed work. No monetary API spending or exported requests.

## Two separate samples

1. **Repeat** all 72 CR-01B requests, paired by request and order. There are only nine distinct sentences. Keep the CR-01B controls and totals unchanged.
2. **Challenge** adds 30 distinct new sentences. Each of the six rosters gets one request for each of the five outputs. Wording includes exclusions, indirect requests, under-specification and incompatible output requirements. Give odd rosters complete first menus, even rosters a first-day-only menu. The wider menu supplies the full week in both cases. Keep the independent reference paths and input-based answer checks. Pay rates remain inaccessible. Clarification must occur before any tool execution. Differences between those two menu groups may also reflect the wording, scope and roster.

For each sample report exact intent, successful deliveries among answerable tasks, correct declines where no authorized path exists, correct clarification, erroneous executions, unrequested detail, shortfalls in budget and combined success. Score a decline by the final action and separately report whether the requested type was recognized. A malformed reply or a budget stop earns no success. Counts of unrequested detail refer to local use of the findings service as the final output, including on an empty roster result. No data leaves the machine. Log actual chooser calls, input and generated tokens, cache, latency, work and credits with SQLite replay. Keep the gate projection separate. Recommend the gate as a general substitute only if in **both** samples it matches or improves every success count, adds no wrong execution or unrequested detail and reduces model calls without charging more credits than Model.

These are hand-written, deliberately difficult probes selected after CR-01B exploration. There is no blinded population sample, model training or independent organization. This protocol is separate from CR-01B and does not change its original policies, budgets or model choices.

## 中文说明

将“理解用户要求哪种输出”和“在许可目录中选择并执行工具”拆开。在同一批 72 个请求之外，加入 30 句新的自然语言需求。分别运行词面识别和本机模型识别，再用同一批回执离线推算按需调用。每题仍只有七个测试 credits。识别、检查和执行都计费，超支就停。要求澄清、正确拒绝、误执行和多余明细分别计数。新请求由人工编写，不能代表真实业务发生率。

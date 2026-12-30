# CR-01C · Let the model identify the output and the tools plan the work

[Protocol](../docs/CR01C_PROTOCOL.md) · [Previous comparison](cr01b_results.md) · [Reproduction](#reproduction) · [中文说明](#中文说明)

## Five measured routes on the same 72 requests

**Use an explicit output field when one is available. When the request comes in words, a single model call to identify the output worked better here than asking the same model to choose and order services.** The planner could then check eligibility, look up a missing component and execute the authorized path. The two experiments used the same Qwen3.5 4B weights and CPU engine, with separate calls. They were run sequentially. The planning and recognition prompts differ.

| Route | Delivered | Correct refusal | Wrong execution | Chats | Input | Generated | Credits | Online s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Automatic choice | 8/36 | 12/36 | 20 | 126 | 60,066 | 1,264 | 284 | 535.136 |
| Selective repair | 16/36 | 12/36 | 20 | 106 | 49,364 | 1,076 | 298 | 436.727 |
| Declared output | 36/36 | 36/36 | 0 | 0 | 0 | 0 | 300 | 0.004 |
| Words → planner | 32/36 | 36/36 | 4 | 0 | 0 | 0 | 372 | 0.008 |
| Model → planner | 36/36 | 36/36 | 0 | 72 | 10,732 | 988 | 372 | 137.973 |

**Where the call helped.** Model improved four decisions over Words and lost none. All four involved the same counting sentence, “For each rule, send the weekly incident count, even if zero. Omit the list.” The word classifier selected an incident list in all four presentations. On the other 68 requests it already produced the right action. That amounts to 18 calls per additional correct outcome here. These four wins reflect one wording, so this ratio has limited predictive value.

The seven-credit schedule prices a word check and a model response equally. Their compute time differs. Sending only the sentence to the model used 54 fewer calls and 49,610 fewer tokens than Automatic. It consumed 88 more test credits because the planner checked both menus when needed and finished more workflows. With the output supplied directly the same tool actions cost 72 fewer credits.

**What went wrong with the gate.** On the repeated requests the projected gate identified every output, used 44 model replies and cost 400 credits. It delivered 28/36 and refused 36/36. All eight lost deliveries were Wider tasks for rosters 1, 2, 5 and 6 in both orders. Paying for both forms of identification left one credit for a two-step plan. This is the [budget boundary](../docs/CONSULTATION_THEORY.md#what-can-a-first-menu-establish) in action.

## Thirty new sentences

**The perfect result did not carry over.** The model improved nine requests and lost four against Words. It lowered erroneous executions from 14 to four, and no longer generated unrequested incident details. The five additional correct outcomes took 30 calls. These observations include only six requests per output type.

| Route | Correct type | Delivered | Correct refusal | Correct clarification | Overall | Wrong execution | Excess detail | Chats | Credits | Online s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Words | 15/30 | 9/18 | 6/6 | 0/6 | 15/30 | 14 | 9 | 0 | 154 | 0.004 |
| Model | 20/30 | 12/18 | 5/6 | 3/6 | 20/30 | 4 | 0 | 30 | 117 | 65.309 |
| Gate, projected | 20/30 | 10/18 | 5/6 | 3/6 | 18/30 | 4 | 0 | 22 | 135 | — |

| Desired outcome | Words correct | Model correct | Model wins / losses | Practical reading |
| --- | ---: | ---: | ---: | --- |
| Incident details | 3/6 | 2/6 | 1 / 2 | Both approaches confused evidence with counts. Confirm the output before generating detailed records. |
| Counts | 2/6 | 4/6 | 3 / 1 | The model helped when a sentence mentioned the evidence to exclude. It sometimes requested clarification unnecessarily. |
| Release verdict | 4/6 | 6/6 | 2 / 0 | The model recognized indirect requests to publish. A two-step plan still needs two credits. |
| Unavailable pay calculation | 6/6 | 5/6 | 0 / 1 | The word branch was enough on these pay requests. The model once failed to supply a single valid code. |
| Clarification needed | 0/6 | 3/6 | 3 / 0 | Asking a follow-up helped on vague and mixed requests, with three remaining failures. |

For example, **new-3-3** asked whether the entire rota should go live. Words selected incident details and Model returned the correct verdict. **new-3-1** asked for both shift identifiers in each conflict pair. Words delivered the details and Model selected counts. The full set of wins for Model is new-1-1, new-1-2, new-2-5, new-3-2, new-3-3, new-3-5, new-4-3, new-5-2 and new-5-5. Its losses are new-3-1, new-4-1, new-5-4 and new-6-2.

**Lower credits partly reflect work left undone.** Model asked for clarification seven times, four of them on answerable requests. Two further responses failed the one-code requirement. As a result it made 32 menu lookups against 48 for Words, with an equal number of contract checks, and executed 23 components against 28. These differences explain the 37-credit saving. The cost of obtaining and processing a human reply remains unmeasured. Actual model usage was 4,353 input and 417 generated tokens. Median and p95 call times were 2.146 and 2.417 seconds here, against 1.895 and 2.140 seconds on the repeated requests.

**The gate failed both predeclared checks.** It would save 28 model calls on the repeat sample and eight on the challenge. It would lose eight and two deliveries and consume 28 and 18 more credits respectively. In the challenge, its two budget stops were new-2-3 and new-4-3. The gate and Model tied on total intent accuracy, while disagreeing on which detail requests they recognized. A decision to pay for a preliminary check should reserve enough budget for execution.

## Resource reconciliation

The [usage export](cr01c_usage.json) separates the measured Words and Model routes from Gate. The two measured routes cover 204 trials across the two samples. They consumed 1,015 test credits. The 102 live model calls reported 15,085 input tokens, 1,405 generated tokens, zero cached tokens and 203.277 seconds of model time. The first-to-last span was 1,489.128 seconds including memory waits and a clean resume after 68 receipts. All 102 calls have exactly one saved response each. No API was used for this study.

| Local 4B accounting | Confirmed calls | Input | Generated | Test credits | Model seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| CR-01B complete main cohort | 232 | 109,430 | 2,340 | 882 | 971.844 |
| CR-01C measured routes | 102 | 15,085 | 1,405 | 1,015 | 203.277 |
| **Two complete experiments** | **334** | **124,515** | **3,745** | **1,897** | **1,175.121** |
| Two CR-01B pilots | 10 | 5,620 | 112 | 30 | 48.935 |
| Interrupted CR-01B main cohort | 186 | 87,758 | 1,876 | 706 | 794.169 |
| **All confirmed local work** | **530** | **217,893** | **5,733** | **2,633** | **2,018.225** |

The interrupted local run also has one reservation with no known outcome. The [separate direct API pilot](cr01b_results.md#separate-pilots-and-interruptions) has one returned call and three HTTP rejections without usage receipts. Neither the interrupted run nor the pilots contribute to the comparison. No projected work enters these totals.

## What the model can see

A requester has a natural-language question, a rule scope and two authorized menus. In CR-01B the most reliable tool control received the required output type directly. This study removes that advantage from both contenders. Only a short instruction and the English sentence reach the model. The planner receives the predicted type and the current authorized menu. It can ask a child to check a wider menu. The model sees no shifts, labels, rule codes, service names, permissions, service order or menu sizes.

* **Words** runs the original CR-01 tree classifier. It compares sets of words, resolving ties in the original branch order. It cannot ask a clarifying question.
* **Model** makes one fresh local Qwen3.5 4B call per request. It predicts incident details, counts, a release verdict, pay or a need to clarify. It cannot choose a service or change permissions. Missing or malformed output fails the request.
* **Gate** uses the word check first. It uses the recorded model reply for an exclusion, more than one matching branch or no matching branch. This is a projection with no additional live calls, ledger entries or timing claim.

The executor checks full-week coverage, permitted providers, scope and dependencies. The independent occupancy scorer and reference paths from [CR-01B](cr01b_results.md#what-changed) determine delivery. A request for several outputs must elicit clarification under this test's single-output interface. A pay request is clear but the rates are unavailable. A correct refusal can coincide with an incorrect guess about the output. The strict score requires both the intended output and the right action.

## Samples and cost

There are two samples. The first contains the same 72 requests as CR-01B, including both orders of the cards. It contains only nine distinct sentences. The second contains [30 new sentences](cr01c_intent.py) across the six rosters, with six examples per requested output. The examples deliberately include exclusions, ambiguity and combined requests. The wording and menus vary together in the challenge. These are exploratory probes from a small, hand-written English set. They cannot estimate real production rates.

Each measured route has seven test credits per request. Identifying the output costs one. Each menu search and its check cost two together. Each executed component costs one. The charge for the wider lookup is recorded on a child table, then reconciled at the parent. The gate pays separately for each kind of identification. If it uses both and consults the child, it has only one credit left. A two-step plan must stop there. No incomplete workflow is executed to fit the budget.

An erroneous execution means an actual tool call produced the wrong result for the task. Unrequested detail means a findings report was generated for a request for something else. It counts even when the report happens to be empty. The shifts and findings remained local. A non-answer, clarification or budget stop never counts as an erroneous execution. It counts as correct only when it meets the declared outcome.

## Acceptance on 2026-12-29

An isolated source copy used Python 3.11 and OpenSSL on Windows. All 314 tests passed. The SQLite demo passed integrity and foreign-key checks. A repeat invocation refused to overwrite the existing database and left its digest unchanged. The loopback registration demo discovered the published node, removed it after withdrawal and found it again after republication. No remote node or real customer data participated.

The offline commands reproduced both tables and the two failed policy criteria without a model or API key. Separate private replay reconciled all 216 rows in the completed CR-01B comparison, its five pilot rows and the 204 measured plus 102 projected rows in CR-01C. The bilingual HTML was checked in a local browser and the filter logic exercised across 280 combinations of view, comparison, language, scope and order. The experiments do not establish that one provider is independent of another, that a paid service would work the same way or that a staffing change would help.

## Reproduction

All commands below run from the repository root with Python 3.11 or newer. The [normalized decisions](cr01c_local.csv) and [usage summary](cr01c_usage.json) suffice for offline verification. The local report repeats every tool execution and recomputes the matched scores. The cross-experiment view checks both file digests and the engine identity. The live journals remain private.

```console
python -m examples.cr01c_report --table
python -m examples.cr01c_report --sample challenge --by expected --table
python -m examples.cr01c_report --sample repeat --by condition --table
python -m examples.cr01_followup_view --compare automatic
python -m examples.cr01_followup_view --compare words --by condition
python -m examples.cr01_followup_view --criteria
python -m examples.cr01_followup_view reports/followup.html
python -m unittest discover -s tests -p "test_cr01c*.py"
```

Open the HTML file locally. It contains all the data it uses and requires no running server. Select **Five measured routes** to compare the common requests. Choose **Same replies** to inspect counterfactual repairs. Use `--language zh` to start in Chinese. Choose a fresh path for every export.

For the full local checks, use a clean checkout with OpenSSL on the executable search path. Substitute the path to a trusted copy if needed.

```powershell
$env:ROUNDTABLE_TEST_OPENSSL = (Get-Command openssl).Source
python tests/verify_core.py
python -m examples.registration_demo --openssl $env:ROUNDTABLE_TEST_OPENSSL
```

### New local measurements

Use a trusted installation of Ollama with the exact local model already installed. The default live route is loopback. The optional CPU settings below reproduce the measured engine mode. Choose one route and a new output directory. A change in engine, task or prompt requires an independent batch. This runner has no cloud option.

```console
python -m examples.cr01c_run reports/my-intent --live-local
python -m examples.cr01c_run reports/my-intent --verify-only
python -m examples.cr01c_report reports/my-intent/metrics.csv --table
```

For the measured Windows CPU mode, use the [same server, model store and compatible backend](cr01b_results.md#local-run).

```powershell
$lib = Join-Path (Split-Path (Get-Command ollama).Source) 'lib\ollama'
$engine = @('--cpu-only', '--llama-server', (Join-Path $lib 'llama-server.exe'),
            '--models', $env:OLLAMA_MODELS, '--backend', (Join-Path $lib 'ggml-cpu-haswell.dll'))
python -m examples.cr01c_run reports/my-intent-cpu --live-local @engine
python -m examples.cr01c_run reports/my-intent-cpu --verify-only
```

Append `--resume` to the same live command after a clean stop before a dispatch or with a saved receipt. A missing receipt at a reserved slot prevents a restart in that directory. The raw SQLite journal contains the normalized choice and counts. The public data cannot independently prove engine execution or reproduce wall-clock timings.

## 中文说明

**已有明确输出类型时，直接交给工具。只有自然语言时，这批数据更支持让模型先识别用户要什么，再由工具规划和核验。** 相同 72 个请求中，追加委派、首轮修补、已声明类型、词面识别、模型识别分别正确处理 20、28、72、68、72 个。模型识别比词面多对 4 个，全部来自同一句计数请求。两者都花 372 个测试 credits，模型额外用 72 次调用和约 138 秒在线时间。

30 句新需求中，模型识别 20 句正确，比词面赢 9 句、输 4 句。放行判断从 4/6 提到 6/6，计数从 2/6 提到 4/6，应澄清的识别从 0/6 提到 3/6。明细从 3/6 降到 2/6，缺少费率的正确拒绝从 6/6 降到 5/6。模型组误执行从 14 次降到 4 次，多余明细从 9 次降到 0 次，但四次不必要的澄清和两次无效答复也减少了工具工作量，不能把少用的 37 个 credits 全部解释为效率提升。

先查词、再按需问模型的推算在两组分别少调用 28 和 8 次，却因剩余预算不足少交付 8 和 2 个任务，总 credits 分别多 28 和 18。未通过预先设定的替换标准。两项完整本机实验合计 334 次调用、128,260 个 tokens、1,897 个测试 credits。包含两次本机预试和首次中断批次时，共有 530 次已确认回执、223,626 个 tokens、2,633 个已记账 credits，另有一次登记结果未知。云端预试与这些数据分开。

从自然语言出发，先判断用户要求的输出，再按相同授权目录和类型规则执行。词面组与模型组分别实测，按需组用同一批回执推算。原批 72 个请求只有 9 种句子。另有 30 句新需求，覆盖否定、间接表达、含糊和多项要求。题目只允许一种输出，多项要求须先澄清。已理解但缺少工资费率时应拒绝。生成多余明细与外发数据分开判断，整个实验只使用本机模型和本地工具。

运行 `python -m examples.cr01c_report --table` 离线复算。运行 `python -m examples.cr01_followup_view reports/followup-zh.html --language zh` 生成可筛选的中文对照页。在线耗时不含启动、内存等待、评分与写账。按需方案必须负担词面检查和模型识别两步费用，不能把第一步算作免费。

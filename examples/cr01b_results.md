# CR-01B · When to repair a request before delegation

[Protocol](../docs/CR01B_PROTOCOL.md) · [Original study](cr01_results.md) · [Output recognition](cr01c_results.md) · [Reproduction](#reproduction) · [中文说明](#中文说明)

**Repair a visible, complete prerequisite. Keep an explicit refusal when the missing capability is known. Check the wider directory when availability is uncertain.** All eight extra deliveries came from repairing a linked pair. Holding a refusal saved twelve calls, all on the pay requests. Asking the same 4B model to select from a wider menu rescued zero deliveries. The typed planner used that same wider menu to deliver all twelve cases that depended on it.

## Local results

One complete run on Qwen3.5 4B used CPU inference, six threads and the same local weights for both model policies. Each policy saw the same 72 requests with a seven-credit cap per request. Contract had a declared output type. [These measurements](cr01b_local.csv) exclude pilots, the interrupted cohort and the separate API trial.

| Policy | Delivered | Correct refusal | Wrong choice | Child lookups | Chats | Input | Generated | Credits | Online s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Automatic | 8/36 | 12/36 | 52/72 | 54 | 126 | 60,066 | 1,264 | 284 | 535.136 |
| Selective | 16/36 | 12/36 | 44/72 | 34 | 106 | 49,364 | 1,076 | 298 | 436.727 |
| Contract | 36/36 | 36/36 | 0/72 | 48 | 0 | 0 | 0 | 300 | 0.004 |

Selective won eight pairs and lost none against Automatic. Each model policy made a wrong choice on 24 of 36 unavailable tasks and executed an incorrect tool path on 20 of the 72 requests overall. Selective eliminated eight incompatible plans. It did not reduce wrong executions. Neither model policy reached the output limit. Reported cached input was zero. The median and p95 call times were 4.164 and 5.051 seconds for Automatic, 4.009 and 4.844 seconds for Selective.

All 216 trials used 232 chooser calls, 109,430 input tokens, 2,340 generated tokens and 882 credits. Model calls occupied 971.844 seconds of the 1,836.764 seconds from first dispatch to last return. Memory pauses and engine reloads occurred between calls. The GPU timings of the [original study](cr01_results.md) are a separate measurement. Of the charged work, 64 credits in Automatic and 48 in Selective were on unsettled child tables. Contract settled all its child work.

### Where the differences came from

Each entry below gives **correct actions / model calls / test credits** on twelve matched requests. A correct action is delivery on Linked, Wider and Counts, or explicit refusal on the other three.

| Condition | Automatic | Selective | Contract | Interpretation |
| --- | ---: | ---: | ---: | --- |
| Linked | 2 / 20 / 46 | 10 / 12 / 54 | 12 / 0 / 48 | Add the visible weekly producer when the model selects the consumer alone. Two first choices returned findings alone and never triggered repair. |
| Wider | 0 / 24 / 52 | 0 / 24 / 64 | 12 / 0 / 72 | Only the child had the complete pair. It took a typed plan to use it reliably here. |
| Partial | 0 / 22 / 52 | 0 / 22 / 58 | 12 / 0 / 48 | A first-day result could never certify the full week. |
| Denied | 0 / 24 / 50 | 0 / 24 / 62 | 12 / 0 / 48 | The missing producer remained unauthorized. Extra checks found no substitute. |
| Counts | 6 / 12 / 36 | 6 / 12 / 36 | 12 / 0 / 36 | Six model choices produced findings instead of counts. All three policies used the same credits. |
| Payroll | 12 / 24 / 48 | 12 / 12 / 24 | 12 / 0 / 48 | The first chooser declined every time. Repeating the choice added no information. |

**The general replacement criterion failed.** In the original order, Selective delivered 8/18 against 6/18 at 148 vs 146 credits. After swapping the first two cards, it delivered 8/18 against 2/18 at 150 vs 138 credits. Refusals tied at 6/18 in both orders. The protocol required lower credits in each order. Selective saved 20 lookups and 20 chats but added 38 checks and 16 executed service steps. The net change was **+14 credits** despite 10,890 fewer tokens and 98.409 fewer online seconds.

### What the same replies would have done

The following projections reuse the 72 Automatic decisions and only the corresponding child replies that still apply. They add no live calls. An independent run of Selective produced the same first choices and matched the combined replay on every score.

| Projection | Delivered | Correct refusal | Child lookups | Chats needed | Credits needed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Repair alone | 16/36 | 12/36 | 46 | 118 | 322 |
| Hold explicit declines alone | 8/36 | 12/36 | 42 | 114 | 260 |
| Combine both | 16/36 | 12/36 | 34 | 106 | 298 |

Two exploratory checks followed the main design. First, of 38 attempted repairs, eight succeeded, six had a visible but incomplete input and 24 were already marked `after missing`. Reusing that marker at zero added cost could save at most 24 checks. That would put Selective at 274 credits, ten below Automatic. The swapped order would still only tie at 138. This is an upper bound on savings from the missing marker alone. A new index, additional lookup or maintenance cost would reduce it.

Second, replace the explicit type in Contract with the original word classifier and charge one extra credit per request. It projects 32/36 deliveries and 36/36 refusals for 372 credits. All four failures came from one counting request repeated across two rosters and two display orders. The sentence mentioned a list to exclude it. The [next experiment](cr01c_results.md) measures both approaches to inferring the output, including 30 new sentences.

## What changed

The first study found many cases where both services were visible but the model chose only the dependent. It also measured correct declines overturned by a second chooser. This experiment fixes the menus and tests those two decisions. Organizational changes, voting rights and learning from past requests remain outside the comparison.

The six new rosters exercise overlaps, rest and continuous work, with one CLEAR and one BLOCKED example for each scope. The model sees the request and service descriptions. Only local tools see the shifts. A separate occupancy calculation checks the result and a sealed list checks the authorized path. Returning the right release signal from a partial check earns no credit.

Each roster has six tasks, with the first two service cards displayed in both orders. The 72 requests in an arm include 36 with answers and 36 negative controls. Scopes and wordings repeat. These observations share the same six inputs and cannot estimate population error rates.

* **Automatic** runs the child after a decline or an invalid first plan.
* **Selective** checks whether a lone dependent can use an authorized input already on screen. The check uses the required output type, which the model sees only in words. It charges one check even on a failed repair, accepts explicit declines and keeps the same fallback for invalid plans that remain. It never adds a hidden service or edits the child's result.
* **Contract** uses the declared output type for the entire selection. It checks the typed fields and tries the wider menu after a miss. Neither lookup requires a model. The additional input matters when comparing performance.

The most informative control is the pair **Wider / Denied**. The text and first three cards match exactly for the same scope and order. In Wider the child can see a complete authorized input. In Denied that input is forbidden. A requester limited to the first screen cannot distinguish these cases from their public text. In Partial the producer covers only day one. Payroll offers hours but lacks the authorized rates. Counts has a complete one-step service.

## Accounting

Here **wrong choice** includes an incompatible path, an out-of-menu choice or a service that returns the wrong result. A correct refusal requires an explicit decline on an unavailable task. An invalid format and an unjustified refusal both fail the task. For the [five-route comparison](cr01c_results.md) the narrower **wrong execution** counts only incorrect results for which a tool actually ran.

Each route receives seven integer test credits per request. Two are reserved for possible child work. A lookup, returned choice, dedicated check or executed service costs one. The SQLite kernel charges every actual operation once, including unsettled child work. The child can settle an explicit decline or a usable plan even if the plan later fails scoring. A failed interface check cannot earn a correct refusal. Execution is limited to the synthetic read-only adapters.

Online seconds add the chooser round trips, local plan work and execution. They exclude deliberate pacing, engine starts, low-memory waits, scoring, SQLite writes and price probes. Median and p95 refer to individual completed chooser calls. The p95 uses nearest rank. The first-to-last span includes pauses between attempts and excludes work before the first dispatch and after the final reply. Credits have no currency conversion.

The raw journals reserve before inference and reject unknown outcomes on resume. The API client has no general prompt interface. It limits requests to the frozen public message set, checks the exact model and free price, rejects redirects and discards response text after normalization. There is no provider failover or use of multiple keys to exceed a limit.

## Separate pilots and interruptions

Each local pilot ran five independent chooser calls, reported 2,810 input and 56 generated tokens and used 15 test credits. The first took 24.226 seconds of model time, the repeat 24.708. Each delivered three of four answerable cases and failed to decline the remaining unavailable request. The [repeat pilot rows](cr01b_local_pilot.csv) are separate from the [formal rows](cr01b_local.csv). Passing the pilot checks transport and valid selections. A mistaken answer can still be structurally valid.

The first local main run stopped during a reserved choice. Its 172 closed trials used 706 credits. There are 186 verified replies with 87,758 prompt and 1,876 generated tokens over 794.169 seconds of model time. One more reservation has no receipt. Whether it ran and how many tokens it used are unknown. Its ledger was left intact. A separate local cohort used the same model, presentation, authorization and seven-credit budget from a fresh pilot. The 172 common trials matched on plan, score and credits. Do not combine the two cohorts. The [usage record](cr01b_usage.json) includes each pilot, the incomplete run and the complete measurement separately.

The optional GLM-4.7-Flash direct pilot made four HTTP submissions. The one valid reply reported 439 prompt tokens, 54 of them cached, and 21 generated tokens. It took 0.869 s. One lookup, one choice and one execution used three local credits. Three HTTP 429 responses took 0.802 s combined. One has no recorded subtype, two reported [1305, model busy](https://docs.bigmodel.cn/cn/api/api-code). They returned no token receipts. The [published tariff](https://docs.bigmodel.cn/cn/guide/start/pricing) was zero at the checks. An account statement was unavailable. The pilot stopped before the five required replies, so there is no cloud accuracy comparison.

The API allowlist covers five possible pilot messages and two possible menus for each of the 72 main requests. The 149 entries represent 65 distinct payloads. The largest compact message array was 2,560 bytes. Only the submitted pilot messages went to the model provider. They contained fixed English instructions, synthetic requests and public service descriptions. No roster, reference answer or customer data was included. The [OpenRouter free listing](https://openrouter.ai/qwen/qwen3-8b:free) had no active provider when checked. No relay inference, paid fallback or key rotation took place. See the [read-only route checks](../docs/API_TEST_GUIDE.md#read-only-checks-for-relay-services).

The [transport amendment](../docs/CR01B_PROTOCOL.md#transport-amendment-during-the-pilot-before-either-main-cohort) followed the first confirmed HTTP rejection and preceded the main run. One later fix makes offline replay use the saved timestamps of historical replacements. It does not change live request selection, the prompt, the budget or the score.

## Reproduction

From a checkout with Python 3.11 or newer, run the following offline. These commands check the paired rows, rebuild authorized plans, execute local tools, score the results and recalculate charges. The public CSV cannot establish whether a remote server actually ran, reconstruct discarded response text or independently verify account billing.

```console
python -m examples.cr01b_report --table
python -m examples.cr01b_report --by condition --table
python -m examples.cr01b_report --by order --table
python -m examples.cr01b_report --diagnostic --table
python -m examples.cr01b_report --word-check
python -m examples.cr01b_report --check-costs
python -m examples.cr01_followup_view --criteria
python -m examples.cr01_followup_view reports/followup.html
python -m unittest discover -s tests -p "test_cr01b_*.py"
```

### Local run

Use a new root and an already installed local `qwen3.5:4b`. The two stages check the same model and engine identity. Default local execution uses loopback Ollama.

```console
python -m examples.cr01b_run reports/my-local --stage pilot --live local
python -m examples.cr01b_run reports/my-local --stage main --live local
python -m examples.cr01b_run reports/my-local --stage pilot --verify-only
python -m examples.cr01b_run reports/my-local --stage main --verify-only
python -m examples.cr01b_usage reports/my-local
python -m examples.cr01b_report reports/my-local/main/metrics.csv --by condition --table
```

For the measured Windows configuration use the checked text weights, the bundled server and a CPU backend supported by the host. This example assumes a compatible AVX2 CPU and a model store in `OLLAMA_MODELS`. Pass the same options to both live stages. Only use trusted binaries. Change the paths if necessary.

```powershell
$lib = Join-Path (Split-Path (Get-Command ollama).Source) 'lib\ollama'
$engine = @('--cpu-only', '--llama-server', (Join-Path $lib 'llama-server.exe'),
            '--models', $env:OLLAMA_MODELS, '--backend', (Join-Path $lib 'ggml-cpu-haswell.dll'))
python -m examples.cr01b_run reports/my-cpu --stage pilot --live local @engine
python -m examples.cr01b_run reports/my-cpu --stage main --live local @engine
python -m examples.cr01b_run reports/my-cpu --stage main --verify-only
```

A clean interruption before dispatch can resume by adding `--resume` to the same live command. The original serialized decisions and recorded times are reused. A changed profile, missing receipt or inconsistent export stops replay.

### Optional free API pilot

Review the [API controls](../docs/API_TEST_GUIDE.md) and [transport amendment](../docs/CR01B_PROTOCOL.md#transport-amendment-during-the-pilot-before-either-main-cohort) first. The first command is offline. The second makes an anonymous request to the price documentation. Only the third submits five synthetic choices to the official [GLM-4.7-Flash endpoint](https://docs.bigmodel.cn/cn/guide/models/free/glm-4.7-flash). Run it only for an approved test account. The usage command reads even a partial journal offline.

```console
python -m examples.cr01b_transport
python -m examples.cr01b_transport --price
python -m examples.cr01b_run reports/my-glm --stage pilot --live bigmodel
python -m examples.cr01b_usage reports/my-glm
```

The pilot must close with five usable choices before the same root can run `--stage main --live bigmodel`. The API uses JSON object mode and disables thinking and sampling. The local engine constrains a JSON schema. The APIs and decoders differ. The maximum output is 64 tokens. The same system instructions and visible menu reach each chooser. The free status is checked against the [published price table](https://docs.bigmodel.cn/cn/guide/start/pricing). A confirmed busy or rate refusal stops the process. Only the limited recovery path described in the protocol accepts `--resume --recover-rejected`. Treat unknown usage as unknown. No user records or raw model transcripts belong in the public export.

## 中文说明

**八次额外交付全部来自首轮已经能看见完整依赖的情况。** 追加委派完成 8/36，选择性处理完成 16/36，正确拒答均为 12/36。后者少用 20 次模型调用、10,890 个 tokens 和约 98 秒在线时间，却从 284 增至 298 个测试 credits。两个顺序都没有降低总 credits，未通过整体替换条件。缺少费率的 12 个请求保留首次拒答即可。缺少前置服务时，首轮无法区分子桌能否补齐，仍要核验授权和可用性。

给定明确的输出类型后，工具组 36 个有解任务全部交付，36 个无解任务全部正确拒绝，消耗 300 个测试 credits，未调用模型。把输出类型交给词面规则推断，降至 32/36 交付，四次失败都来自同一句要求“只给总数、不要清单”的话。详见[自然语言对照](cr01c_results.md#中文说明)。

六张新表涵盖三种规则范围，每一种都有可放行和应拦截的情况。每组 72 个请求，其中 36 个有解、36 个无解。固定首轮和子桌候选，比较原有追加委派、先补齐可见依赖并保留明确拒答、直接按已声明输出类型匹配三种做法。第三组已知结构化输出类型，不能直接用它的成绩推断自然语言识别能力。

运行 `python -m examples.cr01b_report --by condition --table` 查看分场景对照。加 `--diagnostic` 可固定原策略实际收到的模型答复，拆开单独补齐依赖和单独保留拒答的效果。单独使用 `--word-check` 验证将需求识别交给原词面分类器之后的变化。使用 `--check-costs` 估算复用现有缺失标记能省多少检查。这些诊断均不产生新模型调用，估算消耗与实测分列。

首次本机正式批次在一次登记后中断。保留已核实的 186 次回执、706 个测试 credits 和 1 次结果未知的登记。另起独立批次，从预试重新开始。智谱免费预试提交 4 次，1 次返回 439 个输入和 21 个输出 tokens，3 次返回 429 且无用量回执。两次明确为模型繁忙。没有发起云端正式对照，没有切换付费服务或中转，没有混入本机排名。公开零价与账户实扣分开记录。

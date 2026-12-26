# Choosing a local model and a generation budget

[中文说明](#本机模型与推理预算) · [Discussion protocol](DELIBERATION_PROTOCOL.md)

Start with the information the decision requires. For a complete schedule with fully specified hard rules, run the offline [schedule audit](../README.md#repair-a-schedule-with-your-own-preferences). When the task depends on a person's prose, the model can choose among the expert's validated repairs. When an owner requires other voters, keep the approved procedure even if one model is strong enough to solve the problem alone.

## Inspect the local service

Use a tag already present in `ollama list`. The following check reads the installed model record, metadata and server version. It sends no schedule and makes no inference call.

```sh
python -m open_roundtable model-profile --model qwen3.5:9b --thinking off
```

Inspect `digest`, `version`, `capabilities`, `controls`, `default`, `context` and `request_options`. The advertised maximum context can exceed the memory available to a particular run. The installed tag and digest identify the model used. A parameter count alone cannot select a safe context or predict a task score.

* `default` omits the thinking control. The model may reason before answering.
* `off` and `on` request a Boolean control. A text-only model without a thinking capability needs no control for `off`.
* Use an advertised name such as `low` only when the model lists that level. A model can advertise thinking without listing levels. For these older profiles the code allows an explicit Boolean request and records any separate thinking output observed. The service may decline the request.

For a [new discussion batch](../examples/discussion_results.md#reproduce-the-comparison), `--thinking` controls the short turns and `--effort` controls the separate long, single-call diagnostic. A model without a reasoning option can use `--thinking off --effort skip`. Omitting that diagnostic removes one call per roster. The five panel procedures still receive ten calls per issue. For a model that lists only levels, choose advertised values for both settings. Check a small batch first. A request for a supported setting does not guarantee a usable answer within the token limit.

The profiled commands use the existing loopback client with redirects and proxies disabled. They reject absent tags and advertised remote models. The operator still controls the service behind the port. Use only authorized data. Never send private records to other participants just because their combined context would fit.

## Bound one repair decision

Use a new database. With either new option, the client checks the local profile and asks for a schema-constrained integer referring to a real candidate. The returned index still passes the existing parser and expert review.

```sh
python -m open_roundtable consult examples/consult_input.en.json --db limited.sqlite3 --model qwen3.5:9b --thinking off --max-output-tokens 128
python -m open_roundtable consult examples/consult_input.en.json --db limited-panel.sqlite3 --nested --model qwen3.5:9b --thinking off --max-output-tokens 128
python -m examples.compare_panel_receipts limited.sqlite3 limited-panel.sqlite3
```

Giving a thinking setting alone requests a 1,024-token generation limit. Giving a limit alone leaves thinking at the model default. Omitting both options preserves the original unprofiled request for earlier experiments. A generation cap covers the whole generation and can leave too little space for a final answer. The context must also accommodate the input.

For a returned profiled call, `usage` includes the model digest, reported input and generated tokens, cached input tokens when available, elapsed model-call time and whether separate thinking was observed. The client discards the separate thinking field before journaling. A refused, truncated, over-limit or out-of-menu reply cannot cast an affirmative vote. It still consumes a work credit. The default repair remains available for review under `PAUSED`. Use the call journal to distinguish a returned failure from a network interruption.

## Why the settings are explicit

* Some models choose how much reasoning to perform, while others accept named levels. The current [Claude adaptive thinking documentation](https://platform.claude.com/docs/en/build-with-claude/thinking/adaptive) and [Gemini thinking controls](https://aistudio.google.com/docs/thinking#understanding-thinking-levels) describe different interfaces. Their labels do not define a common unit of computation. This project uses those designs as motivation. It does not connect to those services.
* Ollama exposes model-specific controls through its [thinking metadata](https://docs.ollama.com/capabilities/thinking). Its [chat API](https://docs.ollama.com/api/chat) reports generated and prompt tokens, including a separate count of prompt tokens served from cache. Cached tokens are part of the prompt total. A cache hit can affect elapsed time without removing an inference call.
* [Structured output](https://docs.ollama.com/capabilities/structured-outputs) constrains the shape of a response. A correct JSON object can still identify the wrong shifts. The [evidence experiment](DELIBERATION_PROTOCOL.md#follow-up-on-verifiable-claims) checks the claimed conflict against the complete roster.

In the [live measurements](../examples/discussion_results.md#single-call-and-evidence-checks) both quantized Qwen3.5 models used the full 1,280-token reasoning allowance on every long trial without returning a usable final answer. Set budgets on representative cases before enabling a reasoning mode. Check both valid completion and the accuracy of references to the underlying data. The measurements do not estimate the performance, price, data handling or reasoning depth of hosted frontier models.

## 本机模型与推理预算

先用 `model-profile` 查看已安装模型的摘要、能力和推理选项。排班修复可选 `--thinking` 和 `--max-output-tokens`。两项均省略时，沿用旧版请求，便于复现实验。指定参数后，模型只能选择已有候选编号，仍要经过本地检查。生成预算可能被推理耗尽，超限或无有效选择时保留默认方案并等待复核。已返回的调用仍计费。

缓存命中数是输入 tokens 的子集。工作 credits、推理调用次数、生成量和等待时间分开统计。模型规模、推理档位和上下文长度不能代替任务实测。实验没有调用外部模型，分散的事实也只有在获得授权后才能汇总。

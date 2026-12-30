# Seed sensitivity of paired factual checks

The first [arithmetic advice](ARITHMETIC_ADVICE_PROTOCOL.md) series, 4B with seeds 61000–61017, returned no pairs with both comparisons correct in any of the three conditions. The following diagnostic was specified after that observed result and before collecting the remaining series. It cannot alter the primary result.

Use the exact same 108 prompts, settings, scoring and request order with 4B at seeds 71000–71017. Use the same two series on the installed Qwen3.5 9B with thinking disabled. Limit the extension to 324 local calls. Keep the two models and both seed series separate. Verify the local digest within each model. The request seed is an input setting. No guarantee of upstream determinism is assumed.

For each pair and condition, compare two assignments of the **same four responses**. First match the twins within each series. Then pair the first case from series 0 with the second case from series 1 and vice versa. Score both assignments on the intersection of complete pairs. The marginal number of correct single answers must stay identical. Record pairs with both comparisons right, both definitely wrong in the opposite direction, both identical and at least one unknown. The last two categories can overlap. Cross-seed recombination costs no additional calls. These are two partitions of the same observations. They do not provide independent replications.

For each model and condition, show the number of complete pairs in each series, counts after recombination and per-series differences in individual answers. Changes across seeds reveal sensitivity even if a pair starts scoring by chance. A gain that also increases confidently reversed pairs is weak evidence of discrimination. This diagnostic cannot rule out an effect of the fixed wording, field order, sampling or disabling thinking.

A separate arithmetic check compares the two computed counts directly with a strict greater-than operator. It uses the declared direction of the comparison and typed numbers only. The expected sign comes from the construction of each twin. The script never votes. No new inference or charged post is needed for this offline check. It is a functional check of these three templates and has no general language-understanding claim.

The following three additional batches each require a fresh directory and a local-only Ollama server. The fourth command checks all four original runs, assuming the first one was saved in `reports/advice-new`. The last command reads only the normalized public records.

```sh
python -m examples.arithmetic_advice reports/advice-4b-1 --live-local --series 1
python -m examples.arithmetic_advice reports/advice-9b-0 --live-local --model qwen3.5:9b
python -m examples.arithmetic_advice reports/advice-9b-1 --live-local --model qwen3.5:9b --series 1
python -m examples.arithmetic_sensitivity --journals reports/advice-new reports/advice-4b-1 reports/advice-9b-0 reports/advice-9b-1 --out reports/seed-check
python -m examples.arithmetic_sensitivity
```

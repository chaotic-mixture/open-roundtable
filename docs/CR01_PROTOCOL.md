# CR-01 · Can a bounded catalog search avoid a handoff?

2026-12-29 · Phase 3 · [Research question](CAPABILITY_REUSE.md) · [Separate staffing proposal](ORGANIZATIONAL_ADAPTATION.md)

This comparison holds the participants, permissions, requester, input, output contract and per-task ceilings fixed. Only the path to a capability changes. The measurement ends at a verified service result. It neither changes voting rights nor treats an earlier receipt as a live decision.

**Hardware amendment before the 4B batch, 2026-12-29.** The original 9B chooser reached 117 complete trials before recurring host memory pressure. Keep that incomplete cohort separate. Run the full seven-way comparison from the beginning with the locally installed Qwen3.5 4B as both parent and child chooser. Keep the original task hash, three publication orders, rule filter, member roles, vector index, illustrated prompt, byte limit, generation settings, scoring and cost gates. Issue 1,080 new individual queries. Never fill a 4B row with a 9B reply. The 4B pilot is a runtime check only. Do not retune the prompt or thresholds.

## Cases and catalog

Start with the [four-provider audit example](../examples/rule_discovery.py). Use the same nine synthetic schedules and required rule sets (PV, RL, PVRL at three sizes). P and V check worker and venue overlap, R the rest gap, L continuous work. The choice model sees the goal, required checks and service cards. It never sees the expected output, task class, provider ranking score or the shift data. Only an authorized local executor receives shifts.

Each schedule has five requests. The first two have the same words and answer. Only the allowed catalog differs.

* **Restricted** asks for complete findings from the original approved set.
* **Open** asks for those findings from the wider permitted catalog.
* **Paraphrase** asks for counts per rule, including zeros, in varied everyday language.
* **Composition** asks for a single clear or blocked result. A compatible findings producer and summary step must run in order.
* **Unavailable** asks for an output that no permitted provider can deliver. An unauthorized offer is never a valid answer.

Use a separate five-request pilot with a different schedule and wording. Do not mix pilot observations with the test scores. Run the 45 test requests on each of three independently ordered, nested catalogs at 100, 1,000, 10,000 and 100,000 registrations. Add distractors without adding valid solutions. Catalog rows are versions or variants of services from the same four synthetic providers. Report how many remain after filtering and how many distinct descriptions need vectors. Sizes, alternative wordings and orderings are repeated measures, not independent populations.

Freeze the task generator, target identities, templates, search parameters, limits and acceptance rule before the test. The target list contains all authorized, complete implementations and, for a workflow, its two necessary endpoints. A test label is never a search feature. Queries and documents can use ordinary service vocabulary. Historical feedback is off throughout.

The first complete pilot (order 2) delivered 60/112 possible answers and 18/28 explicit refusals, with 10 wrong selections on unavailable requests. None of 28 workflow requests succeeded, although 11 first menus contained both steps. Compare one illustrated instruction on exactly the same pilot. Use it for all test arms only if it delivers more than 60 answers, improves the combined count above 78, completes at least one workflow and makes at most ten unavailable selections. Otherwise retain the plain instructions. No test roster contributes to this choice.

**Frozen choice.** The illustrated pilot delivered 67/112 answers including five workflows, with 28/28 correct refusals. Use the illustrated instruction for every chooser, including the child. Both pilots use a different roster from the nine test rosters. Use a zero-point completion-loss tolerance. Give the rule baseline an early stop after the third match, which leaves its visible cards unchanged.

## Comparisons

All routes filter permissions, input scope and declared rule coverage first. Respect the full rule set before invoking an audit. Search does not grant permission. A directory miss never authorizes a substitute.

| Route | First material given to the same chooser |
| --- | --- |
| Rules | Existing audit tag and required-rules predicate, up to three in publication order. For the original restricted, fully specified service, take the first qualified provider directly. |
| Full | All permitted, scope-compatible descriptions in publication order. |
| Tree | Traverse the service family and rule branches, then rank the matching leaves by words. |
| Lexical | Rank the whole eligible pool by word overlap. This separates the contribution of embeddings. |
| Semantic | Blend the same word score with cosine similarity between local query and service embeddings. |
| Relations | Start with the same semantic search. Expand typed producer and consumer links within the same three-card limit. |
| Delegate | Skip the first pass and activate the fixed child immediately. |

The child uses a separate, wider directory search over the same permitted services, balanced across report families with linked endpoints. It gets at most twelve cards and one choice call. The child receives the original question without the first answer or the scoring key. Run it once when the first menu is empty, over the input limit, declined, malformed or rejected by the interface check. A well-typed but semantically wrong result ends the trial. There is no oracle-triggered second chance. Show the first outcome separately from the assisted outcome.

The lexical score is the cosine of binary word vectors after removal of common words. Semantic ranking adds 80% normalized MiniLM cosine to 20% lexical score. A one-hop expansion emits each seed followed by its visible linked cards, dropping duplicates, until the original limit is reached. The child interleaves up to three word-ranked seeds per family and uses the same link logic. The tree picks a single family by word overlap, then its narrowest sufficient rule branch. Ties in a list keep publication order. Identical prompts can recur across arms. Each dispatch still has its own receipt.

The chooser ranks at most three card indices and indicates how many leading cards to use (zero, one, or two). Either one ready service or a compatible two-step plan may execute. Supplied links describe data flow, never suitability scores. Declining is allowed. Overflow, a missing reply or a bad index cannot earn a correct rejection. The execution check uses the interval expert. An independent hourly occupancy calculation and a separate rendering of the requested result score completion. An incomplete implementation cannot pass merely because one schedule happens to produce an empty report.

## Budget and accounting

* Each issue starts with seven integer test credits. Reserve two for a possible child on every route. Allow at most two chat calls, one query embedding, two directory lookups and two executed components. Charge one per actual operation, including a returned invalid answer. A blocked full menu consumes its directory lookup and no chat call. No paid retries. Transfer charges from child to parent only once.
* The original 9B pilot and the independent 4B cohort use thinking off, temperature zero, 16,384 context tokens and at most 64 generated tokens. Limit each serialized message body to 12,288 UTF-8 bytes before dispatch to leave headroom for framing and output. A byte-budget failure is distinct from observed token truncation. Do not silently trim a full menu.
* Use local [MiniLM](https://ollama.com/library/all-minilm:22m) for query and index vectors with [input truncation disabled](https://docs.ollama.com/api/embed). Build the common immutable document index once and account for it separately. Each semantic or relation trial pays for a new query embedding. Report embedding requests, embedded texts and prompt tokens separately from chat counts, prompt tokens, cached tokens, generated tokens and elapsed request time.
* Record catalog preparation, index construction, per-route search, service execution and total online time. Online time sums measured model requests, search including card serialization and decoding, and tool execution. Exclude server launch, durable journal writes, kernel bookkeeping and experimental scoring. Rotate route order. The journal reserves dispatch before I/O. A missing receipt stops replay without resending. No prompt, reply, database, model file or private record belongs in a public export.
* In the low-memory configuration, send one query per vector route and case in a separate stage before starting the text engine. Inputs are fixed in advance. No query answer is shared. Count each request's tokens, time and credit in its own trial. Use the same local Qwen model manifest and its checked text weights with Ollama's bundled llama-server, one slot, Vulkan, no prefix cache or context shifting. Report service time separately from elapsed batch time.

## Scoring and decision rule

Report all outcomes by route, catalog size and request class. Do not charge pilot, offline analysis or shared index work to one selected test arm.

1. **Availability in the menu** counts answerable requests with a complete valid path visible. **Recall at three** is the mean fraction of relevant endpoints in the chooser's first three ranked cards on answerable requests. Also report coverage of at least one complete path in those ranks. Score a blocked first menu as zero. Direct delegation has no local search stage.
2. **Wrong selection** counts a selected invalid plan, including a wrong output or a blocked incompatible pair. Report the fraction over all requests and separately over requests with no permitted solution. Missing, malformed, refused and over-limit calls are distinct outcomes. Report a wrong first attempt even if a specialist subsequently helps.
3. **Completion** requires the independently checked result on answerable requests. Report correct explicit refusals separately and give an overall task score that includes them. Distinguish first-pass and final outcomes. A blocked first menu stays a first-pass failure even when the child succeeds.
4. **Cost** includes all actual work. Compare each route to both the rule baseline and immediate delegation on identical case keys. Compare paired improvements and regressions. Report how often the child ran and how often it recovered a task. Count feedback and ordering effects separately if later enabled.

For optional retrieval to earn a recommendation in a stratum, require no drop in observed answerable completion or increase in absent-service mistakes against delegation, fewer specialist activations and a reduction in actual online cost. Report credits, calls and time separately when they disagree. Include index amortization for vector methods. Treat a finding as consistent only if its direction survives all three catalog orders. These are descriptive checks on a small synthetic batch. They do not justify automatic routing, new trust rights or staffing changes.

For each size and request family, compare nine paired tasks separately in each order. A strict saving requires fewer credits, no more inference requests (chat plus query) and less online time, alongside the quality and handoff gates above. Also flag equal-credit time savings separately. Report any paired losses even when aggregate completion holds. For a purely hypothetical additional handoff fee, the break-even price is the extra credits divided by the number of handoffs avoided. This fee is zero in the measured ledger.

One offline diagnostic may prepend the declared producer when the model selects only a dependent whose producer is already visible. Check execution and the same independent labels again. Never pull an extra card or add these simulated successes to the live totals. This tests the cost of failing to assemble a visible pair.

## 中文说明

本轮固定成员、授权、任务与总预算。先看查找结果，再看追加委派后的交付。九张排班表各有五类请求，四档目录分别用三个顺序复测。对照组保留原有规则筛选，另测全量、树形、纯词面、语义、关系扩展与直接委派。前三项召回、完整路径、无解误选、实际执行与消耗分别统计。缩编及组织演化另行验证。

9B 因本机内存压力停在 117 条完整记录，单独保留。正式七组使用 4B 从头运行，向量查询和模型选择重新记账。两批的模型回执与分数不合并。

# CR-01 · Looking up a service before handing off a task

[Protocol](../docs/CR01_PROTOCOL.md) · [Reproduction](#reproduction) · [Scope of the evidence](#scope-of-the-evidence) · [中文说明](#中文说明)

[Main rows](cr01_metrics.csv) · [Main billing and runtime](cr01_run.json) · [Position check rows](cr01_position_metrics.csv) · [Position check billing and runtime](cr01_position_run.json)

Build the bilingual interactive report with `python -m examples.cr01_view reports/cr01.html`. Open the new HTML file locally. The report reads the two checked exports and works offline. Select the 100-entry catalog and Workflow to inspect the change after reordering. For another export choose a fresh file name.

## When to search first

**The tree delivered the most answers. Immediate delegation spent the fewest credits.** In 3,780 live 4B trials the tree completed 230 of 432 answerable requests, against 179 for rules and 202 for immediate delegation. Compared with rules it spent 20 fewer credits, made 26 more chat calls and took 0.88 s longer online. Compared with immediate delegation it avoided 367 child activations, spent 393 more credits, made 146 extra calls and lost one correct refusal. A hypothetical fee above 393/367 ≈ 1.07 credits per handoff would reverse the cost ranking. No such fee was charged. The lost refusal still matters.

The [predeclared test](../docs/CR01_PROTOCOL.md) requires a gain in every publication order on cost, with no reduction in completions or correct refusals, no additional mistakes on unavailable services, fewer handoffs, no extra model requests and lower online time. Only two situations met it in the main run.

* **Exact audit with restricted providers, all four sizes.** Use the existing rule filter. All 108 requests passed without a chooser, for 216 credits. Immediate delegation also passed all 108, with 108 chats and 324 credits. The guarantee here comes from the approved menu and a known output contract.
* **Counts in the 100-entry catalog.** The tree solved 27/27 for 81 credits against 23/27 for 84 credits. Both used 27 chats. The tree avoided 27 handoffs. This is a small saving on three permutations of nine rosters. Check the independent [order follow-up](#position-sensitivity-results) before relying on it.

If an extra verified answer has value, several comparisons become useful even when they miss the strict cost test.

* **Open audit.** The tree delivered 87/108 against 68/108 for immediate delegation, with 328 vs 309 credits and 110 vs 108 calls. In the 1,000-entry directory it gained nine answers for 11 extra credits, with three gains per order. At 10,000 the gain disappeared in one order. Word ranking alone tied the tree on open audits at 100, 10,000 and 100,000.
* **Full listing.** For counts at 1,000 it gained ten answers over immediate delegation at ten extra credits and two extra calls. At 10,000 and 100,000, skipping the 216 oversized lookups would have saved 216 credits for identical final results. Measure the serialized eligible list before paying to send it.
* **Semantic retrieval.** Compared with plain word ranking it improved mean ranked recall from 44.9% to 46.8% but delivered 26 fewer answers for 589 extra credits and 580 extra model requests. At 10,000 and 100,000, counts improved from 0/27 to 3/27 against immediate delegation, costing 51 and 53 extra credits. Both gains came from the same roster repeated in three orders. Links offered no extra counts. Building the shared index adds 240 requests, 175,210 tokens and 55.88 s. Splitting that cost over the 1,080 main queries adds about 162 tokens and 52 ms per query. A single vector route bearing the whole build cost would pay twice that amount.
* **Linked workflow.** At 100, relation expansion completed 18/27 against 6 for semantic search, 12 for word ranking and zero for immediate delegation. Relative to immediate delegation it took 33 extra model requests and 78 extra credits while avoiding 21 handoffs. At all three larger sizes every route completed zero workflows. The order check below tests whether the small-catalog gain survives a different presentation.
* **Unavailable payroll service.** The 100-entry catalog produced 24–26 wrong selections per 27 requests in every arm. A partially matching service can still be the wrong service. A typed check for the required output, applicable time window and permitted inputs should precede dispatch. All execution remained inside the allowed catalog.

## What the second decision changed

This breakdown pools the six search routes. Each row describes actual fallback work, including the execution that followed. The 540 immediate delegations are excluded. A gain or loss in refusal quality is measured against the first decision on that same request.

| First outcome | Handoffs | Answerable | Answers recovered | Correct refusals gained | Correct refusals lost | Additional credits | Additional online s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Explicit decline | 672 | 214 | 2 | 0 | 51 | 1,486 | 98.89 |
| Incompatible plan | 439 | 412 | 97 | 3 | 0 | 1,110 | 69.71 |
| Empty branch | 27 | 0 | 0 | 3 | 0 | 86 | 3.75 |
| Oversized listing | 216 | 162 | 29 | 54 | 0 | 539 | 33.41 |

**Distinguish a missing capability from a broken plan.** After explicit declines, the child rescued two answerable cases and changed 51 correct refusals into wrong selections. Incompatible plans were a better reason to ask for help on this batch. Even there, first check for a declared prerequisite already on screen. The 1,354 fallback calls cost 3,221 additional credits and 205.76 s. Each route can reach the same failed task, so these observations overlap. The trigger groups have very different task mixes and cannot establish a causal effect of changing policy.

The immediate child had a complete workflow in its menu on 81/108 requests but executed none correctly. The offline diagnostic prepended an already visible required producer only when the chooser had selected the dependent alone. It recovered 80 plans in the immediate arm and 33 in the full arm. These are simulated repairs of overlapping requests. They earn no live completions and carry no live execution charge. A future test can compare local interface repair with paid escalation on held-out requests.

## Selection and delivery

Each route has 540 requests. The first five outcome columns use the 432 answerable cases. Recall@3 measures the share of relevant endpoints among the first three displayed cards and then among the chooser’s first three ranked cards. Full listings start in publication order. A request with two interchangeable endpoints can reach completion after retrieving just one, scoring 50% recall and a full menu hit. A complete path in the menu or the ranking need not be the path chosen. Wrong selections include blocked plans. A correct refusal is scored only for one of the 108 unavailable requests.

| Route | Menu hits | Recall@3 shown / ranked | Ranked paths | First solved | Final solved | Final wrong / 540 | Absent wrong / 108 | Correct refusals |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Rules | 153 | 34.7% / 33.1% | 148 | 143 | 179 (41.4%) | 276 (51.1%) | 31 (28.7%) | 77 |
| Full | 270 | 31.9% / 45.7% | 212 | 184 | 226 (52.3%) | 228 (42.2%) | 31 (28.7%) | 77 |
| Tree | 234 | 37.8% / 37.8% | 234 | 228 | 230 (53.2%) | 230 (42.6%) | 30 (27.8%) | 78 |
| Lexical | 229 | 53.7% / 44.9% | 218 | 209 | 223 (51.6%) | 236 (43.7%) | 31 (28.7%) | 77 |
| Semantic | 222 | 53.8% / 46.8% | 216 | 180 | 197 (45.6%) | 257 (47.6%) | 29 (26.9%) | 79 |
| Relations | 234 | 54.2% / 46.1% | 228 | 198 | 215 (49.8%) | 239 (44.3%) | 29 (26.9%) | 79 |
| Delegate | 300 | 54.3% / 48.4% | 207 | 202 | 202 (46.8%) | 248 (45.9%) | 29 (26.9%) | 79 |

A matched win means the row succeeded and the reference failed. Success includes an explicit correct refusal. A loss reverses that outcome. The first selection can be wrong even when the child recovers the request.

| Route | First wrong | Child runs | Answers recovered | Successes / 540 | Wins / losses vs rules | Wins / losses vs delegate |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rules | 263 | 228 | 36 | 256 | 0 / 0 | 4 / 29 |
| Full | 110 | 309 | 42 | 303 | 55 / 8 | 33 / 11 |
| Tree | 182 | 173 | 2 | 308 | 53 / 1 | 28 / 1 |
| Lexical | 193 | 191 | 14 | 300 | 51 / 7 | 25 / 6 |
| Semantic | 216 | 231 | 17 | 276 | 36 / 16 | 20 / 25 |
| Relations | 219 | 222 | 17 | 294 | 51 / 13 | 32 / 19 |
| Delegate | 248 | 540 | 0 | 281 | 29 / 4 | 0 / 0 |

## Measured work

| Route | Lookups | Chat calls | Queries | Chat input | Chat output | Query tokens | Tools | Credits | Online s |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Rules | 768 | 660 | 0 | 355,823 | 7,040 | 0 | 415 | 1,843 | 89.95 |
| Full | 849 | 633 | 0 | 606,924 | 6,978 | 0 | 390 | 1,872 | 116.09 |
| Tree | 713 | 686 | 0 | 339,582 | 7,302 | 0 | 424 | 1,823 | 90.83 |
| Lexical | 731 | 731 | 0 | 371,835 | 7,845 | 0 | 425 | 1,887 | 98.08 |
| Semantic | 771 | 771 | 540 | 398,065 | 8,261 | 10,152 | 394 | 2,476 | 123.20 |
| Relations | 762 | 762 | 540 | 394,085 | 8,237 | 10,152 | 458 | 2,522 | 119.54 |
| Delegate | 540 | 540 | 0 | 335,910 | 5,856 | 0 | 350 | 1,430 | 81.72 |

Across all seven arms, 26,460 allocated credits reconcile to **13,853 charged** and 12,607 unused. Charged work includes 994 unsettled child credits. The 2,794 credits of child work transferred into parent receipts were counted once. 17 trials used all seven credits. All chat calls together reported 0 cached tokens and 0 output-limit stops.

The measured online total was 719.42 seconds. Chat calls took 674.80 s, query calls 24.13 s, menu preparation and decoding 20.32 s and tool execution 0.17 s. Building the common catalogs took 1.31 s. Elapsed batch time was 1,504.70 s including waits, launch, reload, validation and local SQLite writes. The 74 recorded text engine starts took 319.72 s from process launch to readiness. Do not interpret these service timings as deployment latency.

## Results by size and request

Each cell below gives correct answers out of 27. The last row per size gives correct refusals out of 27. Each publication order contributes the same nine rosters.

| Size and request | Rules | Full | Tree | Lexical | Semantic | Relations | Delegate |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 · Restricted | 27 | 27 | 27 | 27 | 27 | 27 | 27 |
| 100 · Open audit | 24 | 23 | 27 | 27 | 27 | 27 | 24 |
| 100 · Counts | 22 | 21 | 27 | 19 | 20 | 20 | 23 |
| 100 · Workflow | 0 | 11 | 0 | 12 | 6 | 18 | 0 |
| 100 · Correct refusal | 2 | 1 | 3 | 3 | 3 | 3 | 3 |
| 1,000 · Restricted | 27 | 27 | 27 | 27 | 27 | 27 | 27 |
| 1,000 · Open audit | 7 | 21 | 24 | 18 | 9 | 15 | 15 |
| 1,000 · Counts | 1 | 13 | 8 | 3 | 3 | 3 | 3 |
| 1,000 · Workflow | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1,000 · Correct refusal | 21 | 22 | 22 | 22 | 22 | 22 | 22 |
| 10,000 · Restricted | 27 | 27 | 27 | 27 | 27 | 27 | 27 |
| 10,000 · Open audit | 8 | 15 | 18 | 18 | 9 | 9 | 15 |
| 10,000 · Counts | 0 | 0 | 0 | 0 | 3 | 3 | 0 |
| 10,000 · Workflow | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 10,000 · Correct refusal | 27 | 27 | 26 | 26 | 27 | 27 | 27 |
| 100,000 · Restricted | 27 | 27 | 27 | 27 | 27 | 27 | 27 |
| 100,000 · Open audit | 9 | 14 | 18 | 18 | 9 | 9 | 14 |
| 100,000 · Counts | 0 | 0 | 0 | 0 | 3 | 3 | 0 |
| 100,000 · Workflow | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 100,000 · Correct refusal | 27 | 27 | 27 | 26 | 27 | 27 | 27 |

The next table pairs **verified answers out of 108 / total credits for all 135 requests** per method and size. The 27 negative controls affect cost and are scored separately above.

| Catalog | Rules | Full | Tree | Lexical | Semantic | Relations | Delegate |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 73 / 428 | 82 / 471 | 81 / 455 | 85 / 491 | 80 / 635 | 92 / 633 | 74 / 383 |
| 1,000 | 35 / 462 | 61 / 484 | 59 / 459 | 48 / 470 | 39 / 619 | 45 / 642 | 45 / 346 |
| 10,000 | 35 / 470 | 42 / 455 | 45 / 450 | 45 / 464 | 39 / 607 | 39 / 616 | 42 / 347 |
| 100,000 | 36 / 483 | 41 / 462 | 45 / 459 | 45 / 462 | 39 / 615 | 39 / 631 | 41 / 354 |

Both 10,000 and 100,000 registrations exceeded the full-list input guard on all 108 non-restricted requests per size. The full arm still ran the child on those tasks. The seven methods all had enough budget to make that same handoff.

## Position sensitivity results

The order check swaps only the first two displayed cards in every model menu. All 945 first menus retained their membership, complete-path coverage and byte count. The workflow columns use 27 requests per route. Overall successes include correct refusals on all 135 requests per route.

| Route | Workflow original | Workflow swapped | Workflow wins / losses | All original | All swapped | Swapped credits |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rules | 0 | 0 | 0 / 0 | 75 | 78 | 440 |
| Full | 11 | 11 | 4 / 4 | 83 | 86 | 457 |
| Tree | 0 | 0 | 0 / 0 | 84 | 86 | 456 |
| Lexical | 12 | 12 | 0 / 0 | 88 | 92 | 477 |
| Semantic | 6 | 6 | 0 / 0 | 83 | 91 | 624 |
| Relations | 18 | 0 | 0 / 18 | 95 | 76 | 667 |
| Delegate | 0 | 0 | 0 / 0 | 77 | 72 | 381 |

This separate follow-up used 1,151 new chat calls (557,772 input, 12,230 output tokens), 270 fresh vector queries (5,076 tokens), 3,502 credits and 165.30 online seconds. None of that work is in the main table.

**The relation advantage depended on presentation.** The same 18 workflow menus contained services 8, 3 and 43. In the original order, the model chose producer 3 followed by consumer 8. With 3 shown before 8, it chose only 8 on all 18 requests. The executor blocked the missing input. The same six losses occurred in each order, while semantic search stayed at two successes per order and immediate delegation stayed at zero. Relation expansion moved from four wins per order over semantic search to two losses per order. It still retrieved both endpoints in 18 cases. Fixing the dependency locally would have recovered these 18 in the separate offline diagnostic. The two configurations cannot distinguish copying the worked example from general sensitivity to position.

**Tree counts remained strong.** With the swap, the tree still delivered 27/27 using 81 credits and 27 chats. Immediate delegation fell to 20/27 using 85 credits and 27 chats. The tree saved two, zero and two credits by order, so one order tied on credits. It remained faster in all three. Only the restricted rule shortcut met the strict saving test in both presentations at 100 entries. The child rescued zero answers after 50 explicit declines in the follow-up and reversed 25 correct refusals. After 183 incompatible plans it recovered 57 answers.

The pairs below are **gains / losses after the swap** on 27 matched requests per cell. The last column counts correct refusals. Unchanged totals can conceal changes in both directions.

| Route | Restricted | Open audit | Counts | Workflow | Unavailable |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rules | 0 / 0 | 2 / 4 | 4 / 0 | 0 / 0 | 2 / 1 |
| Full | 0 / 0 | 2 / 2 | 1 / 0 | 4 / 4 | 2 / 0 |
| Tree | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 2 / 0 |
| Lexical | 0 / 0 | 0 / 0 | 5 / 2 | 0 / 0 | 1 / 0 |
| Semantic | 0 / 0 | 0 / 0 | 6 / 0 | 0 / 0 | 2 / 0 |
| Relations | 0 / 0 | 0 / 6 | 6 / 3 | 0 / 18 | 2 / 0 |
| Delegate | 0 / 0 | 3 / 7 | 0 / 3 | 0 / 0 | 2 / 0 |

The 6,615 follow-up credits reconcile to 3,502 spent and 3,113 unused. Elapsed time was 381.77 s, including 29 engine starts totaling 114.69 s. The entire 4B main batch and this follow-up used 5,934 chats and 1,350 query embeddings for 17,355 credits. This sum is for accounting only. The index, pilots and incomplete 9B cohort remain separate.

## Scope of the evidence

This is a Phase 3 comparison of **discovery with fixed members**. There is one requester and a fixed child with the same local Qwen3.5 4B chooser. The four synthetic service providers never change. What grows is the number of service registrations. Extra registrations include similar descriptions, time-limited variants, partial workflows and forbidden offers. The experiment neither removes participants nor changes their votes. [Staffing](../docs/ORGANIZATIONAL_ADAPTATION.md), new service creation, historical feedback, cross-node execution and trust are separate questions.

The same nine public overnight rosters supply PV, RL and PVRL scopes at three roster sizes. Each has five requests. Restricted and open use identical words with different permissions. The other requests ask for counts in everyday language, a release decision that needs two linked services, or unavailable payroll costs. One order at one size has 36 answerable requests and nine negative controls per method. The same requests occur at four sizes in three publication orders, giving 432 answerable cases and 108 negative controls per method. These are repeated observations on nine inputs.

| Registrations | Eligible open PV | Eligible open RL | Eligible open PVRL | Restricted | Distinct texts indexed so far | Index calls | Index tokens | Index service seconds |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 9 | 8 | 5 | 1–2 | 8 | 1 | 170 | 2.31 |
| 1,000 | 86 | 80 | 63 | 1–2 | 99 | 4 | 2,247 | 2.94 |
| 10,000 | 781 | 767 | 608 | 1–2 | 916 | 30 | 20,954 | 6.96 |
| 100,000 | 7,517 | 7,564 | 5,848 | 1–2 | 7,630 | 240 | 175,210 | 55.88 |

The index covers the union of the permitted descriptions across scopes. Identical texts share a document vector. Separate cards retain their own provider, scope, access and links. A document vector cannot grant execution rights. The counts in the last four columns are cumulative. Adding them down the column would count earlier construction more than once.

**Choosing a valid endpoint matters.** The chooser sees a request and public descriptions, never the roster, expected answer or gold IDs. The executor runs the interval expert on the specified scope. A separate occupancy calculation checks its output. All nine test requests for a release signal happen to require BLOCKED. Getting that word by using an incomplete service earns no credit. The tests also exercise a CLEAR result. This task measures whether the chooser can assemble an appropriate workflow. It does not test the model's ability to infer schedule safety.

**The baseline reuses the network example's scope predicate.** The smaller [network trial](rule_discovery.py) sent requests to all qualifying providers. Here the rule route stops after three qualifying audit offers. For the original restricted audit it calls the first approved service directly. An open request still needs a chooser because the same tag and check codes can describe different outputs. The ledger charges the simulated search and execution. These credits cannot be compared directly with the network trial's zero-credit offers.

We reran `python -m examples.rule_discovery --dispatch` on local loopback against the original four providers. Tag-only discovery attempted 36 candidates. Adding the rule scope cut that to 15, removing all 21 extras and missing none. Both produced the same 15 verified receipts for nine rosters. Each used 36 directory requests. Subsequent dispatch traffic fell from 51 to 30 requests. That check is independent of the seven-arm experiment.

## Measurement details

* **Call ceilings** are two chat turns, one query embedding, two directory operations and two executed components per request. Each costs one integer test credit. The seven-credit cap is the same even when a method takes a shortcut. Two credits are reserved for the child. A transfer carries the child's work back to the parent without charging it again. Unsettled work remains in actual cost.
* **First** means before fallback. For immediate delegation the child is the only decision. The child uses a wider balanced search and receives the same original request. An explicit refusal, incompatible plan, bad response, empty menu or oversized menu can trigger one fallback. There is no second chance based on the answer key. The child settles delivery of a usable recommendation or refusal. That settlement does not certify answer quality.
* **Recall@3** averages the share of relevant endpoints in the chooser's up-to-three ranked cards on answerable cases. The CSV separately records the first three cards in presentation order, a complete path anywhere in the menu and a complete path in the ranking. On a full listing the first three published cards are not a search ranking. A blocked first menu has zero recall. A refused request can still contain a ranking.
* **Wrong selection** counts a wrong plan or an invalid index, including an incompatible pair caught before execution. The overall denominator includes all requests. The unavailable-only rate uses just the negative controls. An error, timeout or oversize menu never counts as a correct refusal. Completion is measured only on answerable tasks. The combined score includes correct refusals.
* **Online seconds** sum measured lookup, serialization, decoding, model calls and execution. Child times are subsets of those totals. Model loading outside requests, memory waits, catalog construction, index preparation, kernel bookkeeping, scoring and disk journaling are separate. The query and chooser stages share no model state. A fresh query is sent and charged for each vector route and case. No cache credit is assumed.
* **Preparation** records the first construction of each shared catalog and its scope menus. Extra reconstruction after a clean restart is included in wall time. Shared index construction has a separate request, token and time record outside the per-task ledger. A test credit is an operation count, with no conversion to money.
* The **12,288-byte** input guard is applied to compact UTF-8 message JSON before dispatch. The full arm never silently drops cards. Over-limit listings consume a lookup but no first chat turn. They remain failures at the first stage even when a narrower child later succeeds. This limit is an experimental cost control, not the native maximum context of the model.

## Pilot and local runtime

The recorded 4B chooser used the local Qwen text weights with the Ollama-bundled llama-server build `b1-868803eb5`, Vulkan, one slot, a 16,384-token context and at most 64 new tokens. Thinking and prompt reuse were off. Temperature was zero. Weights and backend identifiers, prompt settings and charge totals are in the two run manifests. Each repeated child request within a given case returned the same choice across routes.

The host approached its memory commit limit during the main run. An adjustment to the local process guard released the idle engine before the next dispatch, then checked the runtime identity on reload. It changed no search, prompt or scoring setting. The main manifest retains the original source hashes and the guard adjustment. The follow-up manifest includes the later, opt-in swap parameter. The original run replays with swapping off. Both journals and CSV exports were verified with no missing inference receipts.

Two complete **9B** pilots used a different roster, different wording, order 2 and the same 140 matched trials. After the plain pilot, the [decision rule](../docs/CR01_PROTOCOL.md#cases-and-catalog) allowed one change to the shared prompt. A document-to-chart example illustrated how to name a required producer, use one service and decline an unsupported task. This was the only variant compared on the two complete pilots.

| Pilot | Solved / 112 | Workflows / 28 | Wrong if absent / 28 | Chat calls | Input + output | Query calls / tokens | Credits | Online s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Plain | 60 | 0 | 10 | 166 | 71,016 + 2,927 | 40 / 656 | 492 | 63.47 |
| Illustrated | 67 | 5 | 0 | 177 | 104,708 + 1,783 | 40 / 656 | 508 | 37.07 |

All formal arms use the illustrated version. More input and more calls bought better coverage in the pilot. The first pilot incurred cold runtime overhead. The timing difference between pilots is not evidence that examples speed up inference.

Before these pilots, an interrupted process and a server allocation error left two incomplete setup runs. They produced 38 complete trial records with 132 posted credits. There were 44 returned chats (13,522 input and 1,341 output tokens) and 10 returned query embeddings (164 tokens), including one from an incomplete trial. One vector dispatch and one chat dispatch had no usable receipt. Their token usage is unknown. Neither was resent from its journal. These setup records and both pilots are excluded from the formal scores. The document index was built once and is reported separately.

**Separate, incomplete 9B cohort.** Recurring host commit pressure stopped the 9B run partway through catalog 100, order 0. The 117 complete rows posted 407 test credits. Their 143 chats used 68,734 input and 1,409 generated tokens. A further chat returned 439 input and 12 generated tokens for a trial that never closed. All 1,080 query requests had already been made (20,304 tokens). Only 34 were associated with closed rows, leaving 1,046 outside those credit totals. The 144 chats took 25.80 seconds and the queries took 24.90 seconds. The partial rows and journal are retained separately on the test host. They are unsuitable for comparisons across methods or model sizes.

The **4B** runtime check used only catalog 100, order 2 and the separate pilot roster. It returned 21/28 answers and 0/7 correct refusals. Its 41 chats used 20,343 input and 435 generated tokens. Ten queries used 164 tokens. The check used 133 credits and 11.09 online seconds. No thresholds or prompts changed. The full 4B batch started with an empty ledger and new query requests. Only the immutable MiniLM document index was shared.

## Presentation order check

**Exploratory follow-up specified after catalog 100.** In the main run all 18 successful local relation workflows at that size placed the producer second and consumer first. This coincides with the numbered illustration. To test that result without changing which services were retrieved, swap the first two displayed cards in each chooser menu, including the child, and rebuild the input references. Leave the direct restricted rule shortcut unchanged. Never swap query or graph seeds before retrieval.

Repeat all 45 requests at size 100 in all three publication orders and all seven arms. Use fresh query and chat calls, the same providers, illustrated instructions, seeds, limits and seven-credit budget. Track the 945 new rows separately. Check that the permitted sets, shortlist memberships and menu coverage are unchanged before comparing results. Compare relation workflows with immediate delegation and pure semantic ranking within each order. Report all gains and losses on matching keys, including other task families. A direction that reverses after this swap is position-sensitive. The test cannot isolate imitation of the prompt example from a more general position preference.

## Reproduction

Join the exported rows on `size`, `order` and `case` when comparing routes. Include `route` when matching the position check. Card IDs in `first_menu`, `first_rank` and `first_path` are separated by a vertical bar. The `final_` columns describe the same decision if no handoff occurred. A blank recall has no relevant endpoint. The first three displayed cards and the first three returned by the chooser have separate recall fields. `score` is the sum of `solved` and `refusal`, which cannot both be one. The `child_` fields and `unsettled` are already included in their respective totals.

Use Python 3.11 or newer from the repository root. The scripts use the standard library. To recompute the exported scores and costs without a running model, run the following commands.

```console
python -m examples.cr01_report --table
python -m examples.cr01_report --by size --table
python -m examples.cr01_report --by stratum --table
python -m examples.cr01_report --by family --compare delegate --table
python -m examples.cr01_report --handoffs --table
python -m examples.cr01_report --handoffs --by family --table
python -m examples.cr01_report --compare delegate
python -m examples.cr01_report --compare rules
python -m examples.cr01_report --audit
python -m examples.cr01_report --positions examples/cr01_position_metrics.csv --by family
python -m examples.cr01_report examples/cr01_position_metrics.csv --audit --swap-first-two
python -m unittest discover -s tests -p "test_cr01_*.py"
```

The public audit reconstructs the catalogs, eligibility, byte limits, non-vector menus, graph expansion from the semantic shortlist, selected tools, scores and charge arithmetic. It cannot recover the original neural rankings, prove a provider really ran or measure time again. The local journal and original index additionally support exact request, receipt, ranking and SQLite ledger replay without calling either model.

### Repeat with local models

Start a loopback Ollama service with [`qwen3.5:4b`](https://ollama.com/library/qwen3.5:4b) and [`all-minilm:22m`](https://ollama.com/library/all-minilm:22m) already installed. The scripts check local tags and do not download weights. Use fresh output directories. The first command builds the shared semantic index.

```console
python -m examples.cr01_vectors reports/my-index --model all-minilm:22m --size 100000
python -m examples.cr01_vectors reports/my-index --verify-only
python -m examples.cr01_experiment reports/my-run --index reports/my-index --model qwen3.5:4b --illustrated
python -m examples.cr01_experiment reports/my-run --index reports/my-index --verify-only
python -m examples.cr01_report reports/my-run/metrics.csv --audit
python -m examples.cr01_report reports/my-run/metrics.csv --by family --table
```

The generic command uses Ollama for both models. To use the measured two-stage configuration on Windows, supply the locally installed server, model store and backend paths. The example below uses PowerShell and assumes the model store is set in `OLLAMA_MODELS`. Replace that value with the actual store if necessary. A separate loopback process runs the checked Qwen text weights. It closes at the end of the run. Only use a trusted executable and backend library.

```powershell
$library = Join-Path (Split-Path (Get-Command ollama).Source) 'lib\ollama'
$engine = @('--llama-server', (Join-Path $library 'llama-server.exe'),
            '--models', $env:OLLAMA_MODELS,
            '--backend', (Join-Path $library 'vulkan\ggml-vulkan.dll'))
python -m examples.cr01_experiment reports/my-staged --index reports/my-index --model qwen3.5:4b --illustrated @engine
python -m examples.cr01_experiment reports/my-staged --index reports/my-index --verify-only
python -m examples.cr01_experiment reports/my-swapped --index reports/my-index --model qwen3.5:4b --illustrated --sizes 100 --swap-first-two @engine
python -m examples.cr01_experiment reports/my-swapped --index reports/my-index --verify-only
python -m examples.cr01_report reports/my-staged/metrics.csv --positions reports/my-swapped/metrics.csv --by family
```

For a small trial add `--pilot --orders 2 --sizes 100` with a different output directory. To repeat the plain pilot, omit `--illustrated` and pass `--plain` to the report audit. To resume a clean interruption, use the original directory and index with `--resume` in place of the model, prompt, size, order and pilot flags. Keep the same engine options. An uncertain dispatch blocks resumption. Preserve its journal for reconciliation. A resumed run reuses individual receipts, never results from unrelated cases. Raw journals, vectors and model text stay under ignored `reports/`.

## 中文说明

本实验固定请求方、子桌、四个合成服务提供方、排班表、权限和总预算。每张表有五种需求，九张表在四档目录和三个发布顺序下复测。目录增大代表服务登记变多，不代表增加了有效专家。缩编、投票权和长期经验复用另行验证。

每条任务最多花 7 个测试 credits。先看候选和模型排名能否覆盖完整能力，再看实际执行是否符合独立评分。无解误选单列。全量超出 12,288 字节上限时，首轮记失败，不截断目录。子桌补救成功只计入最终交付。索引构建、预试和正式运行分开核算。

### 哪些情况值得先检索

**受限审计直接用规则。** 原有四个提供方中，权限和输出已经确定的 108 次审计全部通过，零模型调用，花费 216 credits。直接委派也全部通过，用了 108 次对话和 324 credits。

**开放审计优先试树形目录。** 在 108 个有多种相似服务的请求中，树形交付 87 个，直接委派交付 68 个。多交付 19 个，增加 19 credits 和 2 次对话。千项目录中多交付 9 个，三个发布顺序各多 3 个。全量展示在千项目录的计数任务上有用，交付 13/27，直接委派 3/27。到万项和十万项时，216 次非受限全量展示全部超过实验字节上限，最终结果与直接委派相同，多耗 216 credits。

**百项目录的计数任务适合树形检索。** 主实验和交换前两项的复验都交付 27/27，各用 27 次对话、81 credits。直接委派分别为 23/27、84 credits 和 20/27、85 credits。树形交付优势保留，复验有一个发布顺序只打平费用。若要求每次换序都少扣费、少委派、推理次数不增、耗时更低且质量不降，两种呈现下都达标的只有受限审计的规则直达。

**语义召回和关系扩展需要分开看。** 语义相较纯词面，前三项召回提高约 1.9 个百分点，最终少交付 26 个，多花 589 credits。万项和十万项目录里的计数改善都集中在同一张表。百项目录中的关系扩展能找齐 18 条组合路径。只交换候选前两项后，模型把这 18 条都选成了缺少前置步骤的单项，实际交付从 18/27 降到 0/27。语义组两次均为 6/27，词面组两次均为 12/27。千项及以上各组都未能完成组合任务。现有证据不足以默认启用向量检索或关系扩展。

**先区分拒答与接口错误。** 六个先检索组共触发 1,354 次追加委派，花费 3,221 credits。首轮明确拒答后再委派 672 次，补回 2 个答案，却把 51 次正确拒答变成误选。接口不兼容后再委派 439 次，补回 97 个答案。直接委派组有 81 次已看到完整组合，实际成功为零。离线按已声明的依赖补齐可见前置服务可修复其中 80 次，这些模拟结果不计入正式得分。下一步应先核对输出类型、覆盖时段与依赖，再决定是否请求子桌。

### 统计口径与复算

[主实验逐条记录](cr01_metrics.csv)含 3,780 条，合计 4,783 次对话、1,080 次向量查询、13,853 个测试 credits。对话输入 2,802,224 tokens，输出 51,519 tokens，向量查询使用 20,304 tokens。在线处理合计 719.42 秒，含等待、重载与落盘的整批耗时为 1,504.70 秒。[换位复验](cr01_position_metrics.csv)另计 945 条、1,151 次对话、270 次向量查询和 3,502 credits。共用的本地索引首次构建另计 240 次请求、175,210 tokens 和 55.88 秒。两批都用本机 Qwen3.5 4B 和 MiniLM。9B 因内存压力只完成 117 条，已单列留存，未补入 4B 数据。测试 credits 是项目内部计量单位。

[七组主表](#selection-and-delivery)的两列召回值依次看首轮展示的前三项和模型排出的前三项，计算覆盖的有效服务比例，每组按 432 个有解请求取平均。完成率看有解任务最终交付，误选率用全部 540 个任务作分母，无解误选单独看 108 个负例。正确拒答不算交付。每次额外委派都计入该组消耗。九张合成排班表复用了相同的权限、请求和成员，三种发布顺序不能当作三批独立样本。

在项目根目录执行 `python -m examples.cr01_report --by stratum --table` 查看逐档逐类指标，执行 `python -m examples.cr01_report --handoffs --table` 查看追加委派的成本。用 `python -m examples.cr01_report --positions examples/cr01_position_metrics.csv --by family` 查看换位后的逐项得失。[完整复现命令](#reproduction)包含原始账本重放、公开结果复核和本机模型运行步骤。

离线交互页可用 `python -m examples.cr01_view reports/cr01.html` 生成。打开文件后点击右上角“中文”，选择目录规模、任务、发布顺序、观察组和对照组。选择“100”和“组合任务”可直接查看换位复验。再次导出请使用新文件名。

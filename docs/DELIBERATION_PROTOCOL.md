# Does listening improve a decision?

This protocol fixes the comparison before local inference. It extends the [five-seat experiment](CONSULTATION_THEORY.md#results-with-advisory-groups). Positions are now elicited from a model. A member can change its view after hearing other members. See [results and reproduction](../examples/discussion_results.md) for the measured runs.

## Inputs and independent score

Make 12 pairs of synthetic rosters. One in each pair is safe to release and one needs revision. Each pair targets exactly one boundary involving worker or room overlap, a gap below eight hours or continuous work above eight hours. Vary the amount of surrounding work and whether two reports have to be combined. Include overnight shifts. Use the same 24 rosters under two information conditions.

* **Shared.** Every seat can inspect every shift from the start.
* **Distributed.** Each seat sees the common roster and just its own additional shift. A first opinion is provisional on the facts visible to that seat. Some conflicts need facts held by two different members.

A separate hourly occupancy calculation examines the complete roster. A second implementation using intervals must agree before the run. Either a positive overlap or a violation of the rest or continuous-work rules means **revise**. No finding means **release**. Scoring uses the full information truth in both rounds, including when a seat lacks relevant information. The oracle, pair ID, intended violation and scores are absent from prompts. An opinion is a binary recommendation and a short public reason. Factual correctness of the reason is a separate question.

## Procedures and controls

A through E receive different review emphases. Each call starts fresh. In every panel, elicit all five private first opinions before revealing any of them. Do not let later speakers in round two see earlier replies from that round. Record the five provisional positions even if a majority is already clear. The first poll cannot close the issue. Compute the result of stopping there by applying the same rule to those positions.

| Procedure | Material in the second request besides the member's first opinion | Final authority |
| --- | --- | --- |
| Direct | All shifts and four peer opinions | Five original members |
| Required delegation | Same material plus first-round tallies of AB and CD | Each pair must ratify the action. Two representatives and E form the parent. |
| Advisory | Same material and same first-round tallies as delegation | Each pair records an advisory vote on the action. All five keep their final votes. |
| Private recheck | Original facts only, no peers | Five original members |
| Evidence only | All shifts, no peers | Five original members |

Each procedure makes its own real calls. Use the same seeds across arms for a given round and seat. Rotate execution order across cases. Report any first-poll mismatches. Compare the effect of binding approval separately by applying both rules to the **same** five recorded recommendations. These arithmetic comparisons incur zero additional model calls.

Both actions are specified in advance. Propose whichever action the final five recommendations favor, without consulting the oracle. A vote agrees if that member recommended the proposed action. Ratify through the SQLite kernel on this exact text. A majority for revision can therefore be an explicit decision. A blocked release never earns credit as a correct rejection. Under required delegation, a pair must be unanimous for the proposed action. Split or opposed pairs leave the parent waiting. In the advisory arm, save actual pair ballots on the final motion with `observe`. First-round tallies in the prompts are provisional. Do not present the final group votes as information available earlier.

A malformed or truncated response counts as work. Do not infer a negative vote or silently buy a retry. A missing required recommendation leaves that poll undecided. An uncertain network dispatch must stop the run for inspection. Reuse receipts when resuming. Never silently resend an uncertain call.

## Resources and model capability

Every panel gets a ceiling of 10 calls, 10 local credits, a 4,096-token context per call and 128 generated tokens per call. One returned turn costs one credit, even if its recommendation fails validation. Include work pending settlement and sum independently funded advisory groups exactly once. Record provider input and generated token counts, observed cache counts if reported, elapsed request time including load, and actual ballots separately. Equal ceilings allow different realized lengths. A one-round stop uses only the first five calls.

Use temperature zero and request thinking off for panel calls. Check the installed local model digest and available thinking controls. Keep only the public answer and usage. A separate full-information single-call baseline uses the same short limit. A second single-call diagnostic may spend up to the ten calls' combined generation allowance on reasoning if the model supports it. These baselines test whether a well-informed member can solve the task alone. They are outside the five paired procedures. They cannot see extra records in a real deployment without permission.

Use the installed 9B model first and repeat on the same issues with the installed 27B model. The two models belong to one family. Five calls simulate roles and do not confer five independent owners or independent error sources. Use no remote inference services.

## Criteria for an extra round

Report correct decisions, wrong decisions and unresolved issues over **all** cases, plus correctness conditional on resolution. Separate unsafe releases from unnecessary revisions. Show both directions of individual changes, majority corrections and regressions, and the first and second poll under each procedure. Compare the observed cost of stopping with the marginal cost of continuing.

For each model and information condition, call a round a quality gain if it adds correct decisions without increasing wrong decisions or unsafe releases. To attribute a gain to peer opinions, also require improvement over both the private recheck and evidence-only controls. Check the direction on both model sizes before describing it as repeatable. Inspect shared versus distributed evidence, first-poll unanimity, and the need to join reports. Never treat unanimity as proof. Report ties, harms and the cost of mandatory approval. A procedural requirement may justify a review independently of measured accuracy.

Repeated views of one roster, nearby variants and calls to one set of weights are dependent. Report counts and paired changes. Avoid population-level claims, estimates of human persuasion, automatic deployment or financial estimates from local credits.

## Additional routing check

This check was added during the first 9B batch, before the 27B repetition. It is exploratory. All procedures still run to completion.

Replay three hypothetical paths for owners who have discretion over the final roster. First, stop at the direct poll. Second, let a unanimous first poll end the issue and have the others discuss. Third, always pool missing facts on distributed issues, without sharing opinions, and use the second path on shared issues. Use only the information condition and first positions to route. Count the selected turns and report wrong releases and unnecessary returns. A missing opinion never establishes unanimity. These estimates come from already measured prefixes, so they add no charges. This diagnostic cannot remove anyone's required approval.

If a wrong decision costs `W`, an unresolved decision costs `U` and the additional work costs `C`, the observed benefit of continuing is `(wrong_before − wrong_after) × W + (pending_before − pending_after) × U − C`. Owners can split the first term into different loss weights for unsafe releases and needless revisions. The experiment reports each count without assuming those weights. For fully specified roster rules, a local audit is also available before any inference.

## Follow-up on verifiable claims

This addition follows inspection of a first-round answer on roster 02 during the 9B run. A recommendation to revise can be correct for a false reason. Keep those earlier results. Use the same 24 full rosters and the generalist's first-turn seed for two extra diagnostic requests per roster and model. Limit each to one short call, with thinking off and a 128-token generation ceiling. Alternate their order.

1. Replace the three-letter encoding with named shift fields and keep the short public reason. Compare raw decisions with the compact, fully informed single-call baseline.
2. Keep the named fields and request a specific rule and shift identifiers in place of prose. For a conflict require a real overlapping pair, the endpoints of an actual rest gap, or a continuous block over eight hours. For release require an empty witness and no violations on the full roster.

Charge each diagnostic one model credit and one rule-checker credit. The checker votes on the action alone in the first condition and also requires correct evidence in the second. A missing or rejected response leaves the two-seat issue pending. Report raw correctness, correct recommendations lacking valid support, ratifications and cost separately. A changed prompt and output schema are a joint intervention. This follow-up cannot measure how many original free-text reasons were correct or change any panel verdict. The standalone rules already solve the fully specified audit at zero model calls.

## Reading the results

The second round is synchronous. Each role reads four public arguments once. In a delegated or advisory run it also reads the same pair tallies. The SQLite votes ratify the new recommendations. The kernel can close a motion before all favorable votes are needed, so counts of recorded recommendations and formal ballots can differ.

The optional `--changes` analysis was added after observing the 9B results. It separates missing replies from changes of mind, counts which decisions a binding pair would hold, and checks both sides of each one-hour boundary within each view. There are 12 distinct pairs, each seen twice. If a partial run includes just one side, the pair is marked incomplete. A pair with both rosters present and an unresolved decision is pending. Neither counts as a pair solved.

See the [theory of a second vote](CONSULTATION_THEORY.md#when-voters-can-revise-their-positions) and [local reasoning controls](MODEL_CAPABILITIES.md).

## Prospective check of initial disagreement

This check was specified **after** both main batches and **before** drawing any new model responses. With shared information, direct discussion and advice each improved by one correct decision on the four split 9B issues and the one split 27B issue. The two sets of issues did not overlap. Test this condition on new inputs.

1. Generate four new blocks of 12 pairs, all with shared information. Reuse the boundary templates. Change shift IDs, identities, ownership, order and absolute hours, preserving the one-hour difference within each pair. For block `b` from 1 through 4, add `10000 × b` to the original seeds. Draw a common offset from 1 through 23 hours per pair before shuffling. Number the 96 new rosters 25 through 120. These are sensitivity tests on related templates.
2. Collect only the five first positions on **every** new roster for each model. Charge 480 calls and 480 credits per screen. A trigger requires five valid recommendations with at least one vote for each action. A missing vote is a separate condition. Never select using a score, the second round, or a model's explanation.
3. If either model triggers on either side, retain **both** sides of that pair for **both** models. Freeze that set from the two screen files. Run all five procedures again from scratch on that set, including the first opinions. Keep seeds, budgets, prompts, roles and controls from the main study. Do not charge the screen to one particular procedure. Do not add single-call baselines. Count mismatches with screening and keep every selected issue.
4. For each procedure, apply the original quality and peer-gain tests on each model's own **screen-defined split cases**. Count it as a replication of the direction only if the same procedure meets those tests for both models. An empty group gives no evidence. Also report the intersection of the split cases, results on the common selected set, and how many pairs are correct on both sides. Distinguish the same trigger from improvement on the same issues.

This experiment tests an observable reason for optional review. No trigger relaxes mandatory approval. Retaining the matching roster allows a check for a constant release or return policy. This selection deliberately enriches disagreement and cannot estimate accuracy on the original distribution.

## 中文摘要

同一批 24 张合成表分别采用信息共享和信息分散两种条件。每组五名成员先独立表态，再按各自能看到的材料复查。直接表决、强制委派和咨询模式之外，增加独立复查和只汇总事实两组对照。每组上限均为 10 次调用、10 个本地 credits，逐次记录实际用量。

用独立的逐小时规则评分。允许明确批准“退回修改”，未决单独计数。只有比首轮、独立复查和只汇总事实都多作出正确决议，而且没有增加错误和危险放行，才把收益归给其他成员的意见。再比较两种模型规模下的方向。五个角色共用模型，实验无法代表真实人群的独立性。

主实验之后，另造 96 张共享信息的新表复验首轮分歧。每个模型先独立筛查全部新表，任何一方出现完整分歧票就保留该表和匹配表。两种模型在同一批保留的表上重新跑齐五组。按各自筛查时已有分歧的题分别判断收益，并检查共同分歧题和完整配对。筛查费用另列。

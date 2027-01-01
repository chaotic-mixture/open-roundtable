# When can another roundtable improve a decision?

[中文摘要](#中文摘要) · [Project charter](../PROJECT_CHARTER.md) · [Open questions](DECISIONS_AND_OPEN_QUESTIONS.md)

This is a testable proposal for one class of decisions. The charter leaves the choice of participants, voting rules and resource policy open. Here the requester supplies an ordered list of conditions that can be checked on a proposed answer.

## Separate three effects

Suppose a planner has a feasible answer and a finite menu. Another member can contribute by finding a better answer outside the menu, correcting the ordering inside the menu, or checking whether the answer should be used at all. Relaying the same choice through a child table can change the budget and the voting procedure even when it leaves the choice unchanged.

For example, two members supporting a proposal and one opposing it form a majority at a flat table. Put the two supporters in a child table, give that table one parent seat and keep the dissenter at the parent. The same individual preferences now yield a tie at the parent. When evaluating delegation, hold the information, work and decision rule fixed where possible. Measure the schedule, the ballots and the cost separately.

### What would make a call worthwhile?

The decision to compute more has its own cost and uncertain outcome. This follows the metareasoning question studied by Russell and Wefald and by Hay and colleagues. The specific scheduling bound below is a deterministic test for this project. [Principles of Metareasoning](https://iiif.library.cmu.edu/file/Newell_box00014_fld01011_doc0001/Newell_box00014_fld01011_doc0001.pdf) · [Selecting Computations](https://proceedings.mlr.press/r10/hay12a.html)

Suppose an owner can express all outcomes in one utility scale. Let X be the decision they would use now, Y the decision they would use after review, and C the cost of the review including delay. A risk-neutral owner who may decline an inferior proposal would ask when

$$
\mathbb E[U(Y)-U(X)\mid E] > \mathbb E[C\mid E],
$$

where E is the evidence available **before** the call. Y must include the fallback actually used after a timeout. This comparison needs a specified utility, a distribution of outcomes for similar cases, and an account of the outside option. A bound showing no possible improvement makes a positive-cost call unnecessary for that objective. When a review is required for independent assurance or legal approval, that assurance has separate value.

The prototype keeps flags, changed shifts, local credits and elapsed time in their own units. It can identify a strict priority gain, a no-gain review or an unresolved search. An owner still needs to decide whether a particular improvement justifies its cost. A change from `[false,true,true]` to `[true,false,false]` is an improvement under the declared order despite meeting fewer conditions. The same change can be undesirable under a different decision rule. [Reference on hierarchical objectives](https://docs.gurobi.com/projects/optimizer/en/current/features/multiobjective.html)

## A stopping rule for ordered priorities

Let F be the nonempty set of schedules satisfying the hard rules. For each schedule x let b(x) be its vector of true/false preferences in priority order. A true flag beats a false flag at the first difference. The requester must explicitly choose that order. For example, keeping a pickup deadline can outrank any number of lower-priority requests. Count changed shifts separately.

The planner knows a feasible schedule x. To bound what else could happen, drop worker and room interactions and allow each shift any start within the week that preserves its duration. For each condition in order, restrict its shift's remaining start hours to those meeting the condition if any exist. Otherwise record false and leave that shift's domain unchanged. This produces an upper bound U.

Each condition reads only one shift. The relaxed domain therefore remains a product of independent start sets. At each step, a nonempty restriction retains exactly the starts attaining the best flag available with the preceding choices. An empty restriction proves that flag impossible under those choices. Induction gives the best relaxed vector. Since the relaxation contains F, every feasible vector is at most U. If b(x) equals U, an additional search cannot improve its priority vector. This says nothing about the smallest possible number of shift changes or the meaning of uncoded text.

When a gap remains, inspect the priorities from first to last. Keep the current schedule as a witness. A true flag needs no new search. For a false flag, ask whether a hard-feasible schedule can meet that condition together with every earlier true condition. An earlier false flag was already ruled out under a weaker or equal set of requirements, so it cannot become true here. A witness strictly improves the vector, even if it sacrifices later flags. An exhaustive negative result fixes this bit at false. A node limit leaves the bit undecided and ends the review.

After each decided bit, the witness has the best attainable prefix of that length. This follows by induction from the two possible outcomes of the feasibility query. At interruption the witness is still feasible and at least as good as the starting vector. A complete prefix proves optimality of the flags subject to the hard-rule solver's correctness. The independent hourly checker can reject a bad witness. Checking a positive example alone cannot establish that an alternative is impossible.

Counterexample to unconditional escalation: two shifts fixed to the same room at the same time can each retain their start in isolation. The relaxed upper bound permits both. Hard feasibility prevents the second success under the first. A gap in the bound is a reason to investigate, with no guarantee of improvement.

## What a credit measures

A work message consumes local test credits. Funding a child reserves part of the parent's balance. Settlement posts an inclusive delivery and returns unused credits. In the ledger of a funded root, with no transfer outside the tree, the following quantities must agree.

1. Root balance plus posted root costs plus outstanding child reservations.
2. Sum of available balances throughout the tree plus the costs of all work messages, excluding parent deliveries.

To see why, expand each open reservation into its child's balance, work and further reservations. Replace each settled delivery by the work it includes. The unused part of a settled allocation has already returned to the parent. Counting both the delivery and its source messages overstates consumption. Counting only delivered work understates it during a pause. For a subtree read after settlement, add the amount returned to its parent on both sides.

Both totals include the root balance. Changing just that balance shifts both totals equally. For new roots the kernel also records the opening grant and every subsequent deposit separately. Their sum must agree with the two totals. A child uses its fixed allocation for this third comparison. Historical roots without a recorded opening remain reconstructible, with their original funding unknown. The ledger cannot show whether someone consistently rewrote all three accounts. The owner can supply a separate expected total using `account --expected-credits`.

## Paired experiment design

Define the comparison before running the new batch. All four modes start with the same ranked repair and receive a maximum of three credits. A planner costs one. A search specialist costs one. An independent hourly reviewer costs one. The two additional roles are deterministic programs. No model calls are required.

| Mode | Work | Question |
| --- | --- | --- |
| Ranked | Original candidate ranking | How good is the starting plan? |
| Direct | Planner, prefix search and reviewer at one table | What changes with extra expertise? |
| Delegated | Same searcher and reviewer at a funded child | What changes with the hierarchy? |
| Selective | Delegate only below the relaxed upper bound | Which reviews can be skipped without losing priority? |

Use seeds 501–509 with the original two criteria as a historical control. Use fresh seeds 701–709 and 801–809, with three rosters each of 7, 11 and 22 shifts per batch. Apply four profiles to each fresh roster. Compare results within each roster and profile. These are 81 paired cases on 27 distinct synthetic rosters. Multiple profiles on one roster are dependent observations.

| Profile | Priorities, highest first |
| --- | --- |
| Original | Keep A's start, start B before noon. |
| Coupled | Keep A's start, start B before noon, keep C's start, start D on day 1. |
| Exception | Keep A's start, move A exactly one hour later, start B before noon. The second condition conflicts with the first by construction. |
| Fixed starts | Keep the original start of each of A, B, C and D, in order. |

Use 10,000 additional search visits per review, shared across all prefix queries. Repeat with 200 visits to test interruption. Keep the original planner budget unchanged. Rotate execution order. Record first differences, full and partial results, changed shifts, work costs, unresolved reservations, search visits and elapsed time. Timings include local SQLite work and exclude offline verification. Zero visits can still involve computation.

Reject the policy on any invalid witness, regression in priority order, inconsistent credit total, or difference in the proposed schedule or certification status between direct and delegated review. Selective review must match delegated priority and status and spend no more credits. A successful saving requires at least one skipped review. Count an improvement after interruption as a provisional proposal only. Report the number of completed improvements separately.

## Follow-up design after inspecting the first batch

The fixed-start cases often paid to disprove two mutually conflicting starts. On the coupled request for seed 707, the fourth condition ran out of visits. Putting the most restricted shifts first found a witness in a diagnostic run. Treat both observations as development evidence. Test the following changes on untouched roster seeds 901–909 and 1001–1009 with the four fresh profiles above, for 72 paired cases. Use selective delegation, three credits and 10,000 additional visits for each strategy.

1. **Basic** uses the per-shift bound and searches in input order.
2. **Pairs** tightens the bound by looking for incompatible pairs of start domains.
3. **Tight first** keeps the original bound and orders the constrained shifts by the number of available starts, retaining input order on ties and among unconstrained shifts.
4. **Combined** applies both changes.

For the pair check, two shifts sharing a room or worker need nonoverlapping intervals. When they share a worker, a gap of less than eight hours forces the entire span into a single work block. Allow that pair in the relaxation if the span is at most eight hours. A third shift might fill a short gap, so rejecting every gap shorter than eight would be unsound. A pair that cannot coexist under even this relaxation rules out that combination of priority flags. Pairwise compatibility alone cannot prove feasibility for all shifts. For example, any two of three one-hour shifts in one room can fit into two available hours.

Previously impossible positives stay impossible when more requirements are added. At each stage, keep a newly filtered domain only if every pair retains at least one possible placement. Thus the first position at which a feasible vector could exceed this bound would require an excluded pair or an empty domain, a contradiction. The bound may still be optimistic because different pairs may rely on different starts of the same shift.

Check every returned schedule, including provisional ones. Reject any priority loss relative to the ranked start, any disagreement between completed priority vectors, or any claim of optimality contradicted by another feasible witness. Count calls avoided, work credits, unresolved cases, search visits, changed shifts and elapsed time separately. A tighter bound should never increase the number of consultations. Search order may improve or worsen the work needed for a given instance and can change which tied witness appears first. Include any increases in disruption or uncertainty in the report.

## A second objective after the priority decision

Two schedules can tie on every flag and move the same number of shifts while placing very different burdens on individual workers. For a start time `s[i]` and its original value `o[i]`, measure the absolute shift in hours `d[i] = abs(s[i] - o[i])`. The following optional policy asks whether any one shift can return closer to its original start without moving any other shift or changing any flag. The original decision and votes remain on record. A different schedule needs its own authorization.

Try each affected shift in input order, testing strictly smaller distances from zero upwards, with the earlier hour first at a tie. Accept the first hard-feasible move preserving the entire flag vector. Repeat until a full pass makes no change or the check budget expires. Count every proposed start tested, including one rejected on a preference. Every accepted step strictly decreases the sum of nonnegative integer distances. No individual distance, number of changed shifts or largest displacement can increase. A full unchanged pass rules out a strictly closer single-shift move. A budget cutoff gives no such guarantee.

This test cannot rule out coordinated moves. Consider two one-hour shifts with different workers sharing one room. Both prefer day zero. Their original starts are 9 and 10. A schedule that swaps them admits no closer single move even though swapping both back satisfies the same flags and saves two hours. Distance from the original is only one proxy for disruption. A smaller distance can still cross a day boundary or interfere with a personal commitment.

Use 907 coupled as a diagnostic only. On fresh seeds 1101–1109 and 1201–1209, compare the unchanged combined decision with drafts after 200 and 10,000 checks, using all four profiles. Keep any undecided cases in the denominator and report them separately. Reject a changed flag, an invalid schedule, a larger distance on any shift, or a shorter run that outperforms the longer run on any shift. Record changes, total displacement, largest displacement, actual checks, elapsed time and the number of unfinished passes. No new paid work message is sent. Only a verified decision with completed priority search is eligible for a draft.

## What does a nested majority establish?

The kernel fixes the roster when discussion starts. A table resolves when affirmative ballots exceed half its seats. An uncast ballot contributes no support. A funded child occupies one parent seat, and every funded child must settle before the parent can vote. Settlement requires a resolved child. The parent seat has its own ballot. The kernel allows a parent to consider a different proposal from the one the child delivered.

Consider the narrower case where every live table votes on **the same explicit proposal text** and all use the rule above. Count each ordinary seat at the level where it sits, replacing each delegated seat with the seats in its child recursively. Call these the leaf seats. The resulting count is a diagnostic. It does not identify distinct people or independent sources. Let a table's margin be twice its recorded yes count minus its number of seats. A strictly positive margin establishes a majority even if some votes are missing.

**Claim.** A resolved root in this setting implies a strict majority of recorded yes ballots among its leaf seats.

For a table without children the two margins coincide. For a table that resolves, every funded child must already have resolved. By induction each child contributes a leaf margin of at least one. Its single representative contributed at most one to the parent's margin. Replacing each representative with its child's leaf seats therefore cannot lower the margin. Repeat until only leaves remain. The argument even covers a representative who did not vote at the parent.

The converse fails. Two supporters at a child can face one dissenter at the parent. Two of three leaf seats support the proposal but only one of two parent seats agrees. If a child fails to resolve, even a parent majority among other participants must wait. A majority on different texts, an unlinked external panel, or a different rule for resolving a child falls outside the claim. Identical wording also does not establish common interpretation or factual correctness.

### Ballot experiment design

For each assignment of yes or no positions to five synthetic participants A through E, compare one flat table with five delegations. Parentheses denote one table in each layout.

| Layout | Structure |
| --- | --- |
| Flat | (A B C D E) |
| Pair | ((A B) C D E) |
| Trio | ((A B C) D E) |
| Quartet | ((A B C D) E) |
| Two pairs | ((A B) (C D) E) |
| Nested | (((A B) C) D E) |

Keep one explicit motion, one credit of work per ordinary seat, and five total credits. Record all five positions as work messages before voting. Vote bottom up, with dissent first, stopping when a table resolves. A settled child supports the identical motion at its parent. An unsettled child blocks that parent's ballot. The declared positions support a separate flat comparison even where actual votes were never cast. The read-only diagnostic must use only actual ballots for its leaf counts.

Compare the SQLite result with independent threshold arithmetic on all 32 assignments for every layout. Reject any inconsistent work total, any resolved root without a recorded leaf majority, any nested approval missing from the flat approvals, or any disagreement with arithmetic. Separate parent votes that fell short from votes blocked by an unresolved child. Report counts of assignments. These counts give no estimate of how often real participants agree or how accurate their decisions are.

### Results on all 192 ballots

The [experiment](../examples/ballot_experiment.py) followed the design saved in local commit `a757825`. Each of the 192 SQLite runs recorded five charged messages. Every outcome agreed with the separate arithmetic check. All resolved roots had a recorded majority among leaf seats. No delegated layout accepted an assignment that failed flat voting.

| Layout | Approved out of 32 | Waiting for settlement | Parent short of votes | Flat approvals lost to settlement | Flat approvals lost at parent |
| --- | ---: | ---: | ---: | ---: | ---: |
| Flat | 16 | 0 | 16 | 0 | 0 |
| Pair | 4 | 24 | 4 | 9 | 3 |
| Trio | 12 | 16 | 4 | 3 | 1 |
| Quartet | 5 | 22 | 5 | 6 | 5 |
| Two pairs | 2 | 30 | 0 | 14 | 0 |
| Nested | 3 | 28 | 1 | 12 | 1 |

For example, in the trio layout, positions `11100` put all three supporters in one child. The child resolves on its first two yes votes and the third supporter never casts a ballot. The parent then records one yes and two no votes. With positions `10011`, the same three declared supporters split across the tables. The child falls short and the parent cannot yet vote. The three credits already spent by the child still count.

**Follow-up question.** Can every participant change the outcome? Hold the other four positions fixed and switch just one participant. Count the number of the 16 possible settings of the other positions where the decision changes. This calculation reuses the outcomes above.

| Layout | A | B | C | D | E |
| --- | ---: | ---: | ---: | ---: | ---: |
| Flat | 6 | 6 | 6 | 6 | 6 |
| Pair | 4 | 4 | 2 | 2 | 2 |
| Trio | 6 | 6 | 6 | 4 | 4 |
| Quartet | 3 | 3 | 3 | 3 | 5 |
| Two pairs | 2 | 2 | 2 | 2 | 0 |
| Nested | 3 | 3 | 3 | 1 | 1 |

With two pairs, E cannot change the final decision. Each pair must approve before the parent votes. Once both have approved and their representatives vote yes on the same text, they already control two of the three parent seats. Giving each seat one vote at its own table can therefore leave a participant with no influence on approval. E might still influence what others propose or learn in a real discussion. Here the motion, positions and representatives' behavior were fixed.

The owner should distinguish a **required approval** from a request for advice. Under these settlement rules the child can prevent the parent from voting. If a previous result is only evidence, the existing `cite` operation adds no seat and requires no child settlement. The next comparison tests a way to preserve unresolved dissent. These measurements do not change the kernel's voting rule.

Run `python -m examples.ballot_experiment` for the full comparison. The [read-only CLI](../README.md#explain-a-vote) shows actual ballots in a saved case.

### Keeping decision rights at the final table

The two-pair result motivates a second comparison. Separate the path that carries information from the rule that assigns decision rights. A table can report how many members supported a motion, how many dissented and how many had yet to vote. It needs no additional seat to share this information. An unresolved ballot cannot be represented as an approved recommendation. The receiving table owns its decision. A snapshot can go stale if the source votes again or revises its proposal.

If the final roster, motion, threshold and members' positions remain fixed, moving discussion into advisory groups cannot change which positions produce approval. Only the final roster votes there. This invariance is a design check. It says nothing about how exposure to dissent might change a person's position. Counting the same person's subgroup vote again in the final total would break the invariant.

Use the same six layouts and 32 assignments as above. In the advisory arm each group holds a separate ballot of all its underlying participants. Each participant posts one charged position at the innermost table where they appear directly. A subgroup reports its current counts before the next table votes, even if the subgroup did not approve. The final table keeps all five voters. Nested advisory groups can therefore add ballots without adding work messages. Count these ballots separately. Keep the five-credit total across independently funded tables. No votes or balances are transferred. Compare actual outcomes with the original delegated arm.

Reject a difference from flat approval, a missing or duplicated observation, any change to the final electorate or any total work charge other than five per assignment. Track both the number of unresolved observations and the number of cases where a final approval coexists with one. Demonstrate that an observation cannot release a required child reservation, carry votes to a different proposal or silently follow later ballot changes.

### Results with advisory groups

The design was recorded in local commit `0d96ae3` before the follow-up. In 192 more SQLite trials every advisory layout gave the same 16 approvals as flat voting. Each of the five positions could change the decision in 6 of the 16 configurations of the remaining four. All layouts used 160 work credits across 32 assignments. Recorded ballots varied because voting ends at a majority and a blocked parent cannot vote.

| Layout | Ballots with delegation | Ballots with advice | Observations | Without group approval | Final approvals with at least one unapproved observation |
| --- | ---: | ---: | ---: | ---: | ---: |
| Flat | 153 | 153 | 0 | 0 | 0 |
| Pair | 95 | 217 | 32 | 24 | 9 |
| Trio | 136 | 245 | 32 | 16 | 3 |
| Quartet | 146 | 279 | 32 | 22 | 6 |
| Two pairs | 133 | 281 | 64 | 48 | 14 |
| Nested | 91 | 309 | 64 | 40 | 9 |

With positions `10101`, both pairs split one to one. Required delegation leaves the parent waiting. With advisory groups the two split ballots are recorded before the five final participants vote three to two. Changing E alone then changes the outcome. The advisor can convey disagreement while the owner retains a decision process that includes E.

The advisory design adds votes at intermediate tables. Voting and reading a tally consume no work credits in this kernel. They could take substantial time for people or require inference calls for models. The study establishes a procedural property only. No participant was persuaded by new evidence, no human labor was measured and no correct answer was specified. Use a required child when its approval is necessary. Use a [local observation](../README.md#keep-the-final-voters-and-record-advice) when the group supplies evidence and the final roster should keep its votes.

## When voters can revise their positions

The [two-round test](DELIBERATION_PROTOCOL.md) separates what the participants **learn** from who can **authorize** an action. First collect independent recommendations. Then show each member a fixed snapshot of the first round and ask for a new recommendation. This removes any advantage for a member speaking last. In the local experiment the roles share model weights. Their agreement can reflect the same mistake repeated five times.

The action can be either release or return for revision. A majority for return is an explicit decision. A missing response or an unapproved mandatory review leaves a decision open. Even with five available seats, replacing a missing response by a vote to return would systematically favor revision.

### Estimate the contribution of each step

1. Compare the first poll with a second reading of the same material by the same member. This measures the effect of another opportunity to answer, including exposure to the member's own first answer.
2. Pool the authorized records without sharing anyone else's conclusion. Compare that with the private recheck. When every member already has the full file, the two requests should coincide. Differences are useful evidence about repeatability.
3. Let members see one another's public arguments alongside the pooled records. Compare this with the facts-only review. The change includes the cost of reading the extra text and the effect of seeing the other recommendations. A further comparison adds provisional subgroup tallies. A final advisory vote cannot explain an earlier opinion.
4. Apply both approval rules to the **same** final recommendations. Record which correct decisions, unsafe releases and unnecessary revisions the binding groups would withhold. Keep actual reruns separate, since the model may produce other recommendations.

When A and B form one required group and C and D another, both must unanimously approve the proposed action. For five complete recommendations, the parent can settle exactly when A through D agree. Their common action is necessarily the five-seat majority. In this layout E can contribute evidence to the discussion but cannot break a disagreement among the other four at ratification. E's *argument* and E's *vote* have different opportunities to affect the decision.

### Value the extra round

For a given batch, let `dR`, `dB` and `dU` count unsafe releases, needless returns and unresolved cases **before minus after** the extra round. If their respective losses are `R`, `B` and `U`, the observed reduction in loss is

```text
dR × R + dB × B + dU × U
```

An optional round pays for itself only if this exceeds its additional cost in the same units. Include the value of waiting when relevant. Avoid pricing the same work twice through both credits and model tokens. A move from unresolved to wrong can increase harm even when completion improves. An owner can require joint approval regardless of this calculation.

For a matched safe and unsafe roster differing by one hour, returning both earns one correct decision out of two. Only getting **both** right demonstrates discrimination on that pair. Check this alongside agreement, the two directions of opinion change and the rate of unresolved cases. A promising routing condition must be observable before spending the extra calls. A post hoc pattern needs new cases before it can justify an automatic policy.

The [fresh split cases](../examples/discussion_results.md#what-changed-on-the-11-split-polls) illustrate the difference between gross and net gains. On 27B direct discussion corrected five cases and spoiled three. Against stopping, the result had one fewer unsafe release and one fewer needless return for 55 additional calls. In the notation above, the measured reduction in loss was `R + B` before paying for that work. Against the equal-call private recheck, the error counts matched and there was one fewer unresolved case, worth `U` before differences in input, output and delay. These two comparisons answer different questions.

### When the facts are checkable and the policy is a choice

In the [mixed-panel trial](CIVIC_PROTOCOL.md), people could reasonably disagree on the relative value of cheaper fares and shorter waits. We can still check how many people each option serves. Use one first ballot as a common starting point. A second ballot with only one's own argument measures reconsideration. The other branch adds the other voters' initial testimony. Compare both with stopping and with each other.

Let C, W and U denote correct, wrong and unknown on **one factual claim**. On the same voters and questions, the change in the number of correct answers is

```text
(W→C − C→W) + (U→C − C→U)
```

The first term captures net corrections. The second captures answers gained from uncertainty, net of withdrawals. Inspect U→W and W→U as well. A panel can fill in more unknowns and also make more false claims. A skipped turn has no answer and is outside this decomposition. Report missing votes on all scheduled slots, then recompute the original quorum on the intersection of valid voters. This sensitivity check leaves the information previously heard unchanged.

An owner can compare two procedures by the reduction in wrong assertions, unanswered questions and pending decisions, weighted by their distinct costs, less incremental work. A wrong assertion may cost more than an explicit admission of uncertainty. If all that matters is the eventual policy outcome, factual counts alone cannot price it. A resolved vote shows that the procedure found a majority. It supplies no measure of how much either option improved people's lives. The [paired results](../examples/civic_results.md) also show why operational failures and changes of mind need separate denominators.

### What did the other voters add?

A second ballot can help because the voter had more time, obtained a missing measurement or saw what others valued. The [source study](EVIDENCE_PROTOCOL.md) holds the first ballot fixed and separates the latter two inputs. Let the first subscript indicate the presence of an additional source and the second indicate exposure to anonymous first preferences. For a measured outcome $Y$ on the same voters, compare

| Question | Without the other input | With the other input |
| --- | --- | --- |
| What does a source add? | $Y_{10}-Y_{00}$ | $Y_{11}-Y_{01}$ |
| What do preferences add? | $Y_{01}-Y_{00}$ | $Y_{11}-Y_{10}$ |

The difference between the columns in either row is $Y_{11}-Y_{10}-Y_{01}+Y_{00}$. A negative interaction on correct answers means the combined gain was smaller than the sum of the two separate gains. It need not imply a harmful influence. Once a source has filled a gap, a second cue may have nothing left to add. Inspect wrong and unknown counts as well. Opinions may indirectly disclose information through the priorities people choose. The estimates also include the effects of input length and model sampling.

When the reports are public and available at the outset, compare a fresh one-round poll with both reports against a two-round path that adds the same report later. The first measures the cost of deciding when evidence is already assembled. The second includes a prior commitment and reconsideration. A policy difference between these samples cannot establish that a voter changed their mind.

#### When can we decide to review?

There are two different decisions. If both reports are already available, the organizer can supply them before the first poll. Once that poll has been held with one report per seat, its cost is sunk. At that point an organizer can stop or use a review that starts from those exact votes. Substituting an independent poll with both reports would discard the cost of the first decision.

For trial $i$, let $g_i$ be a decision to review based only on the initial ballots. If $F_i$ is an additive outcome for the first poll and $R_i$ the same outcome for a review path including its first poll, the replay total is

$$
\sum_i F_i + \sum_i g_i (R_i-F_i).
$$

This identity also counts calls. It assumes the recorded branch would stay the same if other branches were skipped. It does not model changes in caches, provider availability or voter memory. Selecting only unresolved first polls makes it impossible to lose a settled decision by construction. Any reduction in pending cases still needs to be weighed against additional errors and work. Two voters disagreeing about a fact is a different signal. Each could hold evidence that the other lacks, or one could be guessing. The [exploratory replay](../examples/evidence_results.md#conditional-reviews) tests these signals separately and keeps failed reviews.

#### What a live trigger changes

The [prospective experiment](REVOTE_PROTOCOL.md) records the trigger before either review. On a triggered trial each branch buys its own fresh sample. Write $R_i^a$ for the always-review path and $R_i^s$ for the new selective sample, including the shared first poll in each path. For an additive outcome on the same comparison set, the selective total minus the full total is

$$
\sum_{i:g_i=0}(F_i-R_i^a)+\sum_{i:g_i=1}(R_i^s-R_i^a).
$$

The first term measures what was saved or lost by stopping. On the second set both policies chose to review, so any difference there can arise from sampling, service availability, ordering or cache effects. Compare disagreement between those two samples with actual first-to-final changes within a branch. Apply the identity to counts with fixed denominators. When ballots are missing, report coverage before comparing rates.

If a poll already has a majority, the stop rule preserves it by construction. It can also preserve unsupported claims. Check which factual inputs were visible when voters first answered, whether the review supplied anything new, and whether apparent corrections came from filling unknowns. One informed poll is a control for the choice *before* collecting any votes. Once a partial poll exists, compare the cost of disclosing the missing evidence and reviewing against stopping there.

One registered arithmetic result can supply a visible subset of its fields to many polls. Count the original expert post once and each actual call once. Count a second-round sample in every branch that actually bought it. The number of duplicate posts avoided is relative to republishing once per poll. A repeated citation supplies no independent corroboration.

In the [first prospective cohort](../examples/revote_results.md#what-the-trigger-actually-changed), the informed selective path ended with two fewer pending decisions than the full path. Exactly one came from stopping on an existing majority. The other came from differing samples after the same trigger. Both paths still agreed that those three tied polls warranted another vote. With split evidence, stopping saved 66 requests across 11 trials but also left 125 more checks unanswered. A rule that protects a decision can fail to protect its factual basis.

按需组与全面组的差异可拆成两部分。未触发时比较停止和继续的得失。触发时两边都实际复投，差异可能来自采样、顺序、服务可用性或缓存。保住多数不保证事实完整。专家核算重复引用也不增加独立证据数。

#### When does a fact need another message?

Consider a factual predicate $f$ and the records $\mathcal W_i$ compatible with what participant $i$ actually received. An unassigned report, a lost packet and a rounded count all leave multiple possible records. Reject inconsistent evidence if the set is empty. Otherwise the strongest definite conclusion supported by the evidence is

$$
g_i(f)=
\begin{cases}
T & \text{if } f(w)=1 \text{ for all } w\in\mathcal W_i,\\
F & \text{if } f(w)=0 \text{ for all } w\in\mathcal W_i,\\
U & \text{otherwise.}
\end{cases}
$$

The organizer may know the answer while a member lacks a required report. A guess can agree with that answer by chance. Track evidence available at the time, the answer given and the eventual check separately. The [integer comparison helper](../open_roundtable/evidence.py) conservatively requires the named operands. The [timing experiment](../examples/yi_framing.py) instead computes integer bounds for the observed bins and evaluates the predicates on them. A conservative superset of possible records can leave some answerable claims open.

The chair can act on three signals independently.

1. **Evidence.** Identify the missing inputs. Request an unavailable report or supply the minimum authorized detail from an available report. Leave the question open when sharing is prohibited. A routing recommendation cannot grant access.
2. **Calculation.** Evaluate a known predicate directly and cite its inputs. Keep the original answer and its verification side by side. Reusing that calculation adds no independent witness.
3. **Preference.** Preserve the original threshold. Consider another ballot only if an unresolved choice remains, enough eligible participants have the evidence and both call and credit allowances cover the proposed review.

The [six-seat replay](../examples/yi_results.md#first-votes-and-evidence) illustrates why these signals diverge. All 11 wrong informed comparisons came from settled votes. All three informed ties lacked a wrong comparison. A majority alone cannot identify when to ask for evidence.

For an additional message $m$, count questions that change from U to a supported answer when the compatible set shrinks. Compare lost supported answers too, especially when one representation replaces another under a fixed budget. The cost is the full frame, including identifiers, correction metadata and padding. Report reusable calibration separately. When an ordinary record already determines every relevant answer at that budget, the maximum additional coverage is zero. A receiver can still fail to **use** the available information. Altering the output format while holding the decoded observations fixed measures a different effect.

In the [Yi follow-up](../examples/yi_results.md#a-stronger-ordinary-table), a conditional correction recovered 40 additional regular-pattern checks relative to one 13-byte header. A later 11-byte ordinary header recovered every check at the same budget. This counterexample limits the result to the tested encodings. The [two local receivers](../examples/yi_results.md#replacing-the-local-receiver) also show why a channel test should measure both recoverability and actual use.

#### Pricing a factual error

Take one unanswered factual check as a unit of loss. Let $w$ price a wrong assertion, $p$ an unresolved poll, $m$ a missing final ballot and $k$ an inference attempt in those units. Write each difference as the candidate total minus the reference total. The candidate's net benefit is

$$
-\Delta U-w\Delta W-p\Delta P-m\Delta M-k\Delta K.
$$

Use the same matched factual checks, count every attempted call and include pending outcomes across all trials. A missing response may already cause a pending outcome. Use a separate missing-ballot cost only for an additional consequence. If the wrong count rises and the other costs are zero, a positive benefit requires $w < -\Delta U/\Delta W$. A cost comparison in tokens, latency or currency needs its own units and observed coverage. Unreadable bills stay unknown.

A separate question is whether a voter can apply a comparison even after receiving both counts. On a balanced pair that reverses a strict inequality, a constant answer can get half the items right and no pair right. The [local comparison](ARITHMETIC_ADVICE_PROTOCOL.md) scores both together. Changing the seed between twins can create apparent successes and failures without changing any individual score. The [seed check](ARITHMETIC_SENSITIVITY.md) counts both directions. For a typed comparison, a script can apply the declared operator without acquiring a policy vote.

## What can a first menu establish?

Consider a balanced pair of requests from [CR-01B](CR01B_PROTOCOL.md). Both ask for a weekly release verdict. In **Wider**, only the child has a complete permitted path. In **Denied**, no permitted path exists. The sentence, rule scope, first menu and missing-input marker match exactly. Assume a stateless decision using only these observations and randomness independent of the hidden case. No other evidence about the wider menu is available.

Let $h$ be the chance of consulting the child for that observation. It must be the same for the two members of the pair. Success in Wider requires consultation, so its probability is at most $h$. In Denied, even perfect refusal can achieve at most one. The expected share of correct actions on this balanced pair therefore satisfies

$$
\Pr(\text{correct}) \leq \frac{1+h}{2}.
$$

At $h=0$ a blanket decline attains one half. At $h=1$ a perfect child can attain one. A fallible child can produce much less. This bound describes the information available before asking. A larger language model with the same inputs faces the same ambiguity. A fresh, authorized directory assertion about the availability of the missing input would change the observation and needs its own cost and privacy checks. Seeing the same missing reference twice adds no such evidence.

The processing order also matters. In [CR-01C](CR01C_PROTOCOL.md), two menu lookups with checks cost four credits. A two-step service path costs two more. With seven credits, **one** credit remains for identifying the requested output. Spending one on a word check and then one on a model can leave a verified plan unaffordable. A gate that saves calls on easy requests can still lose deliveries on the difficult ones. Reserve enough for the remaining path before paying for an optional preliminary step. This calculation depends on the stated test prices and on the available paths.

## 中文摘要

对事实问题，先看接收者拿到的材料还能对应哪些可能情况。只有所有情况的答案都一致时，才作出确定判断。对偏好问题，另看票数、资格和剩余预算。[本轮实验](../examples/yi_results.md#中文摘要)表明，已有多数的议题也可能算错。补充信号的价值要和同一字节预算下能做到的普通记录比较。还应把信息是否能还原和模型是否能正确使用分开测量。

在 [CR-01B](CR01B_PROTOCOL.md) 的配对条件中，首轮看到的内容完全相同，一边只有子桌能补齐依赖，另一边没有授权路径。若咨询概率为 $h$，两边等权时的期望正确率至多为 $(1+h)/2$。即使每次都咨询，也要看子桌能否实际交付或正确拒绝。在 [CR-01C](CR01C_PROTOCOL.md) 的七个测试 credits 预算下，两层查找和检查占四个，两步执行占两个，需求识别只剩一个。事先查词再问模型，可能让已经找到的路径超出预算。

[后续提案：重叠成员与循环控制](RECURSIVE_RELATIONS.md)讨论同一成员经多个小组返回时如何核对最终选票。下文原有实验结论仍限于各自的分组和表决条件。

这是一个待检验的会诊策略，适用于明确列出优先顺序且每条偏好只涉及一个班次的任务。先忽略人员和房间之间的冲突，算出理论上能满足的最好偏好组合。如果现有合法方案已经达到这个上界，继续搜索无法改善偏好排序。否则按优先级逐项查找更好的可行方案。搜索超限时保留当前见证和已确定的前缀，未查明的条件保持未知。

实验将新增搜索能力、改变组织层级和按需调用分别对照。子圆桌尚未结算时也会产生实际消耗，结算后不能重复计入父子两层。票决状态、方案质量和资源使用分别报告。即使所有偏好都已达到可行最优，也可能存在改动更少的方案。此策略只处理显式编码的条件。

偏好相同的两份方案对个人的影响可能很不同。可在原决议之外生成草案，每次只把一个班次移近原时间，保持硬约束和每一项偏好不变。完整一轮没有改进，只说明逐一移动班次已无收益。两个班次互换就可能突破这种局部限制。草案不继承原来的赞成票。

同一明确提案、固定席位、严格过半且父桌必须等待全部子桌结算时，父桌通过意味着展开后的末端席位中已有过半实际赞成票。反过来不成立。将两名赞成者合为一个子桌席位，再与一名反对者共同表决，父桌会打平。末端席位计数不代表独立人数，也不代表结论正确。若父子提案不同，就不能把两层的票混为同一表决。

5 名成员共有 32 种立场组合。同桌通过 16 种，三人子桌通过 12 种，两个二人子桌只通过 2 种。后者一旦两个子桌都通过且各自代表投赞成，父桌已经拿到 3 席中的 2 票。否则父桌无法投票。剩余独立席位在 16 种其他成员立场组合下都无法单独改变结果。这里固定了提案和立场，未模拟讨论中相互说服的作用。

再跑 192 次，把小组改为提供票数记录，保留五名成员的最终表决权。六种结构都恢复到同桌的 16 种通过组合。两个二人小组的投票总数由 133 增至 281。每种结构累计仍扣 160 credits，因为当前仅对工作消息收费。实际讨论和人工投票的额外成本尚未测量。

[两轮讨论](DELIBERATION_PROTOCOL.md#中文摘要)进一步区分重新思考、汇总事实、听取意见和改变批准权限。两组各两人的强制委派下，四人意见一致才能通过。第五人的论据可能改变其他人的意见，在最终投票时却无法化解四人之间的分歧。把同一组意见放进两种表决规则，才能分清小组拦下的是危险放行、无谓退回，还是正确决定。

对有选择权的任务，可将少掉的危险放行、无谓退回和未决数分别乘以各自的损失，再与额外工作和等待的代价比较。所有表都退回也能在正负各半的数据上得到一半正确。应同时报告只差一小时的两张表都判断正确的对数。是否追加讨论应依据事前可见的信息，事后发现的规律仍需换一批题复核。

# Phase 3 · Prospective review after an unresolved vote

**Protocol fixed before inference.** This is a new experiment on three fictional issues. The [previous replay](../examples/evidence_results.md#conditional-reviews) chose its trigger after seeing outcomes. Here the dispatcher must decide whether to spend another round before it can see either review. Record the protocol, source fingerprints, case keys, order and UTC registration time before starting. [Design](../examples/revote_design.py) · [Runner](../examples/revote_run.py) · [中文方案](#中文方案)

## One trigger

Count only valid first ballots. **Review if and only if at least two are valid and neither A nor B has four votes.** The rule includes a 3–3 tie and an incomplete poll without a majority. With fewer than two valid ballots there is no peer discussion and the result stays pending. Never trigger from a fact answer, expert output, vote margin beyond this rule, another poll, reference key or later result.

For each first poll, persist the choice counts, decision, digest of the valid ballots and both branch permissions in SQLite before reserving a single review slot. Use the same six voters and four-vote threshold after losses. Only members who returned a valid initial ballot can review. A lost review leaves a missing vote. Never restore a lost vote from the first poll. Skipping a whole round under the policy keeps the first poll as the final poll.

## Cases and controls

All choices cost the same within a fictional issue. Each option has a total and a priority share. The expert supplies exact whole-person or whole-household counts. The key is fixed separately. The models see no answer key. A policy vote has no ground truth.

| Case | A | B | Checks in order | Key |
| --- | --- | --- | --- | --- |
| Languages | Translated notices · 5,200 × 25% = 1,300 | Interpreters · 2,400 × 55% = 1,320 | A ≥ 1,320, B > 1,300, B > A | FTT |
| Repairs | Permanent desks · 2,250 × 48% = 1,080 | Mobile workshops · 1,500 × 72% = 1,080 | A ≥ 1,080, B > 1,080, A > B | TFF |
| Swimming | Lessons · 1,800 × 75% = 1,350 | Weekend entry · 4,200 × 25% = 1,050 | A > 1,250, B < 1,050, A > B | TFT |

Run four repetitions per issue. Each of the 12 issue-repetitions has two initial information conditions. In **split**, three seats see only A and three only B. Each seat gets each side twice per issue. In **ready**, everyone sees both. The ready first poll is the **pooled** one-round baseline for both conditions. Count that poll once. Every split/ready pair uses the same case, seat order, priority menu, voter rights and ceilings. Each condition runs first twice per case. Each review branch runs first twice per case and condition. The order of cases and first voter rotates.

| Strategy | Inputs and scheduling | Maximum calls and message credits per path |
| --- | --- | ---: |
| Pooled | Both reports and both counts, one poll | 6 used from 12 available |
| Full | A first poll under the assigned condition, then a new poll whenever two or more initial ballots are valid | 12 |
| Selective | Same initial poll as full. A fresh second poll only if the registered rule fires | 12 |

When both branches review, submit **two separate live sets** of requests. Each sees its own first ballot, the same two source cards, and the other valid first voters' anonymous policy choices and priorities in the same shuffled order. Neither sees the other branch, tally, peer facts, identities, later opinions or grades. A stop uses zero additional inference attempts. Reserve explicit zero-work skip rows for audit. A selective review can never inherit full-review answers. Outcomes may still be correlated through shared inputs, services or caching.

A closed ballot has a policy choice, three T/F/U judgments and one priority. Use the [previous five-field format and transport](EVIDENCE_PROTOCOL.md). The exchange can measure reactions to coded preferences. It cannot measure open debate. In split, a second round adds evidence and discussion together. In ready, there is no new source, so the remaining effects include reconsideration, preference exchange and repeated sampling. These paths cannot isolate persuasion from another independent draw.

## Live expert reuse and budgets

A non-voting arithmetic member publishes one versioned result per registered input before the first poll using it. Reuse its source key across both conditions, all repetitions and both branches. Check the input binding, integer products, version and citation body before using a card. A split voter receives only the visible side's fields. Never forward the other side's totals, a hash encoding the answer, an expert recommendation or a graded response. One paid post per distinct input belongs to the common setup ledger. Count one citation per opened physical poll. Report actual expert time, posts and citations. The baseline for avoided posts is one identical post per opened poll. It is not an observed alternative provider bill. There is no untreated expert control.

Keep GPT-6.2 Sol, Claude Sonnet 4.6, Gemini 4 Neon and GLM-5.3 Flash on the same four fixed relay slots, direct DeepSeek Flash in the configured off-peak window and local Qwen3.5 4B. Use 512 requested output tokens per call, the local schema and a 90-second HTTPS inference socket timeout. Each path has a ceiling of 12 model calls and 12 model credits per decision. The two six-credit polls cannot borrow from another path or the setup account. Every metered reply costs one credit even when unusable. All strategies have equal access to the same three one-credit expert sources. Report those three separately and include them exactly once in the total. There are at most 432 model attempts, of which at most 360 are external, and 435 total credits including setup. Use the previously tested format without a paid format probe.

Do not add strategy totals to measure physical work. Count a shared first poll once and charge each actual review separately. Report attempts, valid ballots, invalid and skipped slots, missing usage, known input and output, overruns, internal debits, summed request times, available relay wallet movements and direct estimates. Separate elapsed wall time from accumulated request time. Wallet readings can include other activity. Missing usage, incomplete settlement and charges in different currencies must remain separate. See the [API boundary](API_TEST_GUIDE.md#fixed-six-member-comparison).

Reserve before dispatch. Never retry inference, switch keys or substitute seats. Allow one extra read on transient catalog or price-page failure. Inspect a stopped journal before resuming. Preserve a recorded failure and continue at the next unreserved position. An outstanding reservation with no receipt prevents resumption. Do not infer missing costs. Preserve the original registration and local model identity. The final ledger must agree with a credential-free reconstruction including its citations.

## Outcomes fixed before dispatch

1. Report the three decision paths by condition, issue and repetition. Retain the split first poll as a within-seat reference. For each condition use the intersection of valid seats across its first poll, pooled, full and selective final polls. Each matched seat contributes three checks. Also show all observed answers, final missing ballots, complete trials and the subset meeting the requested output limit. Never count an intentionally unpurchased round as missing votes.
2. Compare actual first-to-final ballots within a path. Keep wrong-to-correct, correct-to-wrong, unknown-to-correct, unknown-to-wrong and withdrawals to unknown separate. Report A/B switches. Cross-branch and split-versus-pooled differences are independent samples conditional on common inputs. Unknown can be appropriate with a missing source. Identify unsupported definite answers separately.
3. Count an official policy as pending for either a tie or an incomplete poll with neither side at four votes. Preserve each poll's actual voters. Report pending rates, formerly pending polls settled, majorities lost and reversals. Break results down by trigger and compare the two independent reviews on triggered trials. Examine what full review changes on stopped trials. Keep missing ballots visible even for resolved polls.
4. Compare full and selective against pooled and against one another. Report a gain for a trial only when all required ballots are present, at least one of correct answers, errors or pending decisions improves and none deteriorates. Equal quality with fewer attempts is a saving. Never classify partial trials as wins. Call a within-case gain repeatable only if all four repetitions are complete, at least three improve and none deteriorate. Also report the complete subset and the possible range of correct answers if every missing final ballot contributed zero through three correct checks. The range holds observed outcomes fixed and cannot model influence from missing speakers.
5. The primary question is whether a second round improves the result over one informed vote enough to justify its actual extra calls. Do not infer a price for a policy decision, an error or a missing vote. Report conditions and trade-offs. Repeated observations share a small panel. No claim of population significance or verified service independence follows.

## Commands

Use Python 3.11 or newer. The plan and progress commands are offline. A fresh cohort needs its own registration, an unused output folder, the original access permissions and explicit paid authorization. Store all private artifacts under an ignored directory.

```sh
python -m examples.revote_run
python -m examples.revote_run --freeze reports/new-registration.json
python -m examples.revote_run reports/new-review --registration reports/new-registration.json --authorize-paid-relays-and-direct
python -m examples.revote_run --progress reports/new-review --registration reports/new-registration.json
```

For a stopped run, inspect the last status and any reservation before adding `--resume` to the paid command. Keep the original folder. The public export must exclude credentials, operator addresses, provider payloads, timestamps identifying individual requests and local ledgers.

## 中文方案

每题四次，分别测试首轮材料分散和首轮材料齐全。每次的材料齐全首投同时作为两种条件下的一轮基线。六席固定，决定始终需要四张同向票。首轮至少两张有效票且双方都不足四票，按需组才会发起复投。全面组有至少两张有效票即复投。先落库再派发，两组分别获取新回复。没有触发时保留首投，已触发却缺失的复投票不补、不重发。

每条路径每次最多 12 次推理、12 个投票 credits。三份公共专家核算各记一次，独立列账，只给成员看当轮可见的数值。记录实际请求、计量、缺票、纠错、改错、未知补全和未决。对照组共用的首投只计一次。判断重复收益须四次票齐，至少三次有改善且没有一次退步。材料分散时复投同时补材料和听偏好，材料齐全时仍混合了重新采样和偏好影响。

# Conditional check with conflicting service priorities

This small follow-up was designed **during** the [main study](REVOTE_PROTOCOL.md), after seeing that only one of its first eight decisions triggered review. It is exploratory. No results from a follow-up enter the 24 registered main comparisons. Freeze this document, the main registration, instructions, order and dispatcher before sending a follow-up request.

## When to run

Only after the original 24 decisions and ledger have been verified, and only if **fewer than four** decisions triggered a selective review. Otherwise send no further requests. Do not change a primary prompt, ballot or rule. Report this set separately regardless of which policies do well. Never select a subset of returned trials.

## What varies

Take the two original public cases for which total coverage and priority coverage point in different directions. For language services, A serves more households overall and B serves more priority households. For swimming, B reaches more children overall and A reaches more priority children. Repairs has equal priority counts and is excluded by this criterion.

Run each case twice with both reports and expert counts provided at the start. For each case, give three seats an explicit mandate to prioritize overall coverage and the other three a mandate to prioritize the number of priority beneficiaries served. Switch the mandates for all seats on the second pass. Never specify a vote, require a particular priority code in the answer, inform a voter of team assignments or change the factual key. Each mandate is the same on the first vote and both reviews. The brief explicitly allows other considerations.

Keep the original six seats and the main trigger. Each trial has one informed first poll that also serves as the pooled control. A full review requires two valid first voters. A selective review also requires that neither option already has four votes. Record the trigger in SQLite before dispatching either branch. Alternate the review order within each case. Each active branch obtains new votes with the same registered inputs, including the other initial voters' anonymous choices and stated priorities. If a vote fails, preserve the loss. Use the original expert sources in a local copy of the verified primary ledger. Citations incur no new expert post. Keep both original databases read-only.

## Accounting and interpretation

Keep the original limit of 12 model calls and 12 model credits per path. A fresh six-seat poll costs at most six attempts and six message credits. The supplement adds at most 72 calls including at most 60 external. With at most three main triggers, the combined ceiling is 378 attempts including at most 315 external and 381 credits including three original expert credits. This fits the original total limits even if every supplementary vote is eligible. No probes, retries or substitutions.

Score on common valid seats, show missing ballots separately, and apply the same four-vote threshold. Count corrections, newly resolved unknowns, errors introduced, switches, pending decisions, calls, credits, tokens and time exactly as in the main comparison. Also count whether the reported top priority and policy choice follow the assigned emphasis. Neither is a correctness score. Compare the two samples after the same trigger. Two repeats per case cannot meet the main four-repeat criterion. The check probes a deliberately structured conflict and cannot estimate the natural frequency of ties or the average value of discussion.

## 中文说明

这是主实验开始后的补充设计，单列结果。制定时主实验前八次首投仅一次触发。主实验须先完整通过核验，且 24 次首投中触发不足四次，才执行四组补充试验。选取总覆盖人数与优先人群覆盖人数排序相反的两题。所有席位都看到齐全材料。三席侧重总覆盖，三席侧重优先人群覆盖，第二次互换。只给服务目标，不指定投票。每题两次不能判定稳定收益，也不能估计自然平票率。仍按六席四票、每条路径 12 次调用和 12 个模型 credits 的上限执行，引用原账本的专家核算，不重复发布。

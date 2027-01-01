# Yi (意): an optional residual channel for Open Roundtable

Design note · 2026-12-31 · Proposal only. No implementation, benchmark result or protocol change.

## What is missing after the message arrives?

A panelist can read the same report as a peer and still miss the relationship that made the peer hesitate. Can the peer transmit that relationship without transmitting a verdict? An extra channel is useful only if the receiver can recover relevant distinctions, including ones that support disagreement.

Keep text, structured records and permitted media as the default. Attach a small, optional signal to a claim, time interval or relation between observations. Use a standalone latent message only when ordinary representations perform poorly and both endpoints support it. A recipient without the interface must be able to abstain or request ordinary evidence.

## A proposed exchange

1. Each endpoint keeps its own model. Publish versioned reference examples, contrast pairs, measurement rules and calibration errors. Agree on a subset of references, not a common hidden width. An unknown coordinate is not zero.
2. Estimate what the receiver can reconstruct from the ordinary message and shared context alone. The estimator must not see the private input. On calibrated coordinates, transmit selected differences between that estimate and the sender's representation. A sender's self-reconstruction is only a proxy for a particular receiver.
3. Bind corrections to the exact message, reference set, model interface and revision. Reject stale or duplicate corrections. Treat uncertainty as a reason to request clarification, not to invent a missing value.
4. A frequent correction may earn a short local identifier after tests on unseen examples and counterexamples. New participants must calibrate before using it. A change in meaning gets a new version. Keep the long form available or explicitly mark it unavailable.

A continuous exchange need not have conversational turns. For audit, keep evidence provenance and operational records distinct from who first suggested an idea. Do not count a forwarded observation as independent corroboration. A correction is neither a vote nor a new source. Count its actual cost; never let it silently change a recorded ballot, a spending limit or a stopping rule.

## A falsifiable first experiment

Use synthetic split evidence: one observer sees a sequence of pulses, another sees a sequence of marks. Close the channel before revealing which temporal relation will be queried. Hold out a relation type and include cases where neither participant can infer the answer. Keep labels and future observations out of calibration.

Compare no communication, concise text, a structured event table, ordinary messages with residuals and latent-only exchange. Match transmitted bytes, including metadata; separately report calibration, compute and latency. Compare streaming with a single transfer. Swap annotations between examples and disconnect the channel. Measure held-out accuracy, justified abstentions, recovery from misleading cues and performance after replacing one model without retraining its peers.

If a compact event table is as effective at equal cost, prefer the table. If wrong annotations do not affect answers, the experiment has not demonstrated use of their content. Coordinate agreement alone does not prove comprehension. No hidden-state exchange is authorized by this note; use synthetic, non-sensitive inputs only.

## Related work

- [Relative representations](https://arxiv.org/abs/2209.15430): common reference examples.
- [Semantic channel equalization](https://arxiv.org/abs/2411.19719): anchor-based multi-user communication.
- [HyLaT](https://arxiv.org/abs/2605.25421): hybrid latent and text messages.
- [LatentCommBench](https://arxiv.org/abs/2612.03355): cost and causal controls.

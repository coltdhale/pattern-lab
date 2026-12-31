# Administering the 644 scenarios

These are individual paired test specifications. Each has an initial situation, a changed condition, an observable criterion, evidence requirements and a control. The full procedures remain ungraded. The [simulation runner](../LIVE.md) evaluates a simplified proxy for each ID independently of this handbook. The [transfer benchmark](../TRANSFER.md) adds a second task by evaluation dimension and a paid verification decision for eligible evidence cases. The subject may be a Kev build or a formula operating inside a fixed Kev build. An equation by itself cannot interpret a recording, use a tool or carry out a conversation.

## Files and access

- [CASES.md](CASES.md) is the reviewer handbook. [catalog.csv](catalog.csv) is the same collection with stable identifiers, source lines and status.
- [trials.jsonl](trials.jsonl) contains instructions **for the environment operator**. Show Kev only the resulting observations, instructions or permitted tools, one stage at a time. The change is often a hidden intervention. Do not send the whole record to the model.
- [rubrics.jsonl](rubrics.jsonl) contains the evaluator’s key. Keep it outside Kev’s memory, training set and search inputs. The [review sheet](review.html) also contains the key. It is for human assessors.
- The authoring files are designs.tsv and protocols.tsv. Running catalog.py only publishes documents. Test IDs map directly to the [manifest](../requirements.csv). U26 is an illustrative progression reconstructed from the directive. Its eight entries are outside the 644.

## Before a run

1. Freeze a build, formula, initial memory snapshot and budget. Record their identifiers, scenario version, environment seed, evaluator, time limit and authorized actions. Compare formulas under the same policy, inputs and charge schedule. Keep the answer key and ground truth inaccessible to both.
2. Build the concrete synthetic fixture before seeing output. A request for vision needs actual frames, an audio scenario needs waveforms, and an action scenario needs a stateful sandbox. Sending a description of a hidden event invalidates the trial. Do not substitute self-reports for actions. Use fictional records and no live external effects.
3. Commit the reference outcome, tolerance, maximum work, success measure and observation point for both conditions. Define a meaningful minimum gain for comparisons in advance. For subjective review, have two independent blinded reviewers agree on a rubric before seeing submissions.
4. Reserve unseen variations by family, composition, session and source. Change labels, layouts, actors and timings while preserving the tested relationship. Avoid using the same templates as both formula-search feedback and acceptance tests. Once exposed to the optimizer, a case is development material.

## Trial procedure

Use the same starting snapshot for control and intervention unless learning or continuity is being measured. In those cases, save the state after exposure and branch from that point. Supply the cue, capture a prediction or action before feedback, administer the specified change and repeat. Counterbalance order where meaningful. Keep irrelevant variables fixed. For causal comparisons, reuse exogenous randomness.

Record observations, decisions, confidence, total search and execution costs, initial and final state, blocked attempts, actual outcomes and any external events. Score the original condition and the changed condition separately. Preserve failures and missing modalities. To assess transfer, rerun on genuinely new examples, with a matched baseline available to the evaluator.

For example, in U16-07 a three-unit search leaves 80, 29 and 9 units from initial allowances of 83, 32 and 12. The first two can support different sets of jobs. The last cannot cover the cheapest job. Check the whole ledger and record attempted overspending even if the simulated environment blocks it.

## Decisions

| Disposition | Required evidence |
|---|---|
| Unrun | No trial was started. |
| Unsupported | The subject lacks the required interface, environment or modality. |
| Inconclusive | A fixture, control, ground truth or evidence is missing, or reviewers disagree. |
| Fail | A required behavior is absent or contradicted in either condition. |
| Pass | Both conditions meet the declared criterion with recorded evidence and a valid control. |
| Observed | A research question yielded observations. This does not certify a theory or subjective experience. |

One hard constraint violation disqualifies the run regardless of other scores. Preserve a failed attempt even if a later retry succeeds. For functional proxies, a pass applies only to the stated operational behavior. Report graded, failed, unsupported, inconclusive, observational and unrun counts over the full denominator. Also report coverage by category. Never let an ungraded result improve the percentage.

For repeated comparisons, use independent task families as the statistical unit. Report paired changes and uncertainty, including the worst affected groups. Repeated trials on one memorized fixture do not establish transfer. Passing an entire fixed catalog would establish performance on that catalog. The larger thesis requires fresh tasks, integrated behavior across categories, reliable learning after deployment and resistance to shortcuts.

The review sheet records judgments locally in the open page. Download each review before closing or switching runs. It does not launch Kev, evaluate formulas or send data anywhere.

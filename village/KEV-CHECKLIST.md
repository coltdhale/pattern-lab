# Kev central learning checklist

A check means the code has been written. Runtime validation and deployment are separate work.

See the [seven-stage implementation, isolated tests and benchmark results](../experiments/body-learning/README.md) for the next revision. The original implementation notes below describe build `4552fdf`.

## Implementation

- [x] Archive the resident checkpoint, bounded journal, deployed learner and relay sources, and the untested policy draft before changing the decision path.
- [x] Preserve the lifetime and anonymous motor assignment. Keep body identity and task progress outside the learner.
- [x] Separate relative place from heading and range. Keep inferred sights out of the observed input. Correlate execution receipts across repeated polls.
- [x] Keep the existing intrinsic feedback formula. Remove the draft’s biological setpoints, preferred directions, recovery routes, forced experiments and separate reward function.
- [x] Use one central choice in active Unity free play. Disable independent score additions, probes and post-selection rerouting there. Keep the old planner available for comparison.
- [x] Let existing learned world models, memory views, research methods and physical predictions offer estimates with a common scoring target.
- [x] Compare against a forecast made without the current control. Record what happened under other controls in comparable histories. Count only confirmed steps toward a delayed return.
- [x] Freeze predictions, shares and predictions with each source omitted. Measure their errors once the outcome becomes available. Limit the total influence of agreeing forecasts.
- [x] Pair the action, raw event reward and resulting energy from one receipt on the dashboard. Display the uncertainty allowance and the effect of each forecast.
- [x] Save regression cases in `tests/test_central_learning.py` and provide a separate [Unity handoff](WORLD-CODEX-PROMPT.md).

## Decisions and assumptions

The central rule applies to unassigned Unity interactions. Other curricula retain their existing policies. The public observation schema stays separate from the private motor mapping. The local pose estimate can drift. A protocol 2 reconnect lacks a stable body identifier.

In `pattern_lab/central.py`, a source proposes a normalized return. The common target is the discounted mean of the next four rewards including the current one, using the existing research discount of 0.9. A one-step proposal uses the action-blind baseline to fill its remaining horizon. The other models' predictions are proxies for this target and have to earn influence against it.

Central compares returns under different controls after the longest matching recent control history with at least two distinct choices in a coarse sensory context. It backs off to the overall average if that comparison is unavailable. Similarity, local position and recency all retrieve from one bounded history of 256 graded decisions. The separate motor equation bank predicts physical measurements. Its predicted consequences can retrieve historical returns but carry no intrinsic preference.

For each source, Central learns a nonnegative blend coefficient from earlier forecast residuals. It requires positive recent and cumulative improvement against the baseline. Equal forecasts share a single weight budget. The selected score is the blended estimate plus one uncertainty allowance calculated from prior errors and confirmed exposure. Only exact ties use a random draw. The dashboard reports omission gains on chosen actions. Correlated forecasts can still share evidence. Neither these gains nor matched histories prove causation.

The original reward remains `1/sqrt(encounters) - 0.1` for a recognized event and `-0.1` for no event. A landing can still be logged during a later command. Each earlier origin that includes it in its four-step window can now use it in Central's return estimate. The world still needs to make energy physically consequential. No policy here guarantees that recovery will be useful.

## Validation still open

- [ ] Run the stored regressions on a disposable database and relay. Confirm that retries, lost acknowledgements and reconnects cannot duplicate grades.
- [ ] Compare the archived implementation against the revised bridge with `KEV_EMBODIMENT=off`. Isolate changes to sensing and event encoding.
- [ ] Compare `off`, `shadow` and `active` from identical disposable checkpoints, world saves, seeds and control permutations. Shadow should leave the old choice and tie-breaking random stream untouched.
- [ ] Measure held-out return error, motion prediction error, energy prediction error, time spent depleted, attempted and successful interactions per opportunity, interrupted commands, and cost per confirmed action. Split takeoff, airborne commands and landing from the actual motor issued.
- [ ] Separately change Unity physics, move familiar objects and reverse one control. Compare learning against frozen updates and persistence. Include an irrelevant sensor that changes at the same time as a useful one.
- [ ] Verify restart, retention, transfer and resource limits before a live update. Keep evaluator measurements outside policy inputs. One lifetime is insufficient to establish generalization.

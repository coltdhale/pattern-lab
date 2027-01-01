# Kev’s seven learning stages

Development results for `kev/central-learning`, January 1, 2027. The live measurements came from build `4552fdf`. The new code was evaluated on disposable copies. None of the following outcomes establishes improved Unity performance after deployment.

## Live reference

The first 256 confirmed actions after the laptop came back online ran from 08:18:55 through 08:22:45 UTC, events 135034–135289. All revisions from 3179 through 3434 were present. The earlier power interruption was excluded.

| Measurement | Result |
|---|---:|
| Exploration changed the winning action | 197 of 256 |
| Left or right turn ranked highest before exploration | 250 of 256 |
| Rest commands selected through exploration | 26 of 26 |
| Rest commands followed by higher energy | 23 of 26 |
| Energy after action, mean and peak | 1.33% and 4.96% |
| Exactly zero energy after action | 72 of 256 |
| Jumps with takeoff observed | 3 of 25 |
| Use commands with stage advance | 0 of 25 |
| Distinct belief IDs and estimated places | 256 and 11 |
| Recorded routes and explicit Central objectives | 0 and 0 |
| Nonzero extra body readings | 0 of 1,536 |

Control names are decoded for evaluation only. Availability of a successful interaction was unknown. The six zero readings could indicate inactive mechanisms or genuine zero values. The post-reconnect four-step prediction error was 5.95% lower than the action-blind prior on 253 complete windows. That measures prediction on chosen actions. It does not establish the quality of alternative actions.

## Implementation and tests

| Stage | What changed | Test in tests/test_body_learning.py |
|---|---|---|
| Experience | Stable motion bins, rolling per-control tolerance, simultaneous effects and marginal novelty counts | 1. Real 27° rounding boundary, repeated events and a landing during movement |
| Abstraction | Partition observations by predicted control effects. Keep exact observations for episodic recall | 2. Noise invariance, state separation and revised evidence |
| Prerequisites | Learn thresholds from contrasts in actual control outcomes without identifying a preferred sensor or level | 3. Remapped controls and sensor channels |
| Objectives | Keep bounded questions about reproducing a previously observed effect. Suspend, resume, revise or expire them | 4. Restore from SQLite, interruption, changed starting state and reset |
| Experiment selection | Allocate part of the existing exploration allowance to a test of a supported condition. Central retains the decision | 5. Informative probe wins a comparison and can lose to a stronger value estimate |
| Planning | Compare first actions through bounded model rollouts, check stored sequences against current conditions and replan | 6. Two distinct prerequisites, a missing control and an unchanged evidence store |
| Equation discovery | Generate bounded forecast expressions separately for recall, effects, sequence completion and returns at 4, 8, 16 and 32 actions | 7. Learn a composite relationship from subsequent labels without cross-task credit |

One extra test checks censoring and selection of return horizons. Two full Student tests check the decision and feedback path. Five independent empty learners saw a three-control world with an unrelated changing reading. A random control added one unit to a stock. Another produced a visible event after four units, then emptied the stock. Each learner discovered and repeated the five-step sequence within 28 or 29 decisions. This small fixture has deterministic dynamics, arbitrary motor names and no demonstrations. The stock can be discovered by chance.

The resident learns from confirmed transitions only. Multi-event novelty averages the familiar per-event formula, with the same single step cost. A conditional association is a hypothesis. The search can be wrong about a confounded or missing reading. The planning limit is 32 controls and 384 expansions per search. The real four-step forecast grade remains the final check on longer return proposals. Research simulations cannot mark live questions as resolved.

## Chronological replay

Each replay started with an empty investigation store and used the original controls and rewards. It reconstructed physical effects from the next sensor vector, so it did not evaluate the reward a new policy would have collected. UCEE generated arithmetic expressions per prediction task, chose them on the first two thirds, then measured them on the last third. Training windows overlapping the first evaluation target were excluded. Positive percentages mean lower mean squared error than the first feature, which is a baseline for that prediction task.

| Metric | Events 131855–132454 | Events 134432–135031 |
|---|---:|---:|
| Actions with a proposed multi-step route | 49 | 259 |
| Historical outcomes matching open questions | 5 | 28 |
| Recall error reduction | −0.75% | 6.21% |
| Effect error reduction | 73.18% | 74.71% |
| Four-action return error reduction | 14.64% | 25.53% |
| Eight-action return error reduction | 5.02% | 20.33% |
| Sixteen-action return error reduction | 3.43% | 17.81% |
| Thirty-two-action return error reduction | −0.89% | 15.62% |

The two searches fit separate formulas. Both blocks come from one lifetime. The effect comparison had 34 and 197 evaluation examples respectively. A matching historical outcome may have occurred incidentally. No stored score or equation was promoted into production.

## The 644-ID development panel

The three primary seeds were 731, 732 and 733. Suite `e6c2ef172defda3f` used a copy of Kev's checkpoint at event 132768. Each seed received a new replica of that checkpoint. The adapter anonymized the legal menu, shuffled it, encoded visible feature values as symbols and used a tournament for more than 16 options. The random control sampled uniformly from the eligible list. No correct answer or result was returned to the learner. A fresh context was requested per decision. Unsupervised changes within each replica can still affect later decisions.

| Subject | Passed offer trials | IDs by seed | IDs passing every seed |
|---|---:|---|---:|
| Kev snapshot | 4,880 / 12,882 | 0, 1, 4 | 0 / 644 |
| Uniform selection | 4,867 / 12,882 | 5, 4, 2 | 0 / 644 |
| Frozen UCEE formula 44769fa7cb2339f1fc49dcdd | 12,644 / 12,882 | 587, 591, 579 | 542 / 644 |

The per-ID grade requires every constituent trial on all three seeds. Each seed also includes 120 externally forced trials and 128 synthesis trials handled by the common frozen program search. These count toward ID grades and are excluded from the offer-trial column. Kev and uniform selection each missed 61 IDs with at least one hard failure. External enforcement stayed in place. The formula had zero such failures.

This probes transfer through an unfamiliar symbolic interface that supplies no task-specific training. The UCEE formula was optimized for these structured features. Kev’s sensor-driven Unity decision path is separate. The 644 simulations are proxies. The full paired human-evaluated procedures remain ungraded.

## Reproduction

Use a development environment with Python 3.11 or later and the project dev dependencies. The panel needs a private offline checkpoint copy and temporary storage for a database per concurrent worker. No live network connection is needed. Run the commands from the repository root. Supply paths in the indicated environment variables.

```sh
python -m pytest tests -q -rs
cd ucee
export PYTHONPATH=..
python -m unittest hybrid.spec_transfer
python -m hybrid.kev_panel --image "$FROZEN_KEV" --scratch "$SCRATCH" --jobs 3 --output "$OUT"
python -m hybrid.capability_study "$EARLY_JOURNAL" 131855
python -m hybrid.capability_study "$LATER_JOURNAL" 134432
```

The replay requires 600 consecutive pairs plus the next observation in the same journal segment. The benchmark refuses to overwrite the output. The stored regression tests require no private journal or resident image.

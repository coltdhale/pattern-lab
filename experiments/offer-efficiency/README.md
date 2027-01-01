# Kev efficiency experiment

**Selected profile** [Supported](supported-profile.json) improved the strict count on both panels while using slightly less simulated work. Its price for extra work falls when gathering information looks valuable. It relies more on the original learner when the menu looks unfamiliar. The worker extends only the exact calibrated model used to train the correction. It preserves any intervening learning.

Information-aware and Bounded reached 557 on the main panel but each lost ground on the harder one. Tempered reached 557 while spending more work, so it did not advance to the harder panel. No candidate had a hard failure on either panel it ran. All seven profiles are retained. The [per-criterion CSV](criteria.csv) lists the actual gains and losses. [Summary](summary.json) includes per-seed counts, profile digests and work across all families.

## Main panel

Seeds 731, 732, 733.

| Model | Strict /644 | Efficiency /51 | Correct /465 | Work | IDs gained | IDs lost |
|---|---:|---:|---:|---:|---:|---:|
| Original | 551 | 2 | 328 | 3,442 | 0 | 0 |
| Pooled | 553 | 3 | 349 | 3,489 | 5 | 3 |
| Focused | 555 | 1 | 360 | 3,555 | 8 | 4 |
| Priced | 538 | 0 | 349 | 3,434 | 9 | 22 |
| Bounded | 557 | 4 | 348 | 3,409 | 9 | 3 |
| Tempered | 557 | 3 | 356 | 3,576 | 9 | 3 |
| Information-aware | 557 | 4 | 351 | 3,425 | 9 | 3 |
| Supported | 554 | 5 | 348 | 3,429 | 4 | 1 |

## Harder panel

Seeds 1800201, 1800202, 1800203.

| Model | Strict /644 | Efficiency /51 | Correct /465 | Work | IDs gained | IDs lost |
|---|---:|---:|---:|---:|---:|---:|
| Original | 475 | 2 | 316 | 3,469 | 0 | 0 |
| Bounded | 466 | 2 | 332 | 3,434 | 10 | 19 |
| Information-aware | 473 | 2 | 334 | 3,444 | 13 | 15 |
| Supported | 477 | 3 | 333 | 3,459 | 4 | 2 |

On the main panel, the selected profile gained U01-10, U13-01, U19-06 and U39-06, and lost U28-20. Deadline decisions improved from 77 to 91 out of 153, stopping from 113 to 117 out of 153 and caching from 138 to 140 out of 159. On the harder panel it gained four IDs and lost U14-09 and U36-04. The 46 remaining main Efficiency misses and 48 harder misses leave substantial room for improvement.

These are simulation results. For example, the main panel's gain on the ID labelled Hunger does not establish that the Unity resident learned to recover energy. Motor selection has its own decision rule and needs separate evidence.

## What the costs mean

The 465 trials comprise 159 cache decisions, 153 deadlines and 153 stopping decisions. Some cache trials also serve criteria outside the Efficiency axis. The work column comes from the benchmark's own charges, including search overhead. It excludes training, the host CPU time and Unity energy. The 51 strict Efficiency criteria include other checks too. A single missed component on any of the three seeds fails the entire ID.

All Student runs used private copies of the same lifetime at event 132768. No grades were provided during these runs. The simulator, eligibility rules, reference equation and shared program synthesis stayed fixed. The original [offer transfer report](../offer-transfer/README.md) describes the overlap between practice and evaluation. This study uses development data, including a harder panel consulted when designing the final version. These scores evaluate a structured menu of predictions, costs and possible actions.

## How the versions differ

- **Pooled** adds a second estimate of the quality of an option using the average of prediction error and reported loss, its margin over cheaper and more expensive alternatives, disagreement, and work. Sixteen shallow decision trees correct residual errors from the earlier 49,056 practice decisions.
- **Focused** adds 36,000 practice examples sampled independently from the cache, deadline and stopping simulators. Each example records one random eligible choice and its binary result. The model receives no scenario ID, motor identity, answer labels for unchosen actions or future test episodes.
- **Priced** discounts expected success by the fraction of capacity consumed. A binary search over 3,000 practice menus found a constant price that matched the previous model's 8,199 units of work. On the harder tradeoffs, this pressure can make information gathering too expensive.
- **Bounded** limits the maximum price penalty. The search compared 247 policies on a separate 3,600 practice draws. It kept only the 53 that stayed within the anchor's aggregate work. The best met that budget and got 49 more choices right. It multiplies the learned correction by 0.75 and subtracts the smaller of 2 log-odds units and 64 times the extra capacity fraction over the cheapest option.
- **Tempered** estimates a reliability multiplier on the original log odds before fitting a correction. The practice estimate was 0.817. This variant improved accuracy at a higher cost.
- **Information-aware** reduces the bounded penalty for the entire menu according to the visible value of acquiring information. With peak cost fraction C and peak information I, the multiplier is C²/(C²+I²), or one when I is zero. It cannot make an option more valuable than its undiscounted estimate. Rewards train the probability estimate without the cost penalty.
- **Supported** learns how closely the visible options resemble specialist practice. Sixteen trees classify 8,400 general and 8,400 specialist menus using the means and standard deviations of eight attributes. The training target is the source of each practice menu. The learned weight scales both the price penalty and the prediction adjustment toward zero on unfamiliar menus. The model has no access to the task name at inference.

## Additional check

On 3,600 separately generated exercises using draw 2719001, the anchor got 2,546 correct at 9,844 units of launch work. Bounded got 2,598 at 9,777. Information-aware got 2,602 at 9,854. Supported got 2,601 at 9,928. Against the anchor, Supported gained 29 cache successes and 32 stopping successes but lost six deadline successes. This check runs the ranking model directly and counts launch work only. It uses new draws of existing tasks.

## Unity control coverage

Between events 154876 and 155131, all 256 confirmed receipts reported zero energy. Five of nine controls were used. The per-action effect estimator retains old evidence for actions no longer being selected. Central now lets uncertainty rise as the most recent confirmed trial of an action moves out of the 256-action history. Only the existing uncertainty allowance can be spent. There is no extra reward and no named recovery action. A sufficiently poor predicted return can still prevent a retry.

Recomputing one decision at a time with each recorded history changed 245 proposed choices. The idle control led 131 times. These are separate comparisons against the old history. A real confirmation resets the action's age. The replay does not simulate what would have happened after making those choices. In a separate feedback test with three motor mappings and identical action rewards, the controller retried an action that replenished a resource, then returned to its preferred action most of the time.

## Repeat the cycle

Use a frozen snapshot in a private location, a new run directory, and temporary space for one database per worker. From the repository root, the following commands reproduce training and evaluation. The cycle retains all versions and writes the per-ID comparison. The last command below reproduces the separate 3,600-trial comparison. Deployment is a separate operator action.

```sh
python -m pytest tests -q -rs
cd ucee
export PYTHONPATH=..
python -m unittest hybrid.spec_transfer hybrid.spec_budget
python -m hybrid.budget_cycle "$FROZEN_KEV" "$NEW_RUN" --scratch "$SCRATCH" --jobs 3
python -m hybrid.budget_probe --seed 2719001 --trials 1200 \
  ../experiments/offer-transfer/calibrated-profile.json \
  "$NEW_RUN/bounded-profile.json" "$NEW_RUN/information-profile.json" "$NEW_RUN/supported-profile.json"
```

The comparison rejects mismatched profiles, incomplete seed runs, different lifetime event counts, and changes to either control. Use three fresh harder seeds with `--shift` for an independent follow-up. No private learner image, action log, or raw Unity frames are included here.

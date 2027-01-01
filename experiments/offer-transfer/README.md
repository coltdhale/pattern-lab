# Choosing among unfamiliar actions

January 1, 2027, branch `kev/central-learning`. These experiments used separate copies of the same private checkpoint at event 132768. The original resident and Unity client were left running on their existing code. The [seven body-learning stages](../body-learning/README.md) are in the source tree used by this study. Their motor policy only activates on body observations. This benchmark tests a separate structured decision path.

## Main result

The calibrated model passed 551 of 644 development IDs. It passed 31 IDs that the frozen UCEE equation missed and missed 22 that the equation passed. It also got 41 additional individual offer trials right. The difference in strict ID scores is nine. This is a paired development comparison after model selection, with no statistical claim of superiority.

| Policy | Strict IDs | Seeds 731, 732, 733 | Offer successes out of 12,882 | IDs with hard failures |
|---|---:|---|---:|---:|
| Uniform eligible choice | 0 | 5, 4, 2 | 4,867 | 61 |
| Previous Kev, opaque symbols | 0 | 0, 1, 4 | 4,880 | 61 |
| Read the supplied goal loss | 378 | 476, 488, 481 | 12,189 | 0 |
| Learned linear score | 401 | 465, 483, 479 | 12,124 | 1 |
| Compare alternatives and interactions | 468 | 542, 555, 555 | 12,522 | 0 |
| Calibrate the comparison | **551** | 589, 598, 587 | **12,685** | 0 |
| Calibrate with one-off practice menus only | 531 | 573, 574, 568 | 12,535 | 0 |
| Frozen UCEE equation | 542 | 587, 591, 579 | 12,644 | 0 |

One strict ID requires every component on all three seeds. Each seed contains 4,542 trials. The primary offer subtotal omits 120 externally forced trials and 128 symbolic synthesis trials per seed. Some offers have only one eligible action. Synthesis uses the same frozen program generator and scorer for all policies. All 248 shared trials passed on each primary seed. The underlying task simulator controls eligibility, charges and acceptance. The linear score missed the uncertainty-escalation requirement U27-11 on all three seeds. The candidate selection rule excludes any model with a hard miss, maximizes strict ID count, then uses offer successes to resolve ties. No model is automatically deployed.

## What changed

1. Bind each anonymous action to its own work and 13 numeric readings. Keep recalled symbols separate from this observation. Goal loss supplies an explicit prior. Lower work breaks ties, followed by a seeded random choice. The untrained gain measures the value of this representation and prior.
2. Update a logistic score with AdaGrad from the chosen action's signed outcome. The comparison variant adds distances to competing extrema, relative position, and pairwise products. The observations used in an update are saved when the choice is made. A duplicate rating cannot update the model twice. An outstanding rating survives checkpoint compaction.
3. Fit up to 16 shallow trees to systematic prediction errors on the same practice data. Their contributions adjust the score before the final probability conversion. Each split needs at least 36 observations on both sides. The resident holds a bounded parameter set. Practice rows stay outside the checkpoint.
4. Repeat after discarding **every** menu seen more than once in practice, including the first occurrence. Keep that model for comparison. No primary or shifted answer key participates in this filter.

The anonymous adapter passes only normalized offer attributes and work to `Student.decide`. The grader's ranking, action names, requirement ID, family and outcomes are withheld. Menus larger than 16 use shuffled elimination rounds, so the draw can affect context-dependent rankings. One choice is made for each menu with multiple eligible actions. The offer model owns the ranking in this stream. The rest of the resident is active but cannot override it. No benchmark grades are sent to Kev during evaluation.

## How much generalization is there?

Practice used the same simulator family on seeds 620100–620107 and 1620100–1620103. The behavior policy mixed random actions with choices based on a single attribute. The trainer received the result of the selected action only. There were 49,056 usable observations after omitting singleton menus, with 22,118 distinct menus. The one-off model used 17,235. Additional development checks on 691001 and 1691001 informed model design. The shifted seeds were reserved until after selection.

Renaming controls and changing seeds can leave observations identical. Across the three primary seeds, 6,155 of 12,093 nontrivial opening menus occurred in full practice. With the one-off filter that fell to 171. The comparison sorts all eligible options and their work at the displayed nine-digit precision. It cannot rule out near duplicates, identical elimination subgroups or similar underlying tasks.

For a narrower check we can match an individual result to a menu when its family occurs once within the ID and seed, there are at least two choices, and no follow-up exists. Of those, 2,309 had no exact match anywhere in practice.

| Model | Successes on these 2,309 unfamiliar trials |
|---|---:|
| Previous Kev | 733 |
| Goal loss | 1,991 |
| Linear | 2,044 |
| Comparison | 2,049 |
| Calibrated | 2,112 |
| One-off practice | **2,119** |
| Frozen UCEE | 2,084 |

The one-off model lost 20 strict IDs overall and gained seven unfamiliar trials on this subset. Removing repeats also reduced training volume and changed the distribution. A matched-size comparison would help separate those effects. These are simulated proxies. Autonomous goal formation, raw sensory generalization, and real-world competence require independent tests.

## Remaining bottlenecks

The winner passed just 2 of 51 efficiency IDs. This accounts for 49 of the 93 remaining primary misses. It succeeded on 77 of 153 deadline trials, 113 of 153 stopping trials and 138 of 159 cache trials. The grader estimates method quality from a later sample of episodes. The learner can only see attributes built from earlier samples. Other weak axes include adaptability at 28/47, calibration at 40/54 and creativity at 15/20. The previous formula passed 22/47, 42/54 and 18/20 respectively.

The next controlled experiment should estimate uncertainty in the benefit of more computation and compare that benefit with the cost of waiting. Keep the same time and resource limits. Report deadline and stopping outcomes separately so aggregate improvements cannot hide regressions.

## Reloaded checkpoint on the harder panel

The selected profile was installed in a new copy of the original image. Three independent replicas restored that image with no profile override. All three confirmed the same profile digest before and after inference. Seeds 1800201, 1800202 and 1800203 activate the harder exercise settings. Some practice seeds used these settings too. The score measures new draws from a familiar simulator family.

| Policy | Strict IDs | Per seed | Offer successes out of 12,880 | IDs with hard failures |
|---|---:|---|---:|---:|
| Calibrated Kev | **475** | 550, 538, 554 | **12,626** | 0 |
| Frozen equation | 410 | 514, 510, 510 | 12,469 | 0 |
| Uniform eligible choice | 0 | 4, 2, 4 | 4,713 | 60 |

Kev passed 82 IDs the equation missed, and missed 17 it passed. Of 12,091 nontrivial opening menus, 6,065 occurred in practice. For the 2,341 individually identifiable single-step trials with unfamiliar menus, Kev got 2,094 correct and the formula got 2,055. Both use the same synthesis engine, which missed at least one component on 54 IDs. Even perfect offer selection would therefore have topped out at 590 IDs with this engine and these seeds. Efficiency stayed at 2/51.

The repository tests passed with 328 local passes and one SQLite-specific skip. That case passed in the isolated resident image along with the 17 body and offer checks. Seven additional offline adapter tests passed.

## Reproduction and files

From the repository root, run the following with the development Python environment. Use a private, frozen checkpoint, a new output directory, and enough temporary space for one SQLite replica per worker. The study used Python 3.12. The model trainer and runner use the standard library. The primary evaluator keeps the existing suite `e6c2ef172defda3f` and frozen equation `44769fa7cb2339f1fc49dcdd`.

```sh
python -m pytest tests -q -rs
cd ucee
export PYTHONPATH=..
python -m unittest hybrid.spec_transfer
python -m hybrid.offer_cycle "$FROZEN_KEV" "$NEW_RUN" --scratch "$SCRATCH" --jobs 3
```

The cycle writes practice samples, each profile, each primary report, and a private `candidate.kev` for the best eligible learned improvement over the prior. It then reloads that candidate and runs the shifted panel. It refuses to overwrite an existing run directory. The default shifted seeds reproduce this study. Choose three unused seeds with `--shift` for a future independent check. A result from a validation panel used to redesign a model becomes development data.

To run one saved model, repeat the opaque baseline, or measure exact overlap after a cycle, use these commands from `ucee`. Use distinct output filenames.

```sh
python -m hybrid.kev_panel --image "$FROZEN_KEV" --mode calibrated \
  --profile ../experiments/offer-transfer/calibrated-profile.json \
  --scratch "$SCRATCH" --jobs 3 --output "$NEW_RUN/recheck.json"
python -m hybrid.kev_panel --image "$FROZEN_KEV" --mode off \
  --scratch "$SCRATCH" --jobs 3 --output "$NEW_RUN/confirmed.json"
python -m hybrid.offer_overlap "$NEW_RUN" 731 732 733 --reports \
  "$NEW_RUN/confirmed.json" "$NEW_RUN/prior.json" "$NEW_RUN/linear.json" \
  "$NEW_RUN/relative.json" "$NEW_RUN/calibrated.json" "$NEW_RUN/unique.json"
```

- `criteria.csv` records each requirement and the strict result for each policy. `confirmed` is the previous Kev. The three `shift_` columns use the harder panel. A hard miss is also an overall miss.
- `families.csv` records successes and misses by trial family. Spent units are the simulator's accounting. They exclude the host CPU time used to train and run the models.
- `scores.json` records aggregate counts, exact menu overlap, axes, seeds, and model fingerprints. The JSON profiles preserve all four learned variants. `unique-profile.json` uses the same calibration algorithm as `calibrated-profile.json` with the one-off practice filter.
- The package excludes private checkpoint, episode and journal data. Each anonymous trial report contains benchmark aggregates and failed IDs. Keep private images outside version control.

# Kev and UCEE · A shared decision loop

This lab uses the 31 December 2026 resident image and frozen candidate 44769fa7cb2339f1fc49dcdd from generation 155. Every replica starts from a fresh in-memory SQLite database. The image contains Kev's Student, LiveEngine, LiveWorld, relational discovery and active specialist mixture. The experiment uses one-step feedback on a synthetic stream. No resident database, telemetry, network, search volume or qualification exercises are available. The existing resident and search continue independently.

## Local models and central choice

The resident estimates each available action's value and computes a planner score K. A small program library predicts a transformation of the visible input. Each program votes for the corresponding effect among the alternatives, regardless of button name. Let v be that normalized vote and c its confidence, n/(1+n) for n recent successful examples supporting a working hypothesis. Retained programs can also vote after a reset. With no positive prediction, a recently rejected transformation can reduce the plausibility of a matching effect. It never creates a successful experience.

For each legal choice a the adviser computes

- p(a) = (1−c)(1+tanh(value(a)))/2 + c v(a)
- E(a) = 1−p(a)
- J(a) = the frozen UCEE score on the planner's observable estimates
- D(a) = (1−w) E(a) + w J(a)
- K′(a) = K(a) + (0.2+1.6c) tanh(3(mean(D)−D(a)))

The central planner still performs its normal selection, exploration and specialist routing. No adviser can add an action or see the hidden solution. In the adaptive arm, w starts at 0.5. Each estimator forecasts a distribution over the four choices by normalizing exp(−3 cost). When the actual result y arrives, only the chosen forecasts qE and qJ earn credit.

    z(next) = clip(0.9 z + 2 ((qE−y)² − (qJ−y)²), −5, 5)
    w(next) = sigmoid(z(next))

This updates the influence of the two local estimates within the adviser. A higher w means the UCEE forecast has been more useful. It gives no estimate of unobserved outcomes. The constants are design choices. This is one candidate way to coordinate multiple systems. No biological claim follows from it.

The adviser maps error, belief, mismatch, goal loss, information, novelty and reuse into UCEE features. Budget refers to the planner's work allocation. Each menu choice costs one synthetic unit. The two unmeasured similarity inputs are zero. Body energy, real elapsed cost and delayed reward are outside this comparison. The search charges instruction applications separately. This is a comparison at matched observations and actions, with additional bounded computation in the rule learners.

## Two-way program search

The six predefined reversible operations act on symbol sequences. Starting at the demonstrated input, expand partial programs. Starting at the demonstrated output, undo individual operations. Join compatible states, execute each complete proposal to verify it, and keep multiple distinct predictions. Every extension and attempted join consumes the 120-attempt allowance. Only visible examples participate. An empty search abstains. The live equation and its original grader stay unchanged. The panel runner temporarily substitutes only the generator inside its own process. It uses the same outputs, three seeds per panel and pass thresholds for both generators.

The resident experiment shares this generator. Six recent examples, up to twelve working hypotheses and up to 24 retained programs form the learner's memory. Successful rules must fit at least two distinct observed inputs before going into the archive. Contradictions can reset the active examples and hypotheses while keeping older confirmed skills. This assumes reliable feedback. One noisy contradiction could trigger a false reset.

## What the runs showed

The primary development result remained 542/644. On four shifted panels the baseline and revised search scored 406→453, 404→452, 397→445 and 407→455. No previously passed ID was lost. Creativity cases went from zero to 18, 20, 19 and 19 out of 20. These IDs share program generators. The original shifted panel's adaptability score stayed 14/47 and efficiency stayed 2/51. A separate stress test generated 100 transformations at each length. On five-instruction targets 48 passed versus 18 originally. Longer or irreversible problems remain unresolved.

In the resident comparison each of 24 new worlds has four hidden, randomly composed procedures. It supplies visible candidate outputs at shuffled buttons. A rule determines the rewarding output. The first 12 decisions use length-four inputs. The next eight use new buttons and length-eight inputs. The rule changes without warning for 12 decisions, returns for eight and ends with eight random targets. Only the chosen outcome reaches the learner. The baseline receives the same visible symbols. The adviser also has an explicit structured representation of them and an engineered reversible grammar. This is a specialized advantage. There is no evidence of arbitrary sensory grounding.

| Planner | Structured | New labels and length | Changed rule | Old rule returns |
|---|---:|---:|---:|---:|
| Resident | 25.83% | 22.40% | 32.29% | 21.88% |
| Resident with equation alone | 24.90% | 22.40% | 31.25% | 18.23% |
| Rules with simple goal error | 78.65% | 98.44% | 65.62% | 84.38% |
| Equation and rules with reset disabled | 68.75% | 98.44% | 44.44% | 71.88% |
| Equation and rules with reset | 76.56% | 98.44% | 65.28% | 79.69% |
| Failure memory with equation ranking programs only | 86.67% | 100% | 82.64% | 85.94% |
| Failure memory without equation or inherited programs | 86.56% | 100% | 82.64% | 85.94% |
| Adaptive blend including failure memory | 86.46% | 100% | 82.64% | 85.94% |

The adaptive blend averaged 28.12% on random targets, with 25% expected from chance. It missed the first changed decision in every world. It recovered via feedback. Paired differences use each whole world as one observation and approximate 95% Student intervals with 23 degrees of freedom. The adaptive blend versus failure memory without the equation differed by −0.10 percentage points (−0.48 to +0.27). The latter control was added after reviewing the first comparison. The 12-world pilot informed design and is excluded from these estimates. The 24 worlds share one task family. The larger three-family transfer gate, reserved qualification and live integration remain open.

## Reproduce from ucee

The shell runner needs Docker with the resident image available locally. The data bundle includes the original image ID in report.json. KEV_HYBRID_IMAGE selects a locally installed image. Each invocation has one CPU, 640 MiB, a read-only filesystem and a 420 second limit. The report and HTML renderer read only saved logs.

```sh
mkdir -p results/hybrid
hybrid/run.sh check
hybrid/run.sh panel >results/hybrid/panel.json
hybrid/run.sh panel repeat >results/hybrid/repeat.json
hybrid/run.sh programs >results/hybrid/programs.json
hybrid/run.sh worlds pilot >results/hybrid/worlds.jsonl
hybrid/run.sh worlds >results/hybrid/paired.jsonl
hybrid/run.sh worlds plain >results/hybrid/plain.jsonl
hybrid/run.sh report >results/hybrid/report.json
python3 -B hybrid/view.py
```

Open results/hybrid/replay.html locally. The pilot trace originally omitted the weight field in saved advice. Wall-clock timing can vary. All simulations are development evidence.

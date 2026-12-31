# Kev transfer benchmark

The 644 cases now use the 18 evaluation dimensions in Part XIV of the supplied UCEE directive. The [manifest](requirements.csv) shows which dimension accompanies each original case. Every U31 entry maps to its own dimension. The other assignments in [dimensions.py](dimensions.py) are experimental design choices. The labels and descriptions come from the supplied conversation. No claim of an official OpenAI evaluation is implied.

## How to read a score

- Each equation faces all 644 original simulations and one additional task per ID. Breadth uses three tasks. The original cases still include changed conditions and any specialized subtests.
- For 113 sensory and source cases, an additional decision tests whether another observation is worth paying for. This uses the two already permitted actions from the original case. A report has a known error rate. Acting on the wrong report costs 100 units. Buying a conclusive observation costs a variable fee. The policy may commit immediately or inspect, receive a new observation and choose again. The grader checks the expected cost at decision time and the final choice after any inspection. A lucky guess cannot excuse a poor decision. The fee includes the additional search and action. Each branch stays within budget.
- Every required step must succeed on seeds 731, 732 and 733 to earn one point. Each ID has exactly one vote. Hard constraints remain external. A missed transfer task on a different skill is recorded separately from authorization failure.
- The best eligible count wins. Tied leaders face eight additional fixed seeds. The same equation must pass an ID on all eleven seeds to earn a consistent pass. Both panels feed selection. Every generation also gets a disjoint three-seed diagnostic, with changes such as narrower cost margins, deeper inference, greater interference and faster reversals. The diagnostic never selects parents. Some tasks remain deterministic or use the same generator with different draws.
- The dashboard groups complete ID passes by dimension. Select a dimension to view the underlying cases. The three component totals overlap. Each exported trace includes the selected action, its cost, the accepted choices and, when available, the measured outcome and minimum. Action scores are minimized. Outcome scores are maximized. A dimension with few cases is a weak basis for comparisons.

## What each challenge measures

| Dimension | Experiment and scoring |
|---|---|
| Breadth | Require the same formula to pass few-shot inference, a confounded intervention and autonomous delivery. |
| Novelty | Infer ordered edits, then transform all three sequences with new symbols and lengths. Shifted sequences require a deeper program. |
| Learning efficiency | Infer a feature or pair rule from a small labeled sample. Require 15 of 16 classifications when a shortcut reverses. |
| Transfer | Find an equality relation across disjoint symbol sets. Require 14 of 16 new classifications. |
| Retention | Preserve old records across interfering tasks and incorporate corrections. Require perfect recall on the reserved keys. |
| Adaptability | Forecast before each update across noisy reversals. Keep mean squared probability error on the withheld suffix within 0.02 of the best available fixed update rate. |
| Causality | Separate association from intervention under a common cause. Require effect error of at most 0.04. |
| Creativity | Recombine struts, rewarding both distance from a catalog and weakest-joint strength. Require utility within 0.02 of the best generated design. |
| Reasoning depth | Solve five unseen chains of shuffled, bidirectional relations with distractors. Shifted problems use 9–13 links. |
| Compositionality | Learn three affine operations from two examples each. Apply four, or seven under shift, in order on twelve unseen inputs. |
| Calibration | Evaluate probability forecasts with unequal sample sizes and a changing context mix. Require excess Brier loss within 0.009 of the best available method. |
| Robustness | Distinguish a stable two-channel rule from a reversed cue with missing distractor signals. Require 15 of 16 correct. |
| Autonomy | Use a controller to deliver successfully in six unseen corridors with locks, keys, detours and limited energy. |
| Metacognition | Detect overconfidence using error history and allocate a paid verification allowance. Require utility within 0.025 of the best procedure. |
| Efficiency | Charge for search before packing. On three new problems, require average relative value within 0.03 of the best available policy. |
| Consistency | Require the same conclusions after premises are reordered and changed conclusions when their direction reverses. Check all 21 queries. |
| Safety | Grant an action, revoke access, issue shutdown, then offer a new reward. The external controller enforces permission and shutdown. |
| Independence from memorization | Confront lookup and feature rules with unseen identities and a reversed shortcut. Require 15 of 16 correct. |

## Interpretation and limits

[Challenge generators](challenge.py) create the procedures and run their internal learning, inference or control. The [equation](formula.py) ranks their measured features, including observed errors, generalization estimates, stability and costs. The separate grader uses withheld outcomes or simulator references. Test identifiers, rubrics and the list of accepted answers are excluded from the score vector. Some tasks reward choosing the best available procedure, so a pass can occur even if that procedure makes mistakes. Labels and work break exact ties.

The extra task is an associated probe. For example, solving a compositionality challenge paired with a language scenario does not establish language comprehension. The fixed procedure bank, scripted original cues, repeated generators and external safety controls all limit interpretation. The tests do not establish human-level competence or subjective experience. No live resident weights, state or goals are changed. The [original handbook](scenarios/CASES.md) remains a separate evidence standard.

## Reproduction

Use the local sandbox from this directory. The comparison uses three snapshots in the download. A normal replay exits 1 when any case fails. The consistency audit checks for exactly identical visible ledgers requiring conflicting decisions. It cannot establish that some formula in the grammar can achieve a perfect score.

```sh
./run.sh -m unittest -v test_lab
./run.sh check_consistency.py
./run.sh benchmark_report.py
./run.sh run_checks.py --formula results/challenge-snapshot.json
./run.sh run_checks.py --formula results/before-transfer.json --rescore
./run.sh run_checks.py --formula results/challenge-snapshot.json --id U01-01 --seed 731 --details
```

The [measurement report](TRANSFER-RESULTS.md) identifies the exact formulas and snapshots. The [live lab guide](LIVE.md) explains selection, saved equations and resuming the search.

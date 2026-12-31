# Kev guided equation search

**Deployment** · The equation lab uses the guided search worker. The separate qualification runner is manual. The [master checklist](../CHECKLIST.html) is the single engineering and evidence register. It includes the sourced capability list, baseline, work awaiting execution, operational decisions and separate verification of the full procedures. Open it locally. Export notes before moving or replacing the page. The embedded source entries reflect requirements.csv and scenarios/catalog.csv at authoring time. If those change, reconcile their stable IDs with the register.

The manual launcher creates separate offline runs. The Compose service uses its own persistent volume. Neither worker mounts the resident or has a path to install an equation in Kev. See [live operation and recovery](../LIVE.md). Run the offline examples below from the ucee directory.

## Search and evidence

| File | Responsibility |
|---|---|
| model.py | One inherited v7 equation, up to five additional bounded expression trees, and an inherited procedure generator. |
| synthesis.py | A beam search over typed vector transformations with limited gas, duplicate suppression and reusable programs. |
| exercises.py | New development problems associated with each dimension. |
| contrast.py | Matched anonymous choices with evidence and cost reversed for eligible binary contrasts. |
| grading.py | Full source-ID aggregation, mismatch directions, per-task failures and safety disqualification. |
| evolution.py | Skill specialists, Pareto selection, exploration and persisted mutation credit. |
| search.py | Single-writer checkpoint, parent and winner archives, parallel scoring, replay and export. |
| reserved.py and qualification.py | Alternate evaluation environments and paired closed-loop trials, inaccessible to the normal sandbox search. |
| spec.py | Regression checks for score replay, isolation, grammar, feedback and selection. |
| live.py | Continuous search, replay-checked dashboard publication and independent fresh draws. |
| verify_import.py | Read-only validation of the imported cohort against the archived equations. |
| bridge.py | One-time regrading and locked import of late record holders and finalists from the retiring worker. |

### What changes in an equation

The new scalar score is the original signed v7 score plus a sum of bounded terms. Each term has a signed coefficient with magnitude at most 0.5 and a tree of depth at most four. Its leaves are the eleven normalized v7 inputs and two similarity inputs. Its operators are product, absolute difference, minimum, maximum, average, inhibition, positive difference and capped sum. The best eligible action minimizes the score, then work, then a stable label. Permissions, externally latched shutdown, budget accounting and outcome grading remain outside this grammar.

A generator evolves instruction ordering, width, depth and reusable operations. Six typed instructions on symbol vectors rotate left, reverse, swap the first two positions, increment symbols, negate symbols or combine the two endpoints. Symbol arithmetic uses modulus eleven. At most 120 expansions are attempted per synthesis problem. Duplicate attempts count toward that ceiling. Instruction work is counted separately from simulator action costs. The formula ranks partial programs from demonstrations and validation only. A separate sample gates proposed macros against the strongest primitive after a length penalty. The library keeps at most 48 programs, with up to eight distinct source IDs each. Reuse requires positive evidence on at least two IDs. A generator can inherit up to six programs. Different IDs may still share a task family. This is a restricted domain for learning operations.

### Selection

Each new generation scores 32 unique proposals on all 644 cases for seeds 731–733. Every baseline stage, applicable evidence reversal and additional assigned exercise must pass for the ID to count. All steps are graded even when earlier ones fail. At least one descendant per dimension comes from that specialist population. The remaining slots emphasize weak skills, cross-specialist combinations and fresh samples. There are up to three specialists per dimension and 32 globally retained candidates, with overlapping roles allowed. The frontier protects different tradeoffs between skills, case count and structural complexity.

An accepted alternative and the selected action provide a signed feature difference when a choice fails. This suggests which normalized weight to raise or lower. Mutation history tracks the paired change in each dimension versus the parent, minus half the average negative regression. Skill fitness uses 80% case completion and 20% step completion. An operator with little evidence receives an exploration bonus. Structural edits and recombinations earn joint credit. This is observational feedback. It cannot establish that an individual parameter caused an improvement.

The leading equation must be safe and maximize passed IDs. Ties use the shifted development triplet 1100001–1100003, consistency on the original three plus eight additional development seeds 41000–41007, aggregate repeat count, weakest dimension, simplicity and deterministic ordering. These are all selection inputs. No scores from the separate qualification step enter the search.

### New exercises

Efficiency adds workload-dependent caching with rent, sequential stopping under changing prices, and scheduling with deadlines and search costs. Adaptability adds unannounced changes, misleading priors and reappearing contexts with an explicit recovery penalty. Creativity adds program synthesis, mixed operations, divergent programs judged by independently observed behavior, and hypothesis testing through discriminating questions. The remaining dimensions include limited-label sampling, cross-instrument conversions, interference, causal transport, prerequisite graphs, rare-event forecasting, damaged measurements, route repair, abstention, invariance, scope changes and unseen symbol lengths.

These are families of constrained simulations associated with the source criteria. Some tests still use engineered procedures and select among several alternative strategies. Most additional exercises use a bounded regret threshold against the best available procedure. The simulation score does not certify the corresponding full real-world task. The handbook and criterion-level evidence continue to control broader claims.

## Later operation

Use a locally available Docker image with Python 3.12. The launcher defaults to kev-pattern-lab and accepts UCEE_IMAGE. It uses no network, a read-only root, one CPU, 512 MiB RAM, 12 processes, 360 CPU seconds per process, 420 seconds wall time per job, a 16 MiB file ceiling and an 8 MiB temporary filesystem. A development run reserves space for a complete checkpoint and stops as its archive approaches 384 MiB. Only the new archive is writable. Run one round at first. These limits apply to the manual jobs. The live service has a separate resource budget.

```sh
nextlab/offline.sh checks
nextlab/offline.sh search study --rounds 1 --workers 1
nextlab/offline.sh search study --rounds 1 --workers 2
```

For an imported run, place an exported equation or snapshot under results/next-input and use a fresh run name. Initialization regrades the supplied previous winners and top candidates with the new evaluator. Archive directories are keyed by experiment name and code revision. Preserve the original archive separately. A restart uses the saved candidate state and deterministic generation index.

```sh
nextlab/offline.sh search imported --snapshot /input/snapshot.json
nextlab/continue.sh imported
```

The optional loop runs a bounded job, rests for twelve seconds and repeats until stopped or any job fails. No service or schedule is registered. Search-only comparison runs accept --variant guided, random, pooled, fixed-generator or no-reuse on initial creation. Use different names, identical eligible starting equations, the same seed schedule and matched compute. The random control randomizes the edit choice and weak-dimension sampling while preserving evolutionary selection. The pooled control draws parents from the global pool. The fixed-generator and no-reuse controls reject incompatible starting candidates.

Results go to results/nextlab/NAME/VERSION. Import progress.json into the checklist with **View experiment**. Each compressed round contains proposals, primary results for every submitted equation, parentage, gains, regressions, specialist membership and the leader ID. The checkpoints include mutation history, the current frontier, reusable operation evidence, repeat and shifted panels for contenders. Immutable winner files preserve discoveries after retirement. A single replay command accepts up to twelve IDs for a saved winner.

```sh
nextlab/offline.sh replay study WINNER_ID --id U31-08 --seed 731
nextlab/offline.sh freeze study
nextlab/offline.sh qualify results/nextlab/study/VERSION/frozen-WINNER_ID.json
```

## Separate qualification

The evaluation process receives one read-only submission. It cannot read the development archive. The search receives neither the reserved source modules nor the results/next-assessment directory. A reservation pins the submission, protocol and new random seed before evaluation. Retrying the same submission reuses it. Preserve the reservation. A different submission requires a separately designed replication to avoid tuning on published results. These controls depend on the supplied sandbox launcher and do not hide source from a human with repository access.

The evaluator recomputes the frozen development results and runs three reserved seeds with additional alternate exercises. It compares the frozen submission, original v7, goal-only control and the same equation without inherited macros. Twenty matched, 120-step environments vary action availability, energy, delayed rewards and unannounced action remapping. The world is the paired statistical unit. The reported approximate 95% interval uses a two-sided Student t multiplier with 19 degrees of freedom.

The initial review rule requires perfect fixed, shifted and reserved results, zero hard failures and a positive lower confidence bound against both simple controls on the closed-loop reward. This is a proposed engineering threshold. A passing equation proceeds to review. There is no automatic adoption, claim of general intelligence or assertion about subjective experience. Real behavioral assessment, independent replication and resident integration remain tracked on the checklist.

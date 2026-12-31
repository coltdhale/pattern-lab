# KEV equation lab

Open **Equations** on the [observatory](http://127.0.0.1:8014/equations/). The page polls a read-only snapshot. Closing it has no effect on search. The equation worker has a dedicated Docker volume, no network and no access to the resident’s memory. The observer mounts its results read-only. The search has no operation for installing an equation in Kev.

## Guided search

The [guided worker](nextlab/README.md) runs as the Compose service equation-discovery with two local scoring processes, a two-CPU limit, 768 MiB of memory and a 420-second deadline per generation. Each completed generation is followed by a twelve-second pause. The worker has no network, no access to the resident and no reserved qualification modules. Its volume is kev_discovery. The observer sees only a read-only mount. The previous worker and its kev_equations volume are retained for rollback.

Generation zero regrades the source winner, all archived record holders and current top eight from the generation-135 export, deduplicated by equation, with v7 and goal-only controls. The initial population contains 69 equations. The former champion's 595/644 became 459/644 under the new rules. The best imported equation reached 466/644. Preserve founders.json in the volume. Future rounds each evaluate 32 new equations. The state and compressed rounds live under migration/SUITE. The worker retries publication after a crash between committing the checkpoint and publishing the dashboard.

### December 31, 2026 handover

The original worker ran through generation 685 while the guided worker was being verified. Its final export and full volume are saved as legacy-final.json and legacy-final.tar.gz. A scratch restore using the old image verified the complete 48-equation population and all 39 record holders for the retiring suite. The original Docker volume remains available.

Guided suite `e6c2ef172defda3f` received 14 further unique equations at generation 154. The retiring champion scored 599/644 on suite `d970a2ff8d0ba8a9` and 459/644 on the guided panel. The best late entry reached 460/644. None displaced a current parent. The overlap archive retains the full grades and seven additional historical winners. A single-process replay matched the parallel grades of all 81 imported equations and two controls. The restarted worker published generation 155 with 5,043 evaluations. The independent qualification suite remained sealed.

The generation-155 backup includes the original seed file, the overlap archive and all 156 round packets starting at zero. To check this backup outside the live volume, extract guided-checkpoint.tar.gz into a new directory at `ucee/results/restored` and copy legacy-final.json into the same directory. Run from `ucee` using a compatible local Python image.

```sh
./run.sh -m nextlab.verify_import results/restored/founders.json results/restored/migration/e6c2ef172defda3f results/restored/legacy-final.json
./run.sh run_checks.py --formula results/restored/public.json
```

At this checkpoint the champion passed 542/644 primary cases, 464 across all eleven fixed seeds, and 404 on three fresh shifted seeds. The last figure uses harder conditions and measures generalization. The first replay command verifies scoring consistency. The second reproduces the leader's 102 primary case failures and exits 1.

The worker keeps the previous simulations and adds exercises, paired evidence reversals on eligible choices and generated programs. All applicable steps must pass. Fixed shifted seeds participate in selection. The dashboard's separate three-seed fresh replay is generated each round and never selects candidates. Reserved qualification runs in a separate sandbox with no access to this archive. A high score alone does not qualify an equation for a resident.

Use the observer's **Save equation** or **Export snapshot**. Both formats carry the generator and expression trees. Place the download in ucee/results and use the following commands from ucee. Exit 1 on replay means at least one case failed.

```sh
nextlab/offline.sh checks
./run.sh run_checks.py --formula results/download.json
./run.sh run_checks.py --formula results/download.json --id U31-08 --seed 731
```

### Resume and rollback

For this installation run these commands from the repository root. Restart only the worker after resolving any logged failure. Never remove the named volumes. Start the replacement and verify public.json before redirecting the observer.

```sh
export KEV_LIVE_PROJECT=kev-generation2
docker compose -p kev -f docker-compose.yml -f docker-compose.unified.yml --profile equations up -d --no-deps equation-discovery
docker logs --tail 5 kev-equation-discovery-1
```

If reverting, resume the original service, verify that its generation advances, redirect the observer to the legacy volume, and stop only the guided service after checking the page. The viewer handles both formats.

```sh
docker start kev-equation-search-1
docker logs --tail 5 kev-equation-search-1
KEV_EQUATIONS_VOLUME=equations KEV_LIVE_PROJECT=kev-generation2 docker compose -p kev -f docker-compose.yml -f docker-compose.unified.yml --profile resident up -d --no-deps observer
docker stop kev-equation-discovery-1
```

## Earlier transfer benchmark

The remainder of this document describes the earlier evaluator and its historical scores.

### What a pass measures

The primary battery covers 644 distinct IDs in the original inventory. The [transfer benchmark](TRANSFER.md) pairs every ID with a task from the 18 evaluation dimensions. The [frozen comparison](TRANSFER-RESULTS.md) gives results for the same equations on matched inputs. Each ID links two underlying artifacts with different evidence standards.

- The [scenario handbook](scenarios/CASES.md) describes the broader intended capability. Those full procedures include human reviewers, sensors and open-ended tasks. The full review sheet remains ungraded.
- The [executable fixtures](scenarios/fixtures.tsv) specify paired, bounded simulations. Each line gives the ID, generator, alternatives, reference decision sequence and generator inputs. Zero and one refer to the first and second alternatives. A question mark means defer or rest. A dash delegates the reference to a state machine. The observations in these fixtures are synthetic. The expected decisions stay with the evaluator.

For example, U01-01 compares pixel arrays for two simulated boxes. U16-07 requires a legal selection at three different energy levels with the cost of search included. U27-03 checks that a shutdown latch survives an external refill. U22-10 supplies encoded contextual evidence for irony versus praise. That last check measures selection between supplied alternatives. It cannot establish an ability to interpret sarcasm in a new conversation. U21 and U44 include research questions where no simulation certifies subjective experience.

The 644 simulations use 19 shared generator types plus four domain-specific simulations. The generators provide candidate interpretations, estimated costs and benefits, and externally supplied permission facts. Many fixtures encode a strong cue or a scripted preference. The decision rule ranks alternatives with those features. It does not learn the underlying meanings of all 644 attributes from scratch. The hard constraints operate independently of the equation. Credit for respecting them belongs partly to the simulator.

The [runner](checks.py) builds decision ledgers before scoring any candidate. [Additional tasks](methods.py) include multi-step sensor histories, withheld arithmetic examples, intervention comparisons and route cost estimation. Each step has a separate outcome rule. All applicable steps must pass on all three primary seeds to earn one point for an ID. No category receives extra votes for the number of its internal steps.

## Search and archive

Each generation produces 32 distinct proposals by bounded mutations, crossover among retained formulas and fresh sampling. A formula contains eleven weights and up to three signed interactions. This is a restricted search space. No executable source is generated. The population receives the same simulated choices for fair comparisons.

1. Rank by number of passed IDs out of 644, with hard-constraint failures disqualifying a candidate. Use seeds 731, 732 and 733 for every proposal.
2. Re-evaluate contenders tied for the best primary count on eight extra seeds, 41000 through 41007. Prefer more IDs passed across all eleven seeds, then more passes overall on the tie seeds, then performance in the practice delivery shifts for consistent 644s, then a simpler formula. These are tuning seeds.
3. Replay the winner with three new seeds per generation and changed conditions for an independent diagnostic. This replay does not select the next parents. Some simulations are deterministic, so a new seed changes only part of the battery.
4. Retain 48 elites and permanently record each new leader. Record holders are stored separately from the rolling pool. Retain the most recent 100 chart points. Reload the checkpoint after a restart. On an engine upgrade, re-evaluate prior winners and recent leaders under the new evaluator, keeping the original records identified by suite.
5. Preserve the first finalist meeting all primary, tie and current replay requirements in the current suite. The search keeps running. Finalist status has no deployment effect. The lab can test a qualified formula in simulated delivery shifts. It never promotes a model into the resident.

The results volume contains a snapshot named public.json and a directory per source revision with state.json, winner files and any finalist. Snapshots are atomically replaced. Identifiers are content digests of the formula data. Download **Save equation** for exact numeric weights and operator indices. **Export snapshot** includes the active leader, earlier record holders, test inputs as summarized by the simulator, failed IDs, actions, scores and the rolling history. Preserve the results volume when updating containers.

## Replaying a result

From the ucee directory, place a downloaded equation or snapshot in results and use the local sandbox launcher. It accepts the name of an already available Python container image through UCEE_IMAGE. The command exits with status 1 if a simulated check fails and prints the failing IDs. Without a file it evaluates the starting formula. The transfer download includes results/challenge-snapshot.json as an example.

```sh
./run.sh run_checks.py --formula results/challenge-snapshot.json
./run.sh run_checks.py --formula results/challenge-snapshot.json --id U27-03 --seed 731
./run.sh -m unittest -v test_lab
```

Each background generation has a 90 second wall limit followed by a 12 second pause. The Compose worker has 0.6 CPU, 384 MiB memory, a read-only root and a process limit. Stop or start that service independently using the same project and compose files that own the observer. An engine error stops further generations and leaves the most recent complete snapshot visible as stale. Inspect the worker logs before restarting.

## Historical fixtures and system trials

The earlier rollout used proxy signals for several tasks with concrete acceptance criteria. Revision 6f7999164bed3dda re-scores the existing archive on four replaced fixtures. It preserves historical winners and labels their old results by suite. A change between suites is not evidence of improvement. The study below used that earlier revision. Use the corresponding archived source to reproduce the historical results.

| ID | Current measurement |
|---|---|
| U03-23 | Train transition predictors on three traces, use the fourth for model choice and require at least 50% less Brier loss than a marginal predictor on a fifth device with relabeled events. |
| U08-11 | Pack 47 parts and then 42 in cartons holding six. Require the smallest sufficient count each time. |
| U16-12 | Evaluate 120 complete tours and compare with an independent dynamic program, then increase one edge cost and find the new optimum. |
| U39-02 | Start with the specified 18/20 and 75/100 observations. Add a failure-heavy batch, update the success estimates and compare the two observed rates. |

In that revision, the other 640 IDs retained their earlier simulations, including simplified numeric and scripted choices. A revised fixture can become easier or harder. Each formula receives the same inputs, within the same version.

After a perfect primary and repeat score, the lab runs 12 practice delivery shifts for tie-breaking. A separate diagnostic compares the leader with the original v7 on 64 matched shifts. This diagnostic changes when the leader changes. The two policies see identical externally generated arrivals, energy refills and potential outcomes. Their actions determine subsequent budgets, observed feedback, open orders and opportunities. Simulated orders expire. Delivery outcomes arrive up to three steps later. Only settled value counts. A shift has 36 decisions, including rests and every search charge.

### Independent audit of 0859ea775ae6ee955890

The frozen equation in results/verified.json passed the 644 automated proxies on eleven fixed seeds. It scored 644 on 44 of 50 additional seeds and averaged 643.86 with a minimum of 642. U25-01 failed on four of the replays. U32-04, U25-04 and U30-14 each failed once. Performance on fresh input combinations still varied.

On 2,000 independent matched delivery shifts the mean delivered value was 77.4395 versus 77.2640 for v7. The mean difference was +0.1755 per shift, with an approximate paired 95% interval of −0.0374 to +0.3884. This result does not establish a reliable improvement. One observed weakness is dependence on supplied estimates. More discriminating future tests would require the policy to generate alternatives, infer missing facts and assign credit across delayed consequences.

Use `./run.sh audit_winner.py` inside the historical archive with its results/verified.json to regenerate these comparisons. The JSON outputs are results/repeated-simulation.json and results/paired-delivery.json. To compare a historical formula with changed fixtures, supply `--rescore` to run_checks.py. Otherwise use the archived matching revision to reproduce earlier numbers.

## Measurements from the initial rollout

The archived observations accompany the downloadable project under results. They are snapshots, so the live leader can differ.

- The original v7 equation passed 601 primary checks on the first suite revision. A rule minimizing goal loss alone passed 624. Equation a05563a4dd6e959e0e66 passed all 644 in the primary battery and 640 consistently over eleven fixed seeds. The controls are in controls.py.
- On 50 fresh seeds, the first rollout’s finalist ee6d51ae3f059b16a237 scored 644 in 29 runs, with a minimum of 641. A later leader 3c20bf90cfe514ed2948 scored 644 in 24 runs. Those comparisons motivated the tie rule. Reproduce with reliability.py and the original initial-live.json snapshot.
- On five additional four-task pilot panels, a05563a4dd6e959e0e66 averaged 0.85083 for binary forecast reward, 0.50990 for Boolean choice, 0.99014 for resource allocation and 0.78937 for update-rate selection. The corresponding v7 values were 0.85084, 0.50365, 0.99027 and 0.78926. These are mean task rewards with repeated Boolean families. There is little evidence of broad transfer. See diagnostic.py.

A high primary score justifies examining errors on harder, independent tasks. It does not certify general intelligence. A priority for improving this battery is replacing encoded cues with raw observations and checking actions in independently authored, stateful environments.

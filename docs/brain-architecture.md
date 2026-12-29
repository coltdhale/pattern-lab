# One resident, one learning history

Use Main as the continuing learner. It already has experience completing requests, and the garden can run in the same world. The [earlier review](specialist-review.md) found markedly different request mixes across Main and Farm. Raw success rates alone cannot establish which learner is better. Preserve both source archives for later comparisons.

## What happens on each decision

1. The belief filter keeps an exact history and retrieves other states with identical observations or partially shared features. The groups are disjoint. Action-specific trust for each group changes after KEV scores predictions made before feedback. An unknown state retains probability.
2. Imagination branches over possible observations and available actions. An inquiry compares the best choice before and after learning whether a particular signal fired. A subsequent observation and rating score the saved predictions. Simulations create no experience records.
3. A learned relation can propose an objective, a sequence of transitions and expected intermediate changes. KEV checks the next action against the current menu and can interrupt or revise the plan. Repeated confirmed sequences share suffixes. Position still uses the first two sensor channels. The planner still relies on supplied goals, controls and ordinary task feedback.
4. Specialists use current or previous numeric predictions, including pairwise products. Each contribution competes against a simpler predictor on subsequent outcomes. The observer records when removing a contribution would change a ranking. A separate randomized comparison isolates one direct contribution on some disagreements. The joint comparison measures the complete advisory choice. Neither identifies an individual effect on every decision.
5. Real physical effects train location and lag predictors. Earlier actions share eligibility at the location. The planner gives uncertain effects a small exploration bonus during free play. A completed task contributes discounted, normalized weight to feature-level completion learning. Verified intermediate progress reduces negative weight on a failed task. The original task rewards remain unchanged.
6. DREAM allocates quiet work across surprising cases, older evidence, simpler models and new signal questions. Later real forecasts determine the value of each job. Dormant payloads compress inside the learner database and remain retrievable by indexed headers. The display rotates recent specialists and respects its own byte limit independently of the learner.
7. Checkpoints retain the playground frame, open task, issued forecasts, intention and eligibility history. A pre-upgrade save cannot reconstruct a missing in-memory frame. A task already underway at migration can therefore have incomplete credit and is excluded from the distance breakdown.

## How evidence is counted

A long failed request produces many forecasts of the same terminal outcome. KEV keeps the raw forecast counts and losses for inspection. The completion learner shares at most one unit of terminal evidence across the steps, with greater weight on later decisions. That weight also applies to the specialist regressions, numeric combinations, reliance on teacher predictions and computation budgets. The observer reports `evidence_mass` and `weighted_gain` beside the raw statistics. Earlier aggregate statistics retain their historical weights. DREAM retains one example per episode within each completion discovery batch and skips legacy completion examples whose endpoint cannot be recovered.

For a newly discovered specialist, KEV saves the forecast with its direct vote omitted alongside the actual ensemble forecast. When several new specialists contribute, KEV omits their votes together and holds the remaining weights fixed. The difference in squared error on real outcomes gives `replay_gain`. This comparison covers the first 32 units of evidence per discovery and estimates direct prediction benefit. It cannot establish how a different action would have turned out.

Visible physical effects can become detectors for subsequent actions. Predicted effects appear only in the advice for the action being considered. Imported predictions about future firings have separate reliability records by teaching packet and context. Each forecast is compared with the local estimate when the observation arrives. Duplicate copies of one packet share the same reliability record.

## Operator migration

The branch itself changes no running container. The following commands are for a later operator cutover. Run **one** of the first two commands from the repository root. Both stop the agents pair, require clean exits, capture separate verified archives and create a fresh volume for the unified fork.

```sh
bash ops/unify.sh --stage
bash ops/unify.sh --activate
```

The first leaves all three projects stopped. The second starts only the new resident and redirects the local viewer. Append `--inherit-skills` to either command to request up to 16 portable roots from Farm. The default preserves the Main learner without importing Farm predictions. A requested teacher with no eligible records stops the import. If any step fails, inspect the stopped projects and archive names before resuming. The script refuses to overwrite an existing destination.

To activate an already staged lifetime later, use these commands.

```sh
export COMPOSE_PROFILES=resident KEV_MIXTURE=active
docker compose -p kev-unified up -d --no-build --no-deps resident
docker compose -p kev -f docker-compose.yml -f docker-compose.unified.yml up -d --build --no-deps observer
```

The unified world exposes visible crop stages, water and produce. It omits the separate signed farm consequence and site label. No live databases are merged. For an independent empty destination, the operator can choose specific archived teachers.

```sh
python3 -B ops/lineage.py fork MAIN_ARCHIVE BRANCH --farm-world --teacher FARM_ARCHIVE:ID --teaching both
```

Replace uppercase placeholders with lowercase archive and branch names and a numeric ID. Omit the ID and colon for automatic selection. Repeat the teacher flag for additional donors. Each confined donor supplies a bounded packet. The recipient records provenance and learns trust from local observations. Imported examples and forecast priors confer no local successes. Only stable channels and compatible dependencies are eligible.

## Read the measurements

Each fork starts a new prospective window in `learning` in the supervisor metadata. Historical scores continue. Use `python3 -B ops/lineage.py compare REFERENCE CANDIDATE` with two existing archives from comparable periods. It reads metadata and verifies archives without executing either learner. It cannot enforce matched opportunities or establish causation.

- Families separate underfoot, same-room and cross-room deliveries. The supervisor also counts reaching, holding and returning. Harvest yield and ripe choices are distinct because one crop can offer repeated choices.
- First attempts cover the first 512 distinct context fingerprints per family in the window. They do not establish lifetime novelty. A delivery context uses requester, item and starting locations.
- The criterion is 40 successes in the latest 50 opportunities. The first crossing records moves, opportunities and total decisions. Recovery counts family moves from a subsequent fall below 75% until the next crossing. Retention divides the current rate by the best full-window rate.
- Comparison flags use 25% fewer moves to criterion, at most five percentage points of recent regression and at least 90% retention. Unreached or undefined comparisons remain null. The thresholds are reporting defaults and never enter the learner.
- Observation and replay milliseconds measure supervisor wall time around worker requests. They exclude rendering and checkpointing. Specialist telemetry includes forecast calibration, measured replay gain, borrowing comparisons, isolated routing outcomes and option reuse.

No performance claim follows from implementation alone.

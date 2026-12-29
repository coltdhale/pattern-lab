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

## When an answer can influence a choice

KEV can ask whether a particular detector will fire after an available action. It searches predicted observations for distinctions that could change its next choice. Reminders and proposed sequence outputs can inform forecasts, but new observations exclude those generated cues when resolving questions. Earlier checkpoints retain the observations recorded by their original version.

The planner compares two forecasts with the same first action, elapsed-time discounts and available follow-up controls. The blind plan chooses one follow-up across the modeled answers. A binary inquiry can choose one follow-up for yes and another for no. It cannot distinguish hidden states that give the same answer. The projected information value adds no reward.

When the next observation arrives, KEV checks the saved forecasts before it picks a control. The competing recommendations must still be legal. The answer can adjust the advisory ranking once at least two graded examples show positive recent and accumulated benefit relative to both the blind estimate and the ordinary forecast. The existing observer controls whether advice changes the action. Shadow mode keeps the central choice.

After feedback, only the chosen control receives an outcome. KEV updates the reliability of that question in context. It separately compares the blind and informed return forecasts over the same observed trajectory, ending at the planned horizon or an earlier terminal outcome. Resets leave incomplete comparisons ungraded.

The journal's optional `inquiry` record distinguishes a new question from an answer to a previous one. The answer's `origin` is the earlier learner decision ID. Its `before` and `after` fields are recommendations. Read `action` and `routing_trial` for what actually happened. A positive `specialists.answers.gain_per_adjustment` means lower squared forecast error on adjusted predictions. The separate `specialists.planning.inquiry_gain` measures return prediction over time. Neither measurement determines the reward an unchosen action would have produced.

## How evidence is counted

A long failed request produces many forecasts of the same terminal outcome. KEV keeps the raw forecast counts and losses for inspection. The completion learner shares at most one unit of terminal evidence across the steps, with greater weight on later decisions. That weight also applies to the specialist regressions, numeric combinations, reliance on teacher predictions and computation budgets. The observer reports `evidence_mass` and `weighted_gain` beside the raw statistics. Earlier aggregate statistics retain their historical weights. DREAM retains one example per episode within each completion discovery batch and skips legacy completion examples whose endpoint cannot be recovered.

For a newly discovered specialist, KEV saves the forecast with its direct vote omitted alongside the actual ensemble forecast. When several new specialists contribute, KEV omits their votes together and holds the remaining weights fixed. The difference in squared error on real outcomes gives `replay_gain`. This comparison covers the first 32 units of evidence per discovery and estimates direct prediction benefit. It cannot establish how a different action would have turned out.

Visible physical effects can become detectors for subsequent actions. Predicted effects appear only in the advice for the action being considered. Imported predictions about future firings have separate reliability records by teaching packet and context. Each forecast is compared with the local estimate when the observation arrives. Duplicate copies of one packet share the same reliability record.

## Choosing a history length and exploring action sequences

The context adviser runs on decisions with an action menu when specialists are enabled. Central KEV owns the menu choice. In shadow mode the adviser records its forecasts with zero score adjustment. In active mode its forecast contribution is bounded by 0.15. It cannot dispatch an action or create another resident.

Each stream and goal has its own comparison. A reset or scope change starts a fresh history. All forecasts share an action prior, the current scene and up to 24 observed symbols. The adviser samples executed scene and action pairs from the preceding 2, 8, 24 and 64 steps. It retains recent steps densely and samples older ones by lag, including the oldest distinct cue. Identical cues in the same lag band count once. A window enters comparisons once the history exceeds the preceding width. These are upper limits, so an eight-step forecast can use five available steps.

The chosen action's forecasts freeze before feedback. In free play the target is the existing intrinsic reward for observed effects. In goal-directed episodes it is the signed completion with the usual shared terminal weight. A window needs at least three units of weight, a positive paired gain over the adjacent shorter window and both recent and accumulated gains over the current scene baseline sufficient to cover a small length cost. The cheapest competitive window wins ties. The oldest supported cue also gets a separate comparison with that cue omitted. This measures predictive information. It cannot prove a causal contribution or recover a beginning beyond 64 steps.

KEV tracks how often the next observation changes after the same control in the same scene. During free play, repeated unchanged observations or repeated identical local effects reduce the exploration bonus by up to 35 percent. Time and other actors can change a scene, and an apparently idle step can have delayed effects. Waiting remains available.

For goals the adviser also runs three generations of at most twelve candidate sequences, up to eight controls long, on the planner's existing graph. It keeps strong candidates, crosses prefixes with other suffixes and mutates later controls. Each rollout follows the most supported successor, weights future completion by transition probability and stops at unknown or repeated states. After three units of evidence and positive recent and accumulated gain against ordinary completion forecasts, search can influence the first control. The remaining sequence is a proposal. Only the action KEV actually chose receives evidence. The forecast comparison cannot establish that following an entire proposed sequence would succeed.

The dashboard shows the latest menu decision's history, route count, change frequency and score adjustment. In `specialists.windows`, positive spans report mean squared error reduction against the current scene baseline and `paired` reports the reduction against the shorter window. Span -1 compares sequence search with the planner. Other negative spans represent the oldest cue omission for the corresponding width. The journal's `deliberation` field identifies the task by a short digest. The task scores persist while inactive scene and cue records expire after 8,192 decisions.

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

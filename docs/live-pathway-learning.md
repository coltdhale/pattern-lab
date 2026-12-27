# Live pathway learning

The API model uses one decision loop for observations, forecasts, emitted text, and subsequent evidence. Its operator choices and scoring rules are supplied. Stored definitions, forecast targets, strategy scores, and sensor weights are learned. The components below implement the eight design ideas in the live learner.

| Idea | Live behavior |
|---|---|
| Problem-solving patterns | Output source, emission, waiting, and the match or failure of an expected effect become pathway inputs. Conjunctions can consume older learned conjunctions. Alternative output sources are scored even when their predictions are withheld. |
| Expandable capacity | SQLite retains definitions, associations, and pending experiences. Each event uses a bounded working set and inspects indexed local neighbors. Historical stores can grow until the configured storage runs out. Earlier sensory and hierarchy limits still apply to those components. |
| Surprise | A wrong text forecast sends its preceding activation context to replay. Its priority increases with the mass assigned to the incorrect forecast. An unexpected next activation also creates a replay opportunity. Scores are heuristic. |
| Continuous decision and simulation | Independent candidate sources compete to emit an observed text or wait. Source reliability is learned for each combination of input modalities. For the resulting action, the model predicts a subsequent activation from observed action/effect frequencies. The next real event checks that expectation. |
| STS, LTS and DREAM | Per-stream RAM retains the pending forecast and decision. SQLite holds long-term evidence and a persistent queue of unresolved contexts. An idle tick consumes one context, proposes bounded combinations, and can reactivate archived definitions. Replay supplies no outcome labels. |
| Tiny models | Each numeric sensor channel learns a bias and coefficient for predicting its next reading from the previous reading on the same stream. The signed forecast residual and direction of change can activate downstream pathways. Weights are shared across streams using the same channel index. |
| Local cooperation | Coactive models nominate neighboring conjunctions and contribute weighted votes. Serving prioritizes useful neighbors and reserves an opportunity for a recent definition. Multiple sources proposing the same text yield one action candidate. |
| Retention by usefulness | A node earns gain by outperforming the historical most frequent text on later events. Compound utility includes input-modality coverage, composition depth as a cost proxy, and dependent count. Consistently negative leaf pathways may be archived. Structural definitions survive archiving. |

Status includes learned definitions, associations, scored nodes, active streams, replay backlog, scalar units, strategy contexts, archived definitions, and maximum composition depth. The event journal distinguishes forecast output, simulated expectations and replay proposals.

Subsequent observed text is a proxy feedback signal for next-event output routing. A visual association proposed for an image with accompanying text is scored against the words paired with that image after the output decision. The router retires that proposal immediately so it cannot earn a second vote from a different label. The journal lists these results in `routing.paired_outcomes`. Action/effect counts estimate associations, including those following silence. Establishing that a message caused a change requires a separate experiment. Stream boundaries matter because a change of producer or sensor meaning within a stream can mix incompatible evidence. Storage growth, latency, retention quality and adaptation require measurement before drawing performance conclusions.

### Recall from collective prediction errors

Consider a stream where visual and dialogue forecasts both miss, then a pathway forecast succeeds. The router can learn whether a similar combination of earlier misses predicts which source will work on the **next** event. It takes one leading forecast per available source before feedback. The next text observation yields a pattern of source identities and correct/incorrect predictions. That pattern has no task label or predetermined meaning. It can recur across input modalities and streams. Each stream resolves only its own preceding proposals.

Two reliability estimates compete. The ordinary estimate uses the current modality context. The alternative combines this estimate with evidence from previous occurrences of the collective outcome pattern. Both make forecasts before the answer arrives. Later real observations score them by squared probability error. The alternative influences routing when its discounted error improvement is positive for that source in the current modality context. An event without text feedback supplies no correctness pattern. The event journal exposes both estimates, the selected weight and the number of earlier comparisons.

This learns which predictor has been reliable under a recurring pattern of mistakes. Multiple sources predicting identical text can fail together for the same reason. The resulting observations share evidence. Cross-stream recall also assumes that source names have consistent meanings across streams. Whether this mechanism improves adaptation requires prospective measurement.

## Outcome-driven decisions in the live model

`POST /api/live` and `/ws` accept the same observation fields. The API returns an observation receipt on enqueue. Wait for the corresponding `live_decision` event on the socket or in `GET /api/live/events`. Its `decision_id` equals the observation ID. Journal entries also have their own increasing `id` for pagination.

A client can supply an opaque goal name and the labels of its currently available actions. For example, a simulator could submit the following observation.

```json
{
  "stream": "sorting-bench",
  "goal": "select",
  "symbols": ["amber", "teal", "amber"],
  "actions": ["amber", "teal"],
  "reset_context": true
}
```

The client defines what each label does and evaluates the outcome. KEV returns a selected label in `live_decision.action`. Its output is data. The client controls the simulated environment. An action observation accepts 1–32 distinct actions of up to 100 characters. The client may omit the binary symbol label in this mode. A supplied `outcome` still goes to the separate supervised symbol predictor.

If the journal shows a decision ID of 417 and the observed result was helpful, send the following to `POST /api/live/feedback` while the engine is running.

```json
{"stream": "sorting-bench", "decision_id": 417, "reward": 1}
```

Rate the **immediate** effect with a finite number from −1 to +1. For example, use −0.1 for a small cost, 0 for an observed neutral effect and +1 for a successful finish. Leave uncertain results unrated. Each step has its own receipt. For action sequences, send `"terminal": false` on intermediate ratings and `"terminal": true` on the last one, including a failure or timeout. The panel offers **Ends episode**. A terminal rating closes the current working context. A delayed terminal rating is valid if its step has no linked successor. Reset the next independent episode explicitly when feedback may arrive late. Omitting the flag preserves individual-rating behavior. Feedback can arrive after intervening observations or a restart. A retry with the same rating, boundary flag and success field returns the original event. A conflicting rating receives HTTP 409. The stream and decision must match. Each rating, the changes it earns, and the feedback event commit together. Decisions created before this feature have no saved estimates to rate.

For action sequences, an optional boolean `success` on the terminal receipt distinguishes task completion from the cost of that step. For example, a successful finish that consumes energy can be rated like this.

```json
{"stream": "sorting-bench", "decision_id": 418, "reward": -0.1, "terminal": true, "success": true}
```

When omitted, positive terminal reward implies success, negative implies failure and zero leaves the outcome neutral. The room evaluator sends a completion flag only after the final move. The feedback receipt describes the first chunk of work. It reports the number of steps processed, the earliest discounted return in that chunk and whether more work is pending.

With no action list, KEV chooses among text outputs and waiting. The panel exposes the most recent decisions and rating controls. The live decision ID identifies KEV's choice. Outputs from the separately configured language model follow their own journal path.

### Experience and boundaries

Use one stream for a continuing trajectory. Send the next observation after applying the chosen action. A new observation on that stream supplies evidence about the preceding action's effects. Include `reset_context: true` on the first observation of each independent episode, including after a timeout or an environment reset. This clears transient cues, pending forecasts, and the current chain for that stream. Learned weights and outstanding feedback receipts persist. The model assumes actions were performed. A client that skips one should start a new episode before sending an unrelated observation.

A named goal is a context key. Omitting it on a later observation keeps the active goal on that stream. Changing it, resetting the stream or completing its current episode releases the working context. Streams have separate histories and share long-term models. For explicit choices, the same goal and action labels can reuse evidence across modalities. The exact state still includes the full observation and the sorted action set. The planner also searches prior states using the current sensory and learned features. A retrieved action must be available now. Sensor channels use normalized values from 0 to 1 and consistent indices.

### How a decision changes the model

**Perception and roles**

Sensory models, symbols, positions, words, goals and sensor transformations produce named firings. Representatives of each channel compete for a bounded set of places using relevance, progress and a bonus for limited exposure.

The learner can compare equality patterns in windows of two through four items. For example, `amber teal amber` and `x y x` both yield `roles/010`. It also measures each token's occurrence count across a sequence. No count has a preferred action. A useful role must earn credit by predicting later ratings better than the literal label would. The model can use a role to choose an action when the bound token matches an available label. If multiple windows assign different tokens to the same role and slot, that slot abstains.

**Working memory**

Each stream tracks the identities of observed input channels and recently active sensory signals. When a channel disappears, its last identity can remain available alongside current firings. The same rule applies to images, text, symbols and sensors. The learner receives no annotation identifying the important channel. A cue remembered from a previous step cannot reset its own age.

At each decision with retained signals KEV saves a baseline forecast for the visible observation and chosen action, plus one forecast per retained signal. Completion scores the difference in squared error. A provisional individual rating is replaced on completion. Recent evidence weighs more than older experience. A cue's support is accumulated gain divided by the square root of one plus its effective sample count.

The default lifetime is the square root of the current slot count in steps, initially four with 16 slots. During a linked action sequence, the last observation from a missing channel can keep competing for a slot until a replacement arrives, the sequence ends, or support falls below −1. That exception does not apply to individual sensory traces. A cue can still lose its slot under capacity pressure. Positive support extends its life, negative support shortens it, and support above one removes age-based expiration while capacity competition continues. The decision's `memory` reports ages, displacements or expirations, sustained signals, and signals that actually outlasted the default (`extended`). Presence alone cannot tell us whether a remembered cue caused a decision.

The episode receipt reports `cue_gain` across the stored cue forecasts and `extended_gain` for the subset past default lifetime. Each is the mean of baseline squared error minus cue forecast squared error on the terminal outcome. Positive means lower error, negative means higher error, and null means no eligible comparison. The counts report cue forecasts, so a single decision can contribute several. The room replay displays these values at the final step.

**Reusing situations**

The exact graph separates visible observations, retained channel identities, action menus and the latest observed nonzero sensor change paired with its action. A trace that earns longer retention can affect attention and approximate retrieval without creating a new exact state. Within a goal, the planner can borrow a route when an action has neither local ratings nor observed successors. A conflicting retained value from the same channel or a conflicting effect for the same action blocks borrowing. A visible signal that has earned sustained retention can also block a conflicting match. The remaining search slots interleave sensory features, sustained traces, relationships and learned pairs. The remaining differences receive learned penalties.

Matching starts with weighted shared cues. A shared cue that has misled earlier forecasts loses influence. A difference that did not hinder earlier transfers becomes cheaper to ignore. A weighted overlap of at least one half qualifies. The planning allocation controls both the search per cue and the shortlist size. Borrowed immediate rewards, successors and available completion estimates are evaluated against real observations.

**Learning from a whole episode**

The action's immediate predictor still learns from its own rating. A second predictor learns the terminal outcome on each credited decision. It compares each feature's earlier forecast with the action baseline, including sensor relationships, remembered features and active composite patterns. Improvement affects attention, pathway ranking and protection against retirement. A contradiction can send an early decision to replay even if its immediate cost had been accurately predicted.

Transfer between goals uses the predictive contribution of equality roles, sensor changes, residuals, modality relationships and compositions made entirely from those features. Unambiguous role slots can transfer across action names. The shared estimate supplies a prior that local evidence can override. Raw goal names and observation identities stay out of that shared predictor.

The `alternatives` field records `transfer` with the source state, shared cues, strength and estimates. A route can continue through a sufficiently similar successor. The planner reconsiders the available actions at each step. Borrowing adds no visits or rewards to the source state.

**Payoff and curiosity**

The planner computes an immediate payoff plus 0.9 times the expected future return. Observed successors receive weights based on recent transitions. Unknown outcomes and episode endings retain some probability with zero continuation. A slow mean competes with a fast predictor based on a planning-budget window of recent ratings in decision order. The planner also compares active features against the action's overall forecast.

For example, suppose a step costs 0.1 and leads to a reward of 1. With one observed transition, half the probability remains unassigned. The planner's estimated return for the observed move is `−0.1 + 0.9 × 0.5 × 1 = 0.35` before blending in feature estimates. The decision event reports `expected_reward` for the immediate effect and `expected_return` for the combined value. Only the immediate prediction is judged against the step rating. The separate `expected_completion` is a signed score in [−1, 1]. Real terminal outcomes give boundary values for route planning. The planner propagates completion estimates through observed transitions beside the discounted payoff. The selected successor supplies both values. Completion has no extra time discount, though uncertainty about transitions still weakens distant evidence. The decision event exposes `route_completion` and `compares_completion`.

The planner looks for actual endings in the most recent planning-budget visits to each state and action. It weights their signs with the same decay and denominator used for successor edges. Resets, missing feedback and edges omitted from the search contribute zero.

The action’s general feature forecast supplies one prior estimate. If there is a local route forecast, KEV gives it one unit of weight per recorded visit and gives the prior one unit. This prevents observations from unrelated states from drowning out evidence at the current state. Locally observed episode results are then blended with the route estimate.

If at least one option has completion evidence, the whole menu uses completion plus `0.25 × tanh(expected_return)`. Unobserved outcomes contribute zero to the completion term. With no such evidence the entire menu uses expected return. This keeps the comparison consistent when one action has a much larger immediate payoff. A successful long route can retain positive completion evidence even if its earliest discounted return is negative.

KEV can set a short-lived learning objective even when the client omits a goal. For each reachable action, it divides the most recent absolute prediction error by the square root of one plus its visits. It discounts the priority along observed routes and recomputes it on each decision. The chosen action's `objective` shows which prediction KEV is trying to resolve. Exploration, progress, skills and this priority can change the ranking without entering the recorded reward. This mechanism pursues prediction errors within the client's choices. The client controls the environment and supplies external outcomes.

**Recognizing an unproductive habit**

The learner blends actual local discounted returns with simulated returns, giving observations up to half the weight. It counts the most recent return for each distinct action in each completed episode at that state, scanning up to twice the planning budget. A loop followed by a different exit can supply evidence for both choices. It also monitors the same visible scene, similar situations, the same step number and action menu, and the wider goal and menu. Those broader groups can prompt exploration without creating local experience. Unmarked ratings are a fallback when episode data is absent. Known intermediate costs do not count as failures.

For each group the learner subtracts equal exposure and a sampling margin of one over the square root of the sample count from the dominant action's share. Positive excess is multiplied by the observed failure fraction. Local successes weaken broader warnings. Repeated visits within the current trajectory can trigger a separate probe without storing a synthetic loss. The strongest warning gives other choices an exploration bonus and a chance of a deliberate probe. The decision event records the source, per-group pressures and any probe.

#### How exploration changes with experience

1. For each action in this state, sum its recent signed outcomes and divide by one plus the number observed. Ignore actions already tried here in this trajectory when estimating reliability. The largest remaining positive estimate is `r`, or zero without positive evidence.
2. The exploration scale for an action is `sqrt(1 − r²) × (1 + min(0, terminal))`, where `terminal` is that action’s signed contribution from observed endings. Missing evidence contributes zero to the terminal term. A reliable route reduces exploration across the menu. Repeated direct failures further reduce the incentive to explore the particular action. Success counts and failure counts are never invented.
3. When the same action was already tried at this exact state, let `k` count such attempts in the current history window. Reduce its score by `max(0, score − immediate) × k / (1 + k)`. The adjustment applies only to the current decision. Repeated actions can still win, especially if they deliver immediate value. DREAM gets credit only for the part of its bonus that survives this adjustment.
4. If a habit warning prompts a probe, compare each alternative’s score gap with its exploration bonus. Each weight is `exploration_scale × exp(−0.5 × (gap / bonus)²)`. A zero bonus gives zero weight. The largest weight is the conditional probability of switching. If KEV switches, it samples among alternatives proportionally to the weights. This lets it decline a forced choice between well-established failures.

The live decision and room records include `exploration_scale`, `repeats` and `repeat_cost`. When a warning triggers an evaluation, `probe_chance` is conditional on that evaluation. These are decision heuristics. In tasks where repeating an identical observation and action is essential, revisit discounts may favor a detour. Measure efficiency alongside wins.

**Late ratings and skills**

A successful completion proposes a skill for every linked suffix. Failure weakens matching paths. Their votes follow completion independently of efficiency. Positive intermediate rewards can propose shorter subgoals within a single chunk. Those subgoals use the sign of discounted payoff. Missing immediate rewards are provisionally zero. Separate streams, resets, goal changes and intervening observations without actions break the chain.

The credit allocation sets the number of steps processed per transaction. A terminal rating starts at the last decision and follows actual parent links. Each transaction commits the updated learner and its position together. The live worker yields between chunks, resumes pending work on start, and records `credit_progress` events. The room evaluator finishes any additional chunks before saving the episode. This extends credit through the whole linked episode even when it is longer than the current allocation.

Each episode receipt or progress event reports `stream`, `endpoint`, `credited`, `newly_credited` and `pending`. Check `decision_models.pending_credit` for the number of episodes with work outstanding. A late cost restarts the affected part of the calculation. It updates discounted returns, planning evidence and subgoal votes while preserving earlier completion votes. A negative individual rating without a terminal flag can provisionally penalize a single-step skill. Once the episode reaches that decision, KEV removes the provisional penalty before applying the actual outcome. Each newly processed chunk extends the previous skill chain. Replay uses the most surprising eligible decision across all chunks after the last chunk commits. Completed historical runs are not rescored automatically.

**How KEV divides its work**

Each decision records `resources` and the underlying `resource_evidence` for its goal and interaction type. The default pool contains 80 shares. The operator can set `PATTERN_LAB_WORK_SHARES` between 40 and 160. Each subsystem reserves eight shares for discovery. Longer episodes take additional credit passes. Length alone cannot take discretionary shares away from memory or planning. Inactive subsystems receive no discretionary shares.

For each resource, let G be the decayed sum of signed improvements clipped individually to [−1, 1], W the decayed work, and N the effective sample count. The priority is

```text
priority = (max(0, G) + 1 / sqrt(1 + N)) / (1 + W)
```

Remaining shares are distributed proportionally, with fractional remainders determining rounding. The allocator applies a decay of 0.995 per decision, including when it reads older evidence. Cue models and retention apply the same decay on reads and updates. Work uses reproducible operation and storage counts. These approximate relative cost and do not measure elapsed CPU time or RAM.

| Resource | Units per share | Evidence of benefit | Work units |
|---|---:|---|---|
| Working memory | 1 slot | Improvement from retained cues | Cues scored / 16 |
| Planning | 2 search units | Rollout squared error saved over immediate prediction on actual return | Move and edge backups / 1,024 |
| Episode credit | 2 steps | Outcome prediction gain over the action baseline | Credited steps / 32 |
| Arithmetic | 1 operation per tree | Error saved by the previously preferred expression over persistence | Issued tree operations / 256 |
| Compound retention | 2 trees per action, width and target | Gain over simple expressions on channels with a nested forecast | Retained trees across channels / 32 |

With the default pool any one subsystem can receive up to 48 shares. The largest possible credit chunk is therefore 96 steps, and the largest possible expression has 48 operations. Those maxima cannot occur together. The action menu, sensory input limits and container limits remain independent. Long-term database size still depends on how many distinct situations and actions arrive.

For a fixed set of decisions, the credit updates use their original order. Feature, role and attention evidence decays by elapsed decision count when the relevant record is updated. Live choices made before a delayed reply can still differ from choices made with the reply already available. SQLite upgrades retain existing skills and evidence. Older rows start at clock zero. The learner tracks revisable votes for new positive feedback and indexes states as they are observed.

**Nested sensor forecasts**

Each observation issues forecasts for the next reading on that stream, conditioned on the action and sensor width. A channel index is a raw input. An operand such as `["multiply",0,1]` is a nested expression. For example, `"op": "add", "operands": [["multiply",0,1],2]` computes `(sensor[0] × sensor[1]) + sensor[2]`. The `operations` field counts the arithmetic operations in the tree.

Addition, subtraction, multiplication and division compete against the previous reading. The search combines useful trees with raw sensors and other trees, and rotates through provisional two-operation expressions. This allows discovery of a product that has no separate training label. Intermediate values can leave the normalized range. Invalid operations such as division by zero skip the affected forecast. An out-of-range final prediction incurs the maximum normalized error. Only in-range forecasts with past positive gain appear in the event. Their signed errors become sensor firings on the next observation.

The current arithmetic allocation bounds tree size and proposal count. The retention allocation limits compound candidates per action, width and target channel, ranked by accumulated gain per operation. These are work and storage budgets. The search samples combinations and can miss useful formulas. Resetting the stream discards pending predictions while retaining the learned trees.

**Text and idle learning**

Text matching continues to train prediction. Direct ratings influence the ranking of recurring responses and the threshold for waiting. For a failed action sequence, KEV can queue the largest discrepancy between predicted and observed return among decisions with alternatives, including an earlier decision. A negative unmarked rating can also request reflection. The arena uses gaps between episodes for one counterfactual and proposes up to two pathway combinations per block of 12 episodes or at the end of a shorter run. The episode trace records the DREAM result. The separate live server uses its idle loop. Idle work evaluates other available choices through the current transition graph. A proposal must beat the original move on the current graph with available completion evidence. It expires after a window of the planning budget squared in decision ticks and is checked again against updated estimates and local utility before use. Its bonus falls with exposure. A real completion updates trust only when the suggestion changed the winner from a strict loss to a strict win. Ties and deliberate probes do not earn that credit. Simulation contributes zero visits and rewards. Coactive pathways can form more specific conjunctions. Replay advances through unordered pair positions by a stride coprime to the number of positions. It saves a cursor per feature count. A repeated stable set can reach every pair without materializing the full list. Other contexts of the same size share that cursor, so coverage of a particular changing context is not guaranteed.

Equivalent groupings of the same unordered leaves reuse a definition. Text, immediate reward and completion forecasts each provide evidence for keeping a pathway. Positive gain on any of these or a dependent protects it. A leaf with no positive evidence can retire when a negative gain exceeds the square root of its effective sample count in magnitude after more than one effective observation. Replay can retry it after further proposals. Archiving preserves its definition.

The status API reports decision, transition, skill, role, pending reflection, raw transformation, compound expression and evaluated recall cue counts under `decision_models`. Counts include hypotheses that have yet to earn positive evidence. A statistical association between a feature and a reward can arise by chance. Establishing causal contribution requires comparing behavior with the feature masked.

These mechanisms are experimental. Their benefits, throughput and memory cost await measurement.

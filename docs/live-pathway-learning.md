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

Subsequent observed text is a proxy feedback signal for output routing. Action/effect counts estimate associations, including those following silence. Establishing that a message caused a change requires a separate experiment. Stream boundaries matter because a change of producer or sensor meaning within a stream can mix incompatible evidence. Storage growth, latency, retention quality and adaptation require measurement before drawing performance conclusions.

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

Use −1 for a known failure. Leave uncertain results unrated. Feedback can arrive after intervening observations or a restart. A retry with the same rating returns the original event. A conflicting rating receives HTTP 409. The stream and decision must match. Each rating, the changes it earns, and the feedback event commit together. Decisions created before this feature have no saved estimates to rate.

With no action list, KEV chooses among text outputs and waiting. The panel exposes the most recent decisions and rating controls. The live decision ID identifies KEV's choice. Outputs from the separately configured language model follow their own journal path.

### Experience and boundaries

Use one stream for a continuing trajectory. Send the next observation after applying the chosen action. A new observation on that stream supplies evidence about the preceding action's effects. Include `reset_context: true` on the first observation of each independent episode, including after a timeout or an environment reset. This clears transient cues, pending forecasts, and the current chain for that stream. Learned weights and outstanding feedback receipts persist. The model assumes actions were performed. A client that skips one should start a new episode before sending an unrelated observation.

A goal is a context key. Keep it consistent throughout a task. Streams have separate histories and share long-term models. For explicit choices, the same goal and action labels can reuse evidence across modalities. State-specific routes use exact observed state and the available action set. Generalization to new states comes from learned features and role bindings. Sensor channels use normalized values from 0 to 1 and consistent indices.

### How a decision changes the model

1. **Common firings and attention.** Sensory models, symbolic input, positions, word units, goals and sensor transformations produce named firings. Roles preserve equality patterns in windows of two through four items. For example, `amber teal amber` and `x y x` both yield `roles/010`. One binding per distinct signature enters attention. Representatives of each channel compete for a bounded set of places using relevance, progress and a bonus for limited exposure.
2. **Forecasts.** Per action, the learner rotates through arithmetic operations and pairs of sensor indices. Earlier successful expressions compete against the persistence forecast for each next reading. Signed residuals become fresh firings. The event shows the leading forecasts with positive past gain. This is single-operation search over raw sensors. The nested arithmetic experiment has a separate staged calibration procedure.
3. **Action selection.** The planner uses a local graph of real state transitions. It backs up discounted returns through unrated actions, reserving probability mass for unknown outcomes. A slowly changing mean competes with a fast estimate. Later feedback compares their original squared errors. Exploration combines limited exposure and a smoothed decrease in prediction error. The alternatives in the decision event include the components of this calculation. A score used for ranking can exceed one.
4. **Independent credit.** A direct rating updates the selected action. Each active feature competes to predict its reward better than the action's overall estimate. Positive accumulated improvement activates a specialist. It loses influence when the advantage disappears. Role hypotheses compete against literal labels using the same principle. Only roles whose bound token matches an available action can transfer a choice by identity. Text matching continues to train prediction. Direct ratings increasingly influence the ranking of recurring responses and the threshold for waiting.
5. **Skills and subgoals.** Positive feedback stores suffixes of the actual sequence of actions, up to 32 steps and stopping at a prior rated decision or trajectory boundary. A skill links an action, an expected intermediate state and a child skill. A matching successor gives the child a preference on the next decision. A mismatch weakens the parent. The model reconsiders available actions on every observation. Goal names, interaction boundaries and rewards come from the caller.
6. **DREAM and structure.** An explicit failure with alternatives queues a counterfactual search. Idle work evaluates other available choices through the current transition graph. The resulting proposal gets an exploration bonus on a later matching decision. Simulated choices add zero visits and zero rewards. Coactive pathways can form more specific conjunctions. Equivalent groupings of the same unordered leaves reuse a definition. Order-sensitive firings retain their identity. A pathway with positive reward-prediction gain is protected from retirement based solely on text errors.

The status API reports decision, transition, skill, role, pending reflection and transformation counts under `decision_models`. The decision, feedback and counterfactual journal entries distinguish observed events from simulated alternatives. A useful prediction can be correlated with a reward for incidental reasons. The credit estimates measure predictive value. Establishing a causal contribution requires comparing behavior with the claimed feature masked.

These mechanisms are experimental. Their benefits, throughput and memory cost await measurement.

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

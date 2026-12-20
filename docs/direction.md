# KEV development direction

For work after the simulated room milestone, follow the [KEV development directive](development-directive.md). It builds on this design and starts with a controlled test of transfer to unseen combinations.

**Build one continuously learning network that can acquire new abilities through experience.** Start with small models for local signals. Let the network discover which activations belong together, turn useful combinations into reusable models, and learn when to act from the consequences. A word, a moving shape, a sound and the effect of an action should all be able to participate in the same learned relationship.

This document describes the proposed architecture and build order for `feature/developmental-learning`. Read it alongside the [mark and language experiment](live-learning.md), [runtime and storage design](runtime.md) and [experimental controls](experiments.md). The interfaces, world and milestones below are proposals.

## The first milestone

Give KEV a small room with two visible marks. Send a short text cue, remove it, then reveal the marks in randomized positions. KEV can move, wait, touch a mark or emit a symbol. The room reports what changed and whether the touch succeeded. The learner must discover which mark the cue refers to, remember it across a delay, and learn which actions reach it.

Suppose the cue is `mip`. A bent mark sits on the left in one trial and on the right in the next. Touching it earns positive feedback. Later the room reverses the movement controls. Watch whether KEV changes how it moves while retaining what `mip` refers to. Then show a familiar pair in an unfamiliar arrangement and measure its first choice before providing feedback.

This experiment brings together language, perception, memory and action. Keep text-only streams, passive sensory learning and other environments as independent ways to develop and evaluate the same network. A person should be able to teach a word through examples, use it later in an instruction and inspect which experiences influenced the response.

## What we can build on

| Existing component | What it supports now | Next change |
| --- | --- | --- |
| [DevelopmentLab](../pattern_lab/development.py) | Incremental vector prototypes, one winning ID per modality, simultaneous pair discovery, association ranking and explicit SQLite save/load | Accept several located activations per modality, track order and test a pattern's contribution on later events |
| [Hierarchy](../pattern_lab/hierarchy.py) | Evaluating combinations against binary outcomes, limiting growth and protecting dependencies | Reuse the evaluation and retirement ideas for delayed outcomes and multiple tasks |
| [Visual detectors](../pattern_lab/models.py) and [associations](../pattern_lab/associations.py) | Fixed grid features and word co-occurrence | Retain as baselines while adding local trainable models and spatial relations |
| [Live engine](../pattern_lab/live.py) and [API](../pattern_lab/api.py) | Queued observations, event history, dialogue retrieval, byte statistics and optional external generation | Give the developmental graph a durable place in the live loop and track the origin of each output |
| [Prototype experiment](../examples/development_experiment.py) | Four paired vector classes with small held-out perturbations | Test new arrangements, shuffled labels, changed rules, memory after restart and transfer |

The earlier 100/100 result measured retrieval of one of four familiar codes under mild noise. Its text inputs were numeric codes. A meaningful language evaluation needs real ordered text, unseen combinations and an independent measure of what the response accomplishes.

## Architecture

~~~mermaid
flowchart TD
    Inputs[Text, images, sound, sensors, feedback] --> Adapters[Local sensory models]
    Adapters --> Graph[Active models and learned pathways]
    Graph <--> Memory[Working memory and retrieval]
    Graph --> Discovery[Pattern proposals and evaluation]
    Discovery -->|Promote, merge or retire| Graph
    Graph --> Choice[Evaluate actions and waiting]
    Choice --> Actions[Movement, interaction or communication]
    Actions --> World[Sandbox world or participant]
    World --> Inputs
    Graph --> Journal[Evidence and decision history]
    Choice --> Journal
    Journal --> Replay[Bounded replay and consolidation]
    Replay --> Discovery
~~~

### One language for model activity

Give every model an ID and version. Every firing is an occurrence with its own ID. Two identical marks at different positions must remain distinguishable. Keep the originating observation and the contributing occurrences so a user can trace a response back to the input.

A proposed Python interface follows. Times use a simulation clock during experiments and a monotonic run clock during live processing. The journal assigns a stable order when times tie.

~~~python
@dataclass(frozen=True)
class Activation:
    id: int
    session: str
    observation_id: int
    model_id: str
    model_version: int
    start_ms: int
    end_ms: int
    strength: float
    origin: str  # external, action, recall, replay, teacher
    region: tuple[int, int, int, int] | None
    parents: tuple[int, ...]

class Detector(Protocol):
    def fire(self, context: Context) -> list[Activation]: ...
    def update(self, evidence: Evidence) -> None: ...
~~~

Keep inference and learning callable separately. A frozen evaluation uses the same inference code. Register trusted adapters at startup. Incoming requests carry data and model IDs only. A learned model consists of parameters, references and a supported operation selected from the registry.

| Stream | Initial observation | Relations available to learn |
| --- | --- | --- |
| Text | Ordered UTF-8 bytes, offsets, speaker, turn boundary and elapsed time | Repeated chunks, word order, replies, corrections and silence |
| Vision | Pixel samples or overlapping patches with coordinates and frame time | Displacements, edges, arrangements, motion and persistence |
| Audio | Timestamped windows of normalized frequency-band energy | Repeated sound sequences and alignment with speech or objects |
| Environment | Sensor values, contacts, visible changes and previous action IDs | Which actions tend to produce which changes under a given condition |
| External model | Versioned activations or bounded numeric vectors with channel metadata | Relationships to other models, sensor events and outcomes |

Keep input quality, missing observations and observed absence distinct. Session identity follows the participant or environment across REST and WebSocket connections. Explicitly pair sessions for shared experiences. Prevent accidental associations between unrelated users.

### Start with small trainable models

1. Extract local inputs. For vision, slide a shared 3×3 patch model over a grid. For text, expose byte IDs and short ordered windows. For continuous sensors, track a running scale using past samples.
2. Keep the existing prototype learner as a comparison. Try a small neural unit with nine inputs, four hidden activations and nine reconstruction outputs for a patch. Train with bounded online gradient updates on observed pixels. Compare against raw pixels and prototypes on downstream recognition. A low reconstruction error alone can reward copying.
3. Emit a sparse selection of activations with positions and strengths. Record how frequently each unit wins. Detect units that always fire, duplicate another unit or never contribute.
4. When a relation earns promotion, start it as an explicit detector. Train an optional tiny network on its component strengths, relative positions and time gaps. Use later verified examples and near misses to learn tolerance. Keep the original detector available for comparison and rollback.
5. Let promoted models fire through the same interface. Index detectors by their required inputs so a firing wakes relevant dependents. Store shared definitions once and keep individual occurrences separate.

A model can recognize an exact relationship before it acquires tolerance. Record the similarity score and the evidence for each required component. Calibrate thresholds against held-out variations and unrelated inputs. Measure false positives as the pattern library grows.

### Discover relationships without exhausting memory

For each new firing, query a bounded index of nearby occurrences in the same session. Propose a small sample of spatial, simultaneous and ordered pairs. Track the lag or displacement explicitly. For example, a cue followed by a mark within three ticks and the same mark followed by the cue represent different proposals.

Use Hebbian learning to accumulate association evidence. Count how often B follows A within the allowed window, how often A had a chance to be followed, and how often B occurred in comparable windows overall. Close an opportunity only after the window ends. Count each opportunity once. Compare the conditional rate with the baseline and require repeated evidence across episodes. A common background signal can otherwise look relevant to everything.

Keep associations separate from definitions. Seeing `mip` can bring a mark to mind. The occurrence of the word supplies evidence for the text detector. A recalled mark carries its recall origin until a sensory event verifies it.

For pattern construction:

- Canonicalize interchangeable inputs. Preserve order, repeated occurrences, spatial offsets and allowed gaps. Flattening everything into a set would collapse `ab`, `ba` and repeated letters.
- Reserve a small proposal budget for unfamiliar combinations. Rank the remainder by observed support, novelty and expected improvement over existing models. Expire low-support proposals and cap the pair statistics themselves.
- Evaluate candidates on later observations. Compare the current network with a version that also has the candidate, using the same evidence and compute budget. Track recognition errors, action reward or message success according to the task.
- Promote candidates that repeatedly improve results enough to cover their cost. Permit further composition on subsequent ticks. Use acyclic definition dependencies and explicit delays for recurrent activity.
- Compare models with similar activation histories on cases where they disagree. Merge only after verifying that downstream behavior survives the substitution. Version the change and retain a rollback record.
- Retire low-utility leaves first. Protect dependencies used by active models. Archive infrequent abilities with their definitions and test reactivation when the context returns. Apply a storage limit and remove only unreferenced records.

Track occupied slots, rejected proposals, replacements per thousand observations, unique signatures, maximum depth, time per tick and retained skill. A full pool with stable useful models has different implications from a full pool whose members change every few ticks.

## Continuous activity, memory and decisions

Run one serialized learner per experiment. Feed it from a durable input journal, a timer and pending outcome deadlines. A quiet period can trigger retrieval, waiting, consolidation or a scheduled action. Put a budget on activity per tick and sleep until the next event or deadline when the budget is spent.

~~~text
read the next event or due timer
restore the relevant session context
activate existing models and retrieve related memories
advance partial matches and expire old opportunities
score eligible actions, including wait, using prior knowledge
record the choice, alternatives, evidence and expected consequences
resolve feedback for earlier decisions whose outcomes are now known
update local weights and evaluate proposed graph changes
commit the event cursor, model changes and pending outputs together
deliver committed actions with stable IDs
~~~

The decision on a tick can use current sensory evidence. Training on a result affects later decisions. Feedback must identify the earlier action or a declared outcome window. Leave ambiguous outcomes unresolved. A delay, an unanswered message and explicit negative feedback can mean different things.

| Memory | Contents | Retention rule |
| --- | --- | --- |
| Immediate | Current activations and locations | Release after the tick unless referenced |
| Working | Recent cues, partial matches, pending actions and deadlines | Decay by time, enforce a per-session size limit |
| Episodic | Selected experiences and their consequences | Sample successes, failures, rare contexts and changes under a storage quota |
| Semantic | Models, relationships, versions and support | Keep reusable knowledge and dependencies while useful |
| Procedural | Action values, learned sequences and their contexts | Re-evaluate after changes and preserve successful earlier strategies for comparison |

Start internal activity with one bounded retrieval pass per timer tick. Decay recalled strengths, suppress immediate repeat firings and log the origin chain. Replay may train on a stored example, with a separate replay count. Each original event contributes once to independent support. Test delayed recall with retrieval disabled and measure idle CPU load.

### Future consolidation cycle

The short-term store (STS) should hold recent external observations, activations,
unresolved matches and experiences that are still being evaluated. The long-term
store (LTS) should retain established definitions and weights, useful episodes,
archived abilities and information about the evidence behind each one. A model
can move between active memory and the archive as its usefulness changes.

A future sleep or dream cycle can use periods of low incoming activity and
available compute to revisit selected STS and LTS records. Begin with replay of
actual stored experiences, comparing recent learning with older skills. Consider
candidate merges, improved detector parameters and removal of redundant or obsolete
records. Recheck changes against held-out experiences and dependency constraints
before committing a new network version. Retain enough information to reverse a
change if previously learned abilities deteriorate.

Use a fixed time and replay budget, yield when live input arrives, and distinguish
replayed or internally generated activations from independent external evidence.
Record which memories contributed to a proposed change and how the change affected
recognition and task performance. This idea extends the existing bounded retrieval
and consolidation plan. It can be investigated after the live temporal learning,
persistent memory and initial environment benchmarks are established.

### Learn what to do and when to communicate

Start with a small action-value model per available action. Each estimates the expected return from active features. Use a seeded exploration schedule inside the room. Log the chosen action's probability, the values of alternatives and the features that contributed. Initially update only the responsible action and features after immediate feedback.

For delayed tasks, store a short sequence of decisions and decay each decision’s eligibility for credit over time. A first implementation can use the following update, with future value set to zero at episode end.

~~~text
error = reward + discount × best_future_value − chosen_value
weight_change = learning_rate × error × eligibility
~~~

Compare against a fixed policy, a random policy and the same action learner with graph growth disabled. Vary actions under matched starting conditions to test whether they cause the observed changes. Give novelty a small, separately measured exploration budget. Evaluate success with the external task score so the system cannot earn credit simply by generating activity.

Communication uses the same choice mechanism. Begin with waiting, emitting an observed symbol, or selecting a learned chunk. Learn the effects of timing, response content and corrections. Preserve speaker identity and the exact text span behind a chunk. Permit a larger action to sequence learned chunks after its components prove useful. Score whether a listener can identify or act on the intended object, including on unseen combinations.

Ollama can play a partner, provide varied prompts or suggest feedback. Tag every contribution with its source. Run the independent evaluation with the external model disconnected. The console should show who produced every message.

## Building the room and the experiments

Implement a deterministic grid world with a seeded `reset(seed)` and `step(action)`. The world owns the answer key, object identities and reward rule. The learner sees the rendered grid, permitted text and sensor events, its own actions and subsequent feedback. Keep the evaluator's private state in a separate object. Use a fixed episode budget and record the seed, settings and action trace for replay.

Begin with two targets and a single decision. Balance cue identity, side and distractor. Randomize invented names per run. Introduce movement only after the choice task works. Add a time limit, a small step cost and explicit terminal feedback. Make waiting useful on incomplete trials by revealing a missing cue later. Measure unnecessary waiting on complete trials too.

| Stage | Exercise | Measurement |
| --- | --- | --- |
| 1. Recognition | Repeat local visual and text structures amid distractors | Precision, recall, duplicate rate and cost |
| 2. Movement | Change position and speed of familiar marks | Recognition at held-out positions and tracking errors |
| 3. Partial evidence | Hide part of a mark or delay a cue | Accuracy, false alarms and appropriate waiting by delay |
| 4. Grounding | Pair arbitrary words with marks across different partners | Retrieval both ways, with shuffled pairings as a control |
| 5. Agency | Let the learner choose a target and move toward it | Success, steps and reward against fixed and random policies |
| 6. Adaptation | Reverse movement controls midway through a run | Experiences to recover and retention of cue meanings |
| 7. Communication | Give another participant access only to KEV's message | Listener success, false emissions, omissions and timing |
| 8. Composition | Withhold a familiar color and shape combination or ordered pair | First-attempt success on withheld combinations |
| 9. Transfer | Change the room, partner, font or sensor channel | Examples needed compared with a fresh learner |
| 10. Continued development | Alternate tasks and revisit old ones after restart | Retention, interference, memory growth and latency |

Run a parallel text curriculum from the beginning. Stream ordinary turns, invented words, repeated phrases, paraphrases and corrections. Hold out entire conversations and speakers. Test order with reversed phrases, memory with intervening turns and response timing with deliberately incomplete messages. Add new channels through adapters and use the same evaluation pattern for sounds, telemetry and other environments.

### Proposed first acceptance test

Use five recorded seeds, 400 balanced training episodes per seed and 100 fresh evaluation episodes per seed. Freeze learning during evaluation and clear episode-specific state between trials. The first room uses two equally likely targets and one left or right choice. Chance accuracy is 50%. Set these initial engineering targets before running the experiment.

- Reach at least 80% mean held-out accuracy and report every seed. Compare with a frequency baseline, a fixed feature learner and a learner with composition disabled.
- Verify that removing the cue or shuffling its meaning eliminates the advantage. Investigate high scores on these controls for accidental information leaks.
- Reverse the controls and measure episodes to regain 80% over a rolling 50 trials. Recheck recognition on the original cue task. Report failures to recover within the trial budget.
- Reload a checkpoint midway and compare the resumed decisions and model changes against an uninterrupted seeded run.
- Disable the learned pathways used on successful trials. Measure the performance change, then restore them and repeat. If the simpler learner performs equally well, record that result and investigate which task actually requires composition.

These targets apply to the first room. Set separate criteria for language, transfer and each new environment. Publish run settings, per-seed results, failures and resource consumption together.

## Implementation sequence

| Order | Where to work | Deliverable and verification |
| --- | --- | --- |
| 1 | `pattern_lab/live.py`, `api.py`, `store.py` | Journal session-scoped activations from REST and WebSocket. Verify ordering, deduplication and isolation with interleaved sessions. |
| 2 | `models.py`, `development.py` | Add located patch and byte models behind the shared interface. Verify multiple occurrences, frozen inference and weight updates. |
| 3 | `development.py`, `hierarchy.py` | Add timed relations, candidate competition, promotion and retirement. Verify order, lag boundaries, reuse of child models and bounded growth under noise. |
| 4 | `store.py`, `live.py` | Automatically checkpoint model versions, weights, statistics, timers, random state and pending decisions. Exercise crash recovery and deterministic replay. |
| 5 | Proposed `world.py` and `examples/room_experiment.py` | Implement the seeded room, private scoring and control policies. Validate mechanics with a scripted evaluator and balanced random trials. |
| 6 | Proposed `policy.py`, `live.py` | Connect decisions, delayed credit and communication. Test recovery, waiting and behavior with the external partner disconnected. |
| 7 | `panel.html`, `api.py` | Display the room, network, decisions, evidence, memory and resource use from committed events. Verify reconnection and history recovery. |
| 8 | `examples/`, `tests/` | Automate the curriculum, comparisons and restart checks. Save a reproducible result summary per run. |

### Persistence and live controls

Extend the existing snapshot format with a schema version and migration for earlier prototype snapshots. Use a single SQLite writer. Commit the processed journal cursor, graph changes, pending feedback and queued outputs atomically. Persist deadlines as simulation ticks or remaining durations. Preserve random generator state. On recovery, replay only unprocessed observations and use action IDs to deduplicate delivery. Bound journal growth through checkpoint-aware retention.

Start resumes the current experiment. Stop pauses input and internal timers at a committed boundary. Restart reloads the last committed state. Give a fresh experiment a separate ID and explicit control. Keep all experiments in the restricted sandbox with finite CPU, memory, process, disk, action and time budgets. Limit actions to the simulated world and panel. Run benchmark containers with networking disabled and a dedicated writable experiment volume.

### What the panel should let us inspect

- **Environment and communication** show the learner's current view, incoming text, selected actions, messages and silence. Give the evaluator a distinct view for hidden answers after scoring.
- **Network and timeline** show active pathways, firing strengths, timing, model versions and parent occurrences. Selecting a model reveals where it came from, what uses it and when it last helped.
- **Memory and development** show recent cues, retrieved episodes, candidate promotion, merges, retirement and restored abilities.
- **Decision inspector** shows candidate actions, estimated returns, exploration, selected evidence and the eventual outcome linked by decision ID.
- **Resources and benchmarks** show queue delay, tick latency, model counts, replacement rate, storage use, held-out scores and baselines.

Use the committed journal for history. On reconnect, fetch missing rows in order before advancing the durable display cursor. Keep browser delivery off the learning loop so a slow viewer cannot change experiment timing.

## Long-term test

Start two instances from the same seed and give them different histories. Teach one through text and visual demonstrations and the other through interaction with a room. Give both the same unfamiliar task, then exchange their learning environments. Compare what each transfers, how quickly each adapts and which prior abilities survive. Repeat across seeds with equal experience and compute budgets.

The question for each new capability is whether KEV acquired it from experience, which learned pathways made it possible, and how well it survives a change in context.

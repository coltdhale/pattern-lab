# KEV development directive

**First prove that KEV can use familiar parts in a new situation. Then make those parts useful for action, memory and communication.**

This is a work order for development after the simulated room milestone at `ce98cd7`. It sets the sequence for the next six milestones. The architecture is described in [Development direction](direction.md), the evaluation protocol in [Experiments](experiments.md), and the process and storage boundaries in [Runtime](runtime.md). Everything below the baseline is proposed work. Numerical targets are initial engineering decisions. Record any changes before running the affected evaluation.

## 1. What we are trying to build

Build one continuously learning system per experiment. Start with small detectors that turn observations into events. Let useful combinations earn their own persistent identity. Each learned detector can become an input to another detector, a memory cue or evidence for a decision. Actions change the environment, and their consequences help determine what the network keeps.

A successful demonstration should be understandable without inspecting the code. A person teaches KEV several objects and names, shows two familiar objects together for the first time, then changes their order. KEV describes the new arrangement, waits if the view is incomplete, learns from a correction and later uses one of the same names to find an object in a different room. The operator can follow the evidence for each decision and test what happens when a contributing pathway is removed.

Give KEV generic operations for comparing, combining, remembering, binding occurrences to roles, acting and learning from outcomes. Keep vocabulary, meanings, useful combinations, response content and preferred timing open to experience. Keep the external evaluator, action permissions and resource ceilings outside the learned network.

### Baseline to preserve

| Recorded result | What it establishes | Open question |
| --- | --- | --- |
| Reward hierarchy succeeded on 500/500 choices across five seeds. Disabling its learned definitions reduced success to 250/500. | Learned combinations affected decisions in a two-choice task. | Will the same knowledge help with an unfamiliar pairing? |
| Movement succeeded on 500/500 trials with familiar marks. After controls reversed it scored 0/500, then 483/500 after further training. | KEV can adjust a learned action policy. | Can a learned pathway replace the room adapter's reliance on known regions and 20 joint contexts? |
| Delayed recognition reached 600/600. Some temporal pools still filled after admission improvements. | Bounded temporal learning can recover a controlled association. | Which retained relationships improve a later task under pressure? |
| The live worker logs sensory learning. Separate image associations and text transitions supply local output candidates. | Input, learning and output can be observed live. | Can the developing graph determine both what to communicate and when? |

Preserve these baselines as independently selectable comparisons. Keep existing room databases, the live journal and operator checkpoints separate from new experiments. See [recorded room results](experiments.md#simulated-room-milestone).

### Work sequence

| Milestone | Question that unlocks the next step | Evidence to deliver |
| --- | --- | --- |
| 1. Transfer | Can familiar parts solve a new combination on the first attempt? | Locked evaluation, matched controls and pathway removal |
| 2. Shared decisions | Do discovered pathways change actions in more than one task? | Decision traces, intervention results and a live replay |
| 3. Memory and DREAM | Does consolidation improve retention within a fixed budget? | Three matched histories and a tested rollback |
| 4. Communication | Does another participant benefit from KEV's choice to speak or wait? | Listener outcomes, timing and correction tests |
| 5. Continuous world | Can the loop run across interruptions, changes and restarts? | Bounded endurance run and recovery report |
| 6. Continued development | Does prior experience reduce the work of learning a different skill? | Crossed learning histories, transfer curves and retained skills |

Build instrumentation and safety checks alongside each milestone. A failed experiment can still deliver working software. Record the failed claim and run the smallest diagnostic that distinguishes likely causes before expanding the task.

## 2. Rules for every experiment

1. **Separate the learner from the answer key.** The evaluator owns scene identity, hidden goals, vocabulary, splits and scores. Pass rendered observations, permitted metadata and consequences of executed actions. Inspect the serialized learner input for label leaks, including sample indices, timing, filenames and ordering.
2. **Score before learning.** Commit the forecast or choice against the visible information and current revision. Reveal the target later. Associate feedback with a decision ID and apply it once. Missing feedback remains unresolved. Even a co-timed caption must be hidden from an image-to-text forecast.
3. **Use the live path.** Drive the same observation, decision and update functions from a deterministic simulated clock or a live scheduler. Training is continuous. Frozen probes run in isolated copies, with transient context reset between independent trials and no learning, replay, delivery or shared cache writes.
4. **Preserve provenance.** Record external observations, demonstrations, teacher output, self-generated actions, recalls, replay and evaluator messages separately. Count an original observation once toward independent support. Echoes, retries, repeated retrieval and replay cannot create new confirmations.
5. **Compare fairly.** Begin with five independent seeds, 0 through 4. Match exogenous observations, starting conditions, action opportunities and compute limits across variants. When actions change future inputs, record the divergence. Report every seed, paired differences, aggregate denominators and uncertainty across runs. Treat renderings of one pair as related samples.
6. **Lock the test.** Develop on training and validation families. Freeze code, settings, splits and evaluation rules before final probes. A test used to guide changes becomes development data. Generate a fresh locked family for the next claim. Keep final probes out of all retrieval, consolidation and checkpoint selection.
7. **Bound the experiment.** Specify time, event, action, disk, memory, CPU, graph, queue and output limits before starting. Stop on a breached hard limit. Report incomplete runs and censored observations separately. A dropped input cannot count as evidence that a feature was absent.

### Isolation and recovery

Run every learner, evaluation and replay inside the restricted sandbox. For offline trials use a non-root process, no network, read-only root, all capabilities dropped, no new privileges, one CPU, 512 MiB memory, 64 processes and a bounded writable scratch area. Supply only the experiment's scoped data. Keep Ollama disconnected. Set a wall-clock deadline and an output quota for each run. Refuse to start a trial if its required controls are missing.

For live work, follow the [process boundary plan](runtime.md#process-boundaries). Keep authenticated ingress, storage and delivery in the trusted service. Move the learner behind bounded local messages before adding new external producers. The current shared web and learner container is a prototype. Keep secrets, host paths, the Docker socket, executable uploads, arbitrary network access and real-world actuators outside the learner. Accept only validated data and registered operations. Limit actions to the simulated environment and authorized panel outputs.

Before any migration, back up SQLite consistently, verify the backup opens, migrate a disposable copy and compare model definitions, decisions and pending work after reload. Use explicit schema versions. A failed migration must leave the prior database usable. Never run acceptance trials against an operator's active session.

## 3. Milestone 1 · Prove transfer

**Build this first.** Implement a proposed `examples/transfer_experiment.py` and `tests/test_transfer.py`. Keep the generator and scorer outside the learner. Reuse [SensoryLab](../pattern_lab/sensory_lab.py) and its existing patch, byte and temporal detectors. Begin with private descriptions so silence cannot conceal a recognition failure.

### 3.1 Construct two independent trials

Draw eight binary marks from recurring strokes. Include mirrors and equal-ink distractors. Assign each mark a distinct invented word of equal byte length using a seeded random permutation. Vary position, scale and spacing without encoding the word in the renderer. Pass pixels and ordinary UTF-8 demonstrations. Keep bounding boxes, word lists and object IDs private.

Arrange the eight identities around a hidden shuffled cycle. For a first mark at index i, an offset d selects the second at (i + d) modulo 8. Exclude self-pairs. Start each trial with empty learner state.

| Trial | Training offsets | Validation offsets | Final test offsets | Interpretation |
| --- | --- | --- | --- | --- |
| Ordered pairs | 4, 5, 6, 7 | 1 | 2, 3 | A reversed test pair occurred during training |
| Strict pairs | 2, 3, 5, 6 | 4 | 1, 7 | Both orders of every test pair were withheld |

Each trial has 32 training, 8 validation and 16 test pairs. Present 20 isolated demonstrations per mark, then 40 scenes per training pair. This gives 1,440 teaching examples per seed. Use 20 fresh renderings per validation and test pair, giving 160 validation and 320 final probes. Generate a separate balanced set of fresh renderings of familiar pairs. Verify counts, positional balance, word uniqueness, disjoint pair assignments and the strict reverse exclusion in tests. Reject ambiguous renders and count rejections by class.

Begin with clean scenes. Add caption delays, movement, irrelevant speech, omitted captions, noise and missing observations one factor at a time. Repeat with the speaker describing the rightmost mark first. Run a separate spatial test with familiar identities at locations excluded during training. Report each condition independently.

### 3.2 Implement the minimum learning path

1. Keep each firing's location, time, byte span and source ID through composition. Two firings of one model can occupy different roles. Preserve a set of IDs only as a comparison.
2. Learn recurring byte spans and local visual structures. Compare exact recognition with tolerance learned from later variants and near misses. Record missing parts, false positives and calibrated scores separately.
3. Strengthen links when a region and a chunk recur within a permitted delay. Track how often each could have occurred, including unpaired opportunities. Compare conditional frequency against the chunk's background rate. Confirm on later observations with different neighboring marks. A common word should earn little advantage from frequency alone.
4. Learn which spatial role predicts each output position. Test competing assignments on demonstrations. Keep content and position separable so the same chunk can fill either position. Let the reversed speaker convention change the learned mapping.
5. Decode a bounded sequence from observed chunks and bindings. Log the best private description, alternatives and evidence before any update. Count missing or invalid descriptions as errors. Keep a lookup of complete scenes as a baseline only.
6. Trace at least one promoted detector into a later learned parent. Disable the relevant detector in a frozen copy, repeat identical probes, restore the original revision and repeat again. Compare with disabling an unrelated detector of similar use.

### 3.3 Decide what the result means

Report exact whole-description accuracy, accuracy by position, swaps, omissions, unseen correct strings, cost and examples to criterion. Compare against whole-scene lookup, unordered counts, fixed pairs, primitive features with the same decoder, and the same learner with composition disabled. Choose the strongest trained baseline on validation. Shuffle scene-caption links in a separate control while preserving frequencies. A consistent new vocabulary is learnable and is a different test from broken pairings.

**Advance the transfer claim** when mean familiar accuracy reaches 95%, each unseen-pair trial and the held-out location test reach 80%, and the strict trial beats the strongest trained baseline by at least 10 percentage points. Require evidence that order follows demonstrations, targeted removal hurts the relevant cases, restoration recovers them and shuffled links remove the grounding advantage. Report weak seeds. Investigate any strong shuffled result before accepting a pass.

If familiar performance fails, inspect perception and chunk recovery independently. If only order fails, inspect lost locations and role bindings. If the strict trial fails, inspect memorized pair shortcuts. If a simpler learner ties, report the capability and withhold the claim that hierarchy helped. Keep the simpler implementation as the reference for the next challenge.

## 4. Milestone 2 · Make discovered pathways drive decisions

Extend the successful transfer path into [policy.py](../pattern_lab/policy.py) and [live.py](../pattern_lab/live.py). Preserve the existing joint action values, reward hierarchy and dialogue retrieval as switchable controls. Introduce a separate graph-driven policy. First run it silently against recorded inputs, then let it act in an isolated room. Only executed actions receive observed rewards.

### One contract for all small models

| Record | Required fields |
| --- | --- |
| Observation | Experiment, session, stream, actor, event ID, sequence, time, origin, quality and bounded payload |
| Occurrence | Instance ID, definition and revision, time interval, extent or byte span, strength, parents with roles and original evidence |
| Definition | Operation, inputs, parameter revision, dependencies, status, support, cost and measured benefit by task |
| Prediction | Visible evidence, target and horizon, alternatives, score, issue time and later resolution |
| Decision | Context revision, available actions, values, exploration probability, contributing occurrences, chosen action, deadline and delivery ID |
| Feedback | Unique feedback ID, decision ID, permitted source, outcome, delay and optional correction |

Keep observation adapters small. Text supplies bytes and turn information, vision supplies pixels or patches, sensors supply timestamped quantities and audio can later supply bounded frequency windows. A trusted external model may supply versioned vectors. Compare [tiny trainable units](../pattern_lab/micro_models.py), exact detectors and prototypes on downstream behavior with equal budgets. Retain a neural unit only where it adds measurable value.

### One cycle for input, consequences and internal activity

1. Accept and deduplicate an observation, feedback event or due timer. Load the relevant session and last committed graph. Process fresh evidence before a reply due at the same time.
2. Fire affected detectors through reverse dependency indexes. Continue partial matches, expire stale bindings and retrieve a bounded selection of related memories. Keep source occurrences available for inspection.
3. Estimate outcomes for permitted actions, including waiting. Score candidates using existing knowledge. Record alternatives and the selected action, or a future time to reconsider. Invalidate pending drafts when their context changes.
4. Resolve earlier predictions and link outcomes to executed actions. Start with the existing eligibility traces for delayed reward. Compare immediate credit, decayed credit and no credit under identical schedules. Leave ambiguous outcomes unassigned.
5. Update models and propose changes for subsequent decisions. Commit journal progress, model changes, timers, random state and outgoing actions atomically. Publish committed outputs using stable IDs and deduplicate retries. Yield when work is exhausted.

### Make growth earn its cost

Use recurrence to nominate a candidate. Compare its future predictions against a simpler alternative on the same opportunities before promotion. Track loss improvement, action benefit, downstream reuse, novelty, reliability, overlap with existing definitions and measured memory and execution cost separately. Vary actions in matched simulations to distinguish effects of intervention from coincidence. Keep any combined ranking formula versioned and test it against frequency-only and random retention.

Canonicalize symmetric relations while preserving order, direction, location and variable roles where they matter. Index by required inputs. Bound neighborhood searches, reserve a small exploration sample and compare sampled discovery with exhaustive search on small traces. Preserve a rare detector that demonstrably helps a task. Test suspected duplicates on cases where they disagree before merging. Retire unreferenced low-benefit leaves first. Reject cycles, dangling references and unbounded firing chains.

**Acceptance test.** Teach a cue through passive demonstrations. Reuse its learned associations in both description and target choice with randomized object positions and no fixed mark centers. Compare full, primitive-only, growth-disabled and relevant-path-disabled runs. Show the shared definition IDs and the consequences of disabling and restoring them in both tasks. Then test movement with delayed rewards. Report first choices, success, steps, learning speed, control reversal and performance on the original cue task. A model listed in a trace earns credit only when an intervention changes the result reproducibly.

## 5. Milestone 3 · Build memory and test DREAM

Use one versioned store with distinct retention policies. A record can reference an existing observation or definition without copying its evidence.

| Memory | Keep | Release or promote |
| --- | --- | --- |
| Working | Current bindings, recent cues, drafts, open predictions and deadlines | Resolve, expire or summarize within a session. Pin unresolved decisions until settled or explicitly expired. |
| Short-term storage (STS) | Recent ordered events, tentative links, errors and new skills under evaluation | Age out resolved context. Promote independently confirmed structures and sample useful episodes. |
| Episodic memory | Selected sequences of visible evidence, decisions and consequences, including failures and rare changes | Balance by task, age and outcome under a byte quota. Preserve original provenance. |
| Long-term storage (LTS) | Semantic definitions, procedural skills, parameters, utility histories, dependency links and archived revisions | Revalidate, compact, reactivate or retire after checking dependents and retention. |

Separate durable journal recovery from selective experience retention. Compact only behind a verified checkpoint. Retain enough information to audit decisions under the configured retention policy and show explicit gaps when detail expires.

### DREAM is an interruptible consolidation experiment

1. Start when no eligible input or urgent timer is pending and resource headroom is available. Begin with at most 32 replayed episodes per cycle, one bounded operation per slice and a 10 ms foreground yield target. Measure actual overruns. Skip sleep if a safe working copy will exceed the quota.
2. Pin a committed base revision. Sample recent surprises, repeated failures, rare successes and older skills. Reserve a disjoint development set for checking proposed changes. Keep final evaluation data inaccessible.
3. Replay stored experience in original order in a private copy. Track separate replay counts. Propose longer relationships, revised parameters, merges or retirements. Do not issue external actions or treat hypothetical outcomes as observed rewards.
4. Compare old and proposed revisions on the same checks. Reject broken dependencies, excessive cost and loss of protected skills. Accept useful improvements or equivalent performance at lower cost under declared tolerances. Log rejected proposals too.
5. Yield to new input between slices. Cancel or revalidate a proposal if the base revision changed. Commit accepted changes at a safe boundary with a rollback reference. Test recovery from a crash during each phase.

### Run three matched histories

| Variant | Allowed work during quiet periods |
| --- | --- |
| A | No replay or reorganization |
| B | Replay with updates to existing parameters |
| C | The same replay schedule plus structural proposals and validation |

Use the same external experience and maximum resource budgets. Report actual CPU time and memory for each arm. Train task A, introduce a conflicting task B, then revisit A after a restart. Repeat with changed controls and with renamed objects. Separately test restoration, reconstruction from surviving evidence and true relearning with all relevant copies excluded.

**Acceptance test.** For each previously acquired skill, retain at least 90% of its prior frozen score. On unaffected combinations allow at most a five percentage point drop. Report both raw scores and ratios, with a zero starting score marked undefined. Verify no duplicate support, skipped live decisions or externally delivered replay actions. Enable structural consolidation by default only if C reproducibly improves retention, adaptation or resource cost over B without breaching these limits. If replay alone wins, keep B. If neither helps, keep A.

## 6. Milestone 4 · Learn communication as an action

Give a simulated listener access only to KEV's delivered message and its own choice of objects. Randomize the listener's layout independently. Prevent access to KEV's image, private drafts, hidden IDs, timing metadata and the correct target. Measure whether the listener actually selects the intended object. Use a fixed evaluation listener first to isolate the speaker's contribution.

1. Provide generic actions to wait, observe again, emit a learned chunk, continue a bounded sequence or stop. Make requesting clarification available through a learned message. Keep safety limits on rate and length independent of the learned preference to communicate.
2. Begin with a single object. Progress to ordered pairs, withheld property combinations, changed objects, instructions and references across turns. In parallel, train on text-only conversations with disjoint speakers and complete held-out dialogues. Include corrections, unfinished turns, irrelevant messages and quiet periods.
3. Record a forced private answer for each scored probe and a separate public decision. Learn content and timing from listener outcomes, explicit feedback and the costs of interrupting, waiting and missing an opportunity. Report false emissions, wrong answers, omissions and latency separately.
4. Use timers so a completed turn can receive a response after the sender goes quiet. Cancel a pending response if new information arrives. Verify that ten simulated minutes of silence cannot produce a loop of self-reinforcing replies.
5. Keep Ollama optional as an attributed teacher or participant. Evaluate KEV independently with the gateway disconnected. Never present teacher completions as learner output. Use consented dialogue only after synthetic tests pass.

**Acceptance test.** Beat immediate response, fixed delay and observed-transition retrieval on listener task success at matched coverage. Target at least 70% coverage of answerable opportunities and interruptions on fewer than 5% of incomplete turns. Count timeouts as failures where a reply was required. Shuffle messages between trials to check for unintended information leakage. Test late correction, duplicate feedback, speaker changes, an echoed reply and a pending timer across restart.

## 7. Milestone 5 · Operate a continuous simulated world

Extend [world.py](../pattern_lab/world.py) and [room_lab.py](../pattern_lab/room_lab.py) into a persistent simulation. Keep the original finite rooms available for regression tests. Give the new world a bounded clock, deterministic event schedule, changing objects and independent participants. Let the evaluator score intervals without resetting the learner at each task boundary.

Run a sequence of ordinary activity, silence, delayed observations, object movement, missing sensors, changed controls, two interleaved sessions, a burst of unrelated events, a restart and a return to an older task. Vary one difficulty at a time before combining them. Compare with an uninterrupted run using the same seed. Include an input during DREAM and a changed observation just before a scheduled reply.

Build from 10,000 events to one million and then ten million only when measured storage and runtime fit the next budget. Increase the number of definitions, simultaneous firings, history length and active sessions independently. Compare exact sequence matching with streaming indexes and historical searches using the same overlap and boundary rules. Measure index construction, update time, query latency and missed matches.

**Acceptance test.** No duplicate updates, skipped accepted inputs, cross-session contamination or repeated visible actions after recovery. Verify identical committed decisions after deterministic replay. Report p50 and p95 tick latency, oldest queued event, backlog recovery, idle CPU, peak memory, disk growth, dropped or rejected work and per-task performance over time. Stop a run on sustained backlog or a quota breach and publish the last sustainable workload.

## 8. Milestone 6 · Measure continued development

Run two learners from the same initialization with equal experience and compute budgets. Teach one through language and visual demonstrations. Teach the other through room interaction. Give both an unfamiliar task, then exchange learning environments. Compare with a fresh learner, a learner exposed to unrelated material for the same duration and a copy with the relevant learned pathways disabled.

A useful challenge is to learn colors and shapes separately, learn movement elsewhere, then receive an instruction involving a never-demonstrated color and shape combination. Give each distractor one property in common with the target. Balance positions and withhold every rendering of the combined target from earlier experience. Repeat with a new room, a new speaker, an altered font and finally a new sensor such as audio. Introduce each change separately.

Score the first attempt before feedback. Then measure new experiences required to reach 80% success over a rolling 50 trials, performance throughout adaptation and retention after returning to earlier tasks. Mark learners that never reach the criterion within budget. Record negative transfer when prior experience slows learning. Repeat across independent seeds and report the full cost of earlier training.

**Acceptance test.** Demonstrate faster learning than fresh and unrelated-history controls on at least two distinct task changes, while meeting the retention limits in milestone 3. Identify a shared learned definition, intervene on it and restore it. If the transfer disappears only when the relevant pathway is disabled, document the scope of that finding. Treat each new modality as a separate claim.

## 9. Make the work visible in the panel

Extend [the panel](../pattern_lab/panel.html), [the API](../pattern_lab/api.py) and [the store](../pattern_lab/store.py) incrementally. Use the [proposed API contracts](runtime.md#api-and-panel). Display committed events with experiment, session, source and revision. Separate evaluator-only answers from the learner's view and reveal them only after scoring.

| Deliver with | Operator capability | Verification |
| --- | --- | --- |
| Milestone 1 | Compare familiar and unseen examples, inspect visual regions and text spans, expand a promoted model's parents and view per-seed scores | Reconstruct a correct novel output and a failure from their recorded evidence |
| Milestone 2 | Select a decision to inspect active pathways, alternative actions, forecasts, score units, exploration, expected outcome and actual feedback | Mask a pathway during frozen inference and show the change in choice without mutating the live graph |
| Milestone 3 | Inspect working memory, STS, LTS, retrieved episodes, network growth, archive pressure, DREAM proposals and before/after scores | Follow a proposed merge through acceptance or rejection and verify rollback in a disposable copy |
| Milestone 4 | Watch actual delivered messages, waiting, expired drafts, corrections and partner output in separate labeled lanes | Reconnect during a reply and see one ordered copy of every committed message |
| Milestone 5 | Inspect the room, queue delay, timers, resource limits and stop reasons. Start, pause, resume and restart at a committed boundary | Disconnect a slow browser without changing the simulated decision trace |
| Milestone 6 | Compare histories, adaptation curves, retained skills, negative transfer and computational cost | Open the run record behind every displayed comparison |

Retain REST and WebSocket input examples using the actual serving origin. Keep console history bounded in the browser. Recover gaps through ordered journal reads and show a gap marker if records expired. Pausing the display leaves learning active. Stopping the learner suspends timers and processing after a durable boundary. Restart restores the committed experiment. Creating a fresh experiment requires a separate explicit action.

## 10. Deliver the work in reviewable increments

### First implementation checklist

- [ ] Record the current revision, sandbox settings and baseline test results in a disposable run. Leave active service state untouched.
- [ ] Add the two split generators, private renderer and scorer. Test counts, reversed pairs, render collisions, seed reproducibility, metadata isolation and caption masking before training a learner.
- [ ] Run the simplest comparisons through the same harness. Show how a complete-scene lookup fails on withheld pairs. Save a failed example before changing the learner.
- [ ] Preserve occurrence positions through [sensory learning](../pattern_lab/sensory_lab.py), [temporal matching](../pattern_lab/temporal.py) and [hierarchy evaluation](../pattern_lab/hierarchy.py). Add a test where identical IDs occur in separate positions.
- [ ] Implement region-to-chunk associations and a bounded role assignment decoder. Verify that a learned part fires inside another model on a later event.
- [ ] Run a development seed, inspect the first failure, then lock the five-seed evaluation. Check that frozen inference leaves the durable graph, evidence counts and training random state unchanged.
- [ ] Run both splits, reversed convention, shuffled links, held-out locations and pathway removal/restoration. Publish the results, including unsuccessful conditions, in [Experiments](experiments.md).
- [ ] Add a panel trace for one successful and one failed decision. Record whether the transfer claim passed and which specific limitation the next change addresses.

### Evidence required for every milestone

Store a machine-readable run manifest, per-seed results, a small set of anonymized traces and a human-readable conclusion. Include the source revision, image identifier, adapter versions, seed schedule, split fingerprints, initial checkpoint, work limits, configuration, invocation, stop reason, exclusions and measured resource use. Keep large journals and private data outside Git. Include enough synthetic generator settings to reproduce a result without private data.

For every claimed improvement, answer these questions in the report.

1. What could KEV do afterward that it could not do before?
2. Which examples, model revisions and actions produced the improvement?
3. What happened when the proposed mechanism was removed and restored?
4. Which old abilities survived, which got worse and what did the improvement cost?
5. What is the simplest remaining explanation for the result, and which experiment would distinguish it?

Publish failures alongside successes. If the result depends on a fixed layout, a supplied label, an external teacher or a manually chosen response rule, identify that dependency explicitly. The long-term measure of progress is how much a learned ability helps KEV acquire and use the next one.

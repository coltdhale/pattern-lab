# Pattern Lab · Experiments and build order

The [KEV development directive](development-directive.md) sets the next implementation order and acceptance criteria. Its first milestone uses both splits below.

[Learning design](live-learning.md) · [Runtime and storage](runtime.md)

These are proposed trials. No performance result below is claimed for the current branch. The first release should answer a narrow question before investing in a larger graph. **Can models discovered from primitive events improve future behavior on combinations the learner has never encountered?**

## A reproducible miniature world

Build a generator in the evaluation process. It owns a hidden scene description and answer key. The learner receives only timed sensory observations, ordinary demonstrations and channel metadata. Use a private, deterministic seed per run. Randomize which word means which mark. Restart the model from empty state for each independent seed.

1. Draw eight distinguishable binary glyphs from recurring smaller fragments. Include mirrored pairs and shapes with the same counts of horizontal and vertical strokes. Keep grid sizes, ink counts, font variants and positions balanced where possible. Remove filenames, class numbers and generator state from all events.
2. Assign eight distinct, pronounceable, fixed-length nonsense words to the glyphs by a random permutation. Deliver UTF-8 bytes, including spaces, as the speaker channel. The system never receives a dictionary. First present isolated examples, then vary the number of objects and the delay between image and speech. Keep every teaching example as an ordinary observation.
3. For the primary transfer trial, use two distinct marks in a frame. There are 56 ordered pairs. Randomly arrange the eight glyph identities on a hidden cycle. For each first identity, reserve the next identity for validation and the following two for final testing. Train on the other four partners. The split has 32 training, 8 validation and 16 test pairs. Every mark occurs in both positions in all splits. Keep duplicate renderings and their near copies in the split of their underlying pair.
4. Start with 20 single-mark demonstrations per identity and 40 scenes per training pair. Sample independent position, scale and spacing per scene. Present the caption after a variable delay, interleave unrelated speech and include uncaptioned intervals. First learn in a clean stream. Add noise, distractors and late packets as separate conditions.
5. Reserve 20 new renderings per validation and test pair. Withhold all test captions from the learner. Use each test scene once per frozen model. Exclude the held-out combinations from pretraining, retrieval, replay and policy tuning. Randomize the order of trials. Reset transient context between independent probes.
6. In a separate run, change the demonstrator to describe the rightmost mark first. Keep the sensor coordinates unchanged. In another run, randomize the names again. A system that truly learns the convention should be able to acquire each mapping from its stream.

**Also run a stricter split.** In the primary split every test pair appears in reverse during training. That is useful for measuring order, but a model could learn to reverse a stored caption. In a new run, reserve cycle offsets 1 and 7 for test, 4 for validation, and 2, 3, 5 and 6 for training. This preserves the sizes and position balance while excluding both orders of each test pair from training. Report the two trials separately.

The generator uses a hidden order and vocabulary so the evaluator can tell right from wrong. None of that logic belongs in the learner. The first task is deliberately simpler than natural language. Run the same visual inputs with no descriptions as a control for purely structural discovery.

### How to score a live learner fairly

Evaluate two ways. During the live stream, commit predictions before revealing the next target, then learn. At checkpoints, evaluate a frozen copy on disjoint examples without updates. Score a private forced description for every probe and independently score the public decision about whether to say it. This prevents a silent model from appearing perfect.

| Measurement | What to record |
|---|---|
| Generalization | Whole description exact match, each position's accuracy, swapped-order errors, missing and invented words, novel correct strings |
| Prediction | Bits per external byte, held-out pixel loss, next-speaker log loss, calibration by predicted probability |
| Use of context | Change in the answer when positions swap, one mark is replaced or the image is removed |
| Selectivity | Correct emissions, wrong emissions, silence on answerable trials, false speech during quiet or incomplete intervals, latency and coverage |
| Transfer | Examples needed after changing one name, order convention or sensor adapter, plus loss on the unchanged cases |
| Cost | Median and p95 latency, queue age, peak memory, active and archived model counts, bytes per event and pruned work |

Compare at least five independent seeds with the same streams and comparable parameter, memory and time budgets. Report individual seed results and paired differences. Group uncertainty estimates by independent run and scene type. Slight translations of one picture are correlated. Tune only on validation. If test results inform the next design, generate a fresh locked test family.

### Controls and falsifiers

| Comparison | Expected if the proposed mechanism matters |
|---|---|
| Current exact dialogue lookup and whole-image word counts | Stronger performance on familiar inputs than on genuinely withheld combinations |
| Primitive-only predictor with the same decoder | Adding learned compositions should yield incremental gains at comparable cost |
| Unordered feature counts | Should struggle when the same two objects swap positions |
| Fixed pairs without variable bindings | Should transfer less well to unseen combinations |
| Randomly permuted links between scenes and captions | Grounded accuracy should drop. If it stays high, check for leakage or shortcuts. |
| Same graph with identities of an important part masked | Loss should rise in the affected contexts. Restore that part to test recovery. |
| Random detector library matched for size | Separates the value of discovered structure from the benefit of more parameters |
| Exhaustive small search versus sampled search | Quantifies exactly which useful candidates the larger, faster run misses |

For two positions with eight possible labels each, independent uniform guesses give 1/64 exact accuracy. Restricting guesses to distinct marks gives 1/56. Neither is a strong baseline. Compare with the best trained baseline and report whether it knew the split or the true vocabulary.

## What to build first

Every stage runs on the same continuously arriving journal. Early stages can record private forecasts while public speech remains disabled. The following thresholds are initial lab targets chosen to make progress measurable. They do not program a particular response into the model.

| Stage | Implementation | Evidence required to move forward |
|---|---|---|
| 0 · Trust the stream | Unify ingress, add isolated sessions, event time, deadlines, origin, idempotency, model snapshots and replay. | Duplicate delivery, disconnection, restart and delayed evidence introduce no duplicate updates, cross-session links or skipped decisions. Replaying a fixed trace reproduces decisions. |
| 1 · Learn a reusable part | Start with a few anonymous channels, byte offsets and pixel positions. Add persistent candidate counts, shadow scoring, active matching and dependency records. | A promoted part fires on later evidence, feeds a second learned model and improves prediction against a primitive-only baseline. A shuffled stream loses the advantage. |
| 2 · Ground language | Add lagged co-occurrence, near misses, a prefix predictor and bindings from a region to a chunk. | Recover a randomized vocabulary from varied scenes. The common carrier phrase alone cannot identify the mark. Removing the relevant region changes the prediction. |
| 3 · Combine | Add variable roles, position-aware alignment and a decoder over learned bindings. | On unseen pairs, target at least 80% forced exact match and a 10 percentage point gain over the strongest comparison across seeds. Also demonstrate the reversed convention. |
| 4 · Decide when to speak | Add turn prediction, deadlines, action evaluation and targeted feedback. | Beat a fixed delay and an immediate reply at matched coverage. Initially target under 5% interruptions and at least 70% coverage of answerable opportunities in simulation. |
| 5 · Retain and adapt | Add archive, restoration, replay, change detection and controlled forgetting. | Recover after a changed mapping while losing at most 5 percentage points on unaffected combinations. Compare against no replay and no decay. |
| 6 · Scale and extend | Expand graph, length and active sessions independently. Add grounded multi-turn tasks, then a new sensor adapter. | Measure where latency, memory or accuracy fails. A new modality can contribute through the same definition and forecast interfaces. |

If the primitive-only model already solves a trial, make the next task harder or report that the hierarchy was unnecessary. Avoid expanding the graph solely to meet a target model count.

### The first acceptance trace

Use two opaque IDs followed by a varying delay and a third event. Construct balanced episodes where the first two IDs predict the third **only in a particular relation**. Vary start times and add irrelevant events. Hold frequencies constant in a control with shuffled timing.

For example, use balanced binary channels X and Y at two consecutive steps, followed by Z. Present all four assignments of X and Y equally often. In the first run let Z indicate whether the two values differ. Neither value alone predicts Z. A combination can. In the control, draw Z independently. Record each forecast before Z arrives. An ideal uninformed binary forecast costs one bit per event. A correct forecast with probability 0.9 costs about 0.152 bits. Wrong high-confidence predictions have a larger penalty.

After a model for a particular X,Y configuration becomes active, add a fourth channel W. Make a later outcome depend on that configuration and W. Check the actual dependency and occurrence records. Disable the learned parent in a frozen copy, then restore it. If the same forecast comes entirely from a separate raw history model, the claimed hierarchy has not been demonstrated. Repeat on pixel arrangements and byte spans with the same learner.

### Conversation and idle time

Replay timestamped dialogues with participant roles, pauses of different lengths, interruptions, abandoned statements and explicitly quiet periods. Hold out speakers and complete conversations. Run a simulated clock so the same observations can be delivered in different network packets without changing their event times.

- A person stops mid-sentence and then continues. Check whether the model waits and cancels an obsolete draft.
- A turn ends with no further packet. A scheduled decision can fire once during the pause. Wait ten more minutes on the simulated clock and check for repeated replies or inflated support.
- Two unrelated sessions interleave over one connection, and one session changes transports. Check attribution, retrieval scope and turn timing.
- The same spoken output reaches a microphone as an echo. Verify that it creates no new positive evidence. A later explicit correction must update the referenced decision once.
- Remove actor identity or scramble timestamps. Measure how much of the turn-taking advantage disappears.

After the synthetic trials, use consented dialogue with real turn boundaries and shared visual context. Evaluate questions that require remembering or describing a changed object, resolving a reference and revising an answer after a correction. A fluent continuation metric alone cannot measure task success. Have evaluators judge correctness, relevance, timing and whether a response was warranted.

### Stress, forgetting and recovery

Increase stream lengths from 10,000 to 1 million and then 10 million events **only inside a measured disk and compute budget**. Compare repeated, random, highly overlapping and shifting streams. Double the number of stored definitions independently of the live firing rate. Measure per-stage work, index rebuild time, recall of useful candidates, queue growth and time to recover after a burst. Stop a trial on sustained backlog or resource exhaustion and record the boundary.

Test three kinds of damage on separate snapshots. Disable a dependency temporarily, rebuild from surviving records, then run a clean condition where the target knowledge and its indirect copies are excluded and must be learned again. Report the amount of surviving information. A recovered backup and a newly learned model answer different questions.

Keep a machine-readable run record with seed, data split, learner revision, adapter versions, work limits, event ordering, metrics, resource use, exclusions and anonymized example traces. Every claimed improvement should be reproducible from that record.

## Simulated room milestone

The environment presents two familiar marks and an arbitrary cue, with balanced
target identity and target side and a separately seeded order. The learner sees
raw frames and the rewards of its selected actions. It does not receive a
correct-action label. The sensory prototypes and activation combinations use
the existing developmental learner. A room-specific adapter reads the center
patch of each rendered mark and retains recent text activations until the
episode ends. It derives a state from those model IDs and the position sensor.

Three implementations are compared. The joint-context action-value model
learns from the consequences of its actions using SARSA with eligibility
traces. Single-feature and frequency models share the same action-value
learning rule. A separate reward hierarchy uses the existing bounded
supervised conjunction learner, with terminal success as its binary outcome
and separate learned graphs for each available choice. The hierarchy
experiment uses two terminal choices and complete cues.

Each run has a private seeded schedule and hard episode and step budgets.
Frozen evaluation changes only working memory. The action learners persist
their weights, random state, and graph trials alongside the developmental
memory at episode boundaries. The restart test checks identical actions,
updates and model state against an uninterrupted run. The API and panel use
separate SQLite files for each room mode, and an interrupted batch commits
only completed episodes.

### Choice experiment

Across five seeds, each joint model received 400 balanced training episodes,
including 100 episodes where a wait revealed the missing cue. Frozen
evaluation used 100 episodes with 28 delayed cues. The controls received
the same training schedule except the uniform random policy, which made
untrained random choices. The action mapping was later reversed and learning
continued for 240 episodes. Recovery is the first point at which the last
50 training episodes contained at least 40 successes, including exploration.

| Seed | Joint | Independent | Frequency | Random | Cue masked | Reversed before | Reversed after | Recovery episodes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 100 | 68 | 50 | 45 | 0 | 0 | 100 | 109 |
| 1 | 100 | 50 | 50 | 48 | 0 | 0 | 100 | 126 |
| 2 | 100 | 50 | 0 | 49 | 0 | 0 | 100 | 156 |
| 3 | 93 | 32 | 50 | 50 | 25 | 7 | 100 | 105 |
| 4 | 100 | 25 | 0 | 46 | 0 | 0 | 100 | 92 |

Scores are successes out of 100. The joint policy reached 493/500 (98.6%).
It succeeded on 133/140 delayed-cue trials and chose to wait on 126/140,
with no extra waits in the 360 complete-cue trials. One seed sometimes
guessed a target before receiving a delayed cue. Masking the cue led to
repeated waiting and expiration, as well as occasional guesses. These scores
measure task success, including the cost of waiting, rather than classification
accuracy alone.

The reward hierarchy was trained for 400 complete-cue choice episodes per
seed and evaluated on 100 balanced new episodes. Disabling the promoted
conjunction definitions preserved the action outcome frequency estimates.
This control measures whether discovered combinations contributed to the
decisions.

| Seed | With learned hierarchy | Definitions disabled | Left/right models |
| --- | ---: | ---: | --- |
| 0 | 100 | 50 | 4 / 7 |
| 1 | 100 | 50 | 4 / 3 |
| 2 | 100 | 50 | 4 / 4 |
| 3 | 100 | 50 | 4 / 5 |
| 4 | 100 | 50 | 4 / 4 |

This demonstrated that promoted action-outcome detectors were actually
used for a bounded environmental choice. Their creation was driven by
feedback from executed choices.

### Movement experiment

The movement world has five positions, two target pads and four available
actions. Each learned policy was trained for 600 episodes with randomized
target identity, arrangement and initial interior position. Its outcome
gives +1 for touching the requested target, -1 for a failed touch or timeout,
and a small negative cost for other steps. A frozen evaluation used 100 new
episodes for each seed. A second phase reverses the meaning of the left and
right movement controls and supplies another 600 training episodes.

Before reversal the five learned policies succeeded in all 500 evaluation
episodes, while the random policy succeeded in 64/500. Masking the text cue
resulted in zero successes because the policies timed out without sufficient
evidence for a choice. Each joint policy acquired 20 action contexts. These
benchmarks use familiar shapes and a fixed sensor layout. They establish
controlled action learning with rewards, leaving generalization to unfamiliar
shapes, larger rooms, broader language and transferable skills as future tests.

The resource counts reveal an unresolved scaling issue. Before reversal,
the movement runs retained 39–128 temporal definitions and both joint
statistic pools reached their 4,096-pair limits. They recorded approximately
1.97–2.58 million pair evictions per seed across the two pools. The
joint action-value learner needed only 20 contexts. Improving admission and
retention of relevant sensory proposals is therefore an important part of the
next iteration, alongside testing how the learned hierarchy transfers across
tasks.

| Seed | Movement successes | Random successes | Reversed before | Reversed after | Recovery episodes | Same representation IDs |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 0 | 100 | 11 | 0 | 83 | 91 | Yes |
| 1 | 100 | 15 | 0 | 100 | 76 | Yes |
| 2 | 100 | 10 | 0 | 100 | 90 | Yes |
| 3 | 100 | 14 | 0 | 100 | 106 | Yes |
| 4 | 100 | 14 | 0 | 100 | 94 | Yes |

All five policies crossed the rolling 80% recovery criterion. Frozen evaluation
after 600 reversal-training episodes reached 483/500 (96.6%). Seed 0 failed
17 episodes. The four cue/arrangement states were probed before and after
reversal using the original sensory inputs; their representation IDs remained
identical in every seed. This measures representation stability under control
reversal, leaving broader memory retention and skill transfer for later tests.

## Temporal proposal admission follow-up

The room exposed expensive repeated insertion and removal of pairs in
saturated statistic pools. Most novel pairs had little recurring evidence.
The updated implementation scores retained pairs using earlier statistics
and updates each observed retained pair even when the proposal budget is
spent. A separate probation pool stores sampled unfamiliar pairs. Each
observation proposes up to 64 new pairs to the 512-record pool and admits at
most 12 recurring candidates to the comparable joint pool. Admission requires
at least two observations and, at capacity, stronger support than an
unpinned victim. Pending confirmations and active detector definitions are
protected. All channel opportunity and marginal counters still update, so
retained joint counts are conservative when new proposals are sampled.

A controlled pressure test generated 800 frames of 24 IDs selected from
128 IDs with seed 9. The previous image and updated source were run
sequentially with the same isolated Docker CPU and memory limits.

| Metric | Original implementation | Probation admission |
| --- | ---: | ---: |
| Elapsed seconds | 6.829 | 2.377 |
| Retained comparable pairs | 4,096 | 4,096 |
| Joint-pool evictions | 2,510,254 | 680 |
| Probation evictions | 0 | 44,865 |

The elapsed measurement is a single comparison on this host. The old eviction
counter includes transient entries inserted and dropped on the same observation.
The new joint-pool counter measures removal of retained records. Probation
evictions record separate bounded candidate removals.

Re-running the five movement seeds before the control reversal produced:

| Seed | Original joint-pool evictions | Updated joint-pool evictions | Probation evictions |
| --- | ---: | ---: | ---: |
| 0 | 2,504,628 | 2,936 | 94,895 |
| 1 | 2,099,660 | 2,198 | 83,663 |
| 2 | 2,575,504 | 2,872 | 89,158 |
| 3 | 2,207,120 | 1,996 | 87,692 |
| 4 | 1,972,980 | 2,050 | 80,308 |

Every initial movement score, reversal recovery episode, post-reversal score
and representation-retention result matched the earlier experiment.
The delayed cue/mark recognition test again reached 600/600 and the reward
hierarchy reached 500/500, with their original ablation scores. This addresses
a measured resource-pressure issue. Sampling can still miss rare useful
relationships, and the active temporal detector limit remained saturated
in some movement seeds. Further work on utility-based retirement and
longer-term memory remains necessary.

## Preliminary grounded-pair prototype

The experimental `examples.transfer_experiment` now compares full-scene lookup
with `GroundedDescriptions`, which uses the existing `DevelopmentLab` visual
prototype IDs. It learns visual-to-word counts from isolated examples and learns
the order convention from paired captions. Five seeds on each pair split scored
320/320 per seed. Masking one visual ID reduced every score to 240/320. The
full-scene lookup scored 0/320 in the seed 0 strict trial.

These are preliminary development results. The adapter assumes blank columns
separate objects, each object occupies exactly nine cells, and whitespace gives
word boundaries. The generator currently varies translation and spacing, with no
scale variation or noise. This prototype has no learned hierarchy, live output,
or comparison against a stronger compositional baseline. Its results demonstrate
recombination under the supplied segmentation assumptions, and do not satisfy the
transfer milestone's acceptance criteria. The test split has been observed during
development and a new locked test family will be needed for a final claim.

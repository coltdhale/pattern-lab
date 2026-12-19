# Pattern Lab · Experiments and build order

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

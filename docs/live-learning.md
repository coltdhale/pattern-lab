# Pattern Lab · A model that learns while it runs

**Design proposal for the model-chain branch** · [Runtime and storage](runtime.md) · [Experiments and build order](experiments.md)

Build one continuously updated model out of many small detectors. Give it locations, time, a way to compose events, and a way to measure mistakes. Let experience determine which combinations deserve a name, which other events they predict, what to say, and when to wait.

The central design decision is that **a learned pattern runs through the same interface as a primitive**. It can fire at a particular place and time, receive credit for what it predicted, and be used inside another pattern. Adding one useful detector changes what the learner can discover next.

The first goal is observable transfer. Show the system two familiar marks together in an arrangement it has never seen. Can it describe them in the right order using words it acquired from other scenes? Can it change its answer when the marks switch places? Can it wait if the observation is incomplete? Those three results would tell us much more than the size of its memory.

## One example to design around

Imagine a stream of little pictures interleaved with people talking about them. The learner sees pixels, text, speaker changes and elapsed time. In the lab we secretly give three marks arbitrary names. The input contains no object IDs, word boundaries supplied by a teacher, shape classes or lists of valid replies.

| Picture, shown schematically | What a speaker says | Use |
|---|---|---|
| ⌞   × | “mip zav” | Seen in different positions and sizes |
| ×   • | “zav tor” | Seen with varied spacing |
| •   ⌞ | “tor mip” | Seen with varied spacing |
| ⌞   • | withheld | New combination to describe |
| •   ⌞ | withheld on this trial | Control for order |

This terse table illustrates the question. The [actual experiment](experiments.md) needs more partners per mark, independently varied scenes, and randomized names. Three fixed transitions alone would allow the model to guess the next word from the first.

A successful run might produce the following history. The names below are explanations for a reader. The model stores opaque IDs.

1. Two lit samples keep appearing with the same displacement. The learner tests a detector for the pair. Pairs at other offsets compete with it.
2. Adjacent pairs help predict longer runs. Some runs meet consistently at an endpoint. A new detector recognizes that joint arrangement wherever it occurs. The same run can participate in many other arrangements.
3. In parallel, byte sequences recur inside speech transcripts. The learner forms reusable chunks, including one that decodes to `mip`. It can discover that chunk before it knows what it refers to.
4. The visual arrangement predicts the chunk across different partners and speakers. A nearby, very common sound or word provides little extra information. The link to `mip` gains weight.
5. Across scenes the model learns which region tends to supply the first chunk, and which supplies the next. This relation is learnable in reverse too. In a new scene it can bind one familiar feature to each position, then generate the previously unseen sequence `mip tor`.
6. If the frame is still arriving, it can delay the answer. If a person corrects a particular answer, that correction updates the relevant choice. Ten renderings of its own answer add zero supporting examples.

Only the proposed measurements can establish whether this works. Getting from two marks to everyday conversation is a separate research problem.

## What we give it

There is no neutral way to learn from a stream. A learner needs some notion of locality, a reason to prefer one explanation over another, and examples of the behavior we want. These choices should be small, explicit and replaceable.

| We supply | Experience determines |
|---|---|
| Sensor formats, sample positions, a clock, stream boundaries and provenance | Which samples matter together, over which distances and delays |
| Generic operations such as compare, combine, predict, bind a variable and emit a symbol | Which operations and arguments recur, how much variation to allow, when a pattern is complete |
| A preference for better future predictions with less computation and storage | The vocabulary, graph structure, depth, strengths and useful lifetime of individual models |
| A learning signal from observed outcomes, demonstrations and optional feedback | Which outputs fit the situation and when waiting works better |
| Limits on time, memory, output rate, data access and allowed actions | Behavior within those limits |

There is no built-in list of concepts, greetings, answers, letters, shapes, or stages from dot to word. We can still plug in a trained encoder. In that case its prior knowledge must be disclosed and measured separately from what the lab learned. Run the primary discovery experiment from minimal sensors.

## The continuing cycle

```mermaid
flowchart TD
    O[External observations] --> E[Timed activations with locations]
    E --> W[Working memory]
    W --> G[Match active models and bind their parts]
    G -->|New firings| W
    G --> P[Predict future observations and possible actions]
    P --> D[Choose wait, speak, continue or stop]
    D --> A[Output channel]
    P --> L[Pending predictions]
    O --> S[Score earlier predictions and actions]
    L --> S
    F[Corrections and feedback] --> S
    S --> C[Update evidence and test candidates]
    C --> V[Promote, revise or archive models]
    V -->|Next graph version| G
    T[Deadlines and pauses] --> D
    T --> C
```

**One timeline, three kinds of work.** Recognition runs immediately. Decisions run on new evidence and scheduled deadlines. Consolidation runs in bounded slices when the live path has capacity. All three use the same recorded history and versioned model. The system never needs to switch into a separate training mode.

For each new external event, using the committed state from before its arrival:

1. Close any forecasts whose targets are now observable. Record successes, misses and false alarms, including predictions the model kept private. Mark targets unknown if a sensor dropped out.
2. Encode the new evidence. Add it to the right session, advance partial matches and run only the detectors it could affect. Keep multiple compatible interpretations.
3. Predict what may happen next. Store the target, horizon, probability, supporting activations and model revision before any update. Evaluate candidate actions against waiting.
4. Commit the selected action or a deadline to reconsider it. Silence is a valid decision. A later input can invalidate a pending reply.
5. Learn from the resolved evidence, update proposals and publish any approved changes for subsequent events. Commit progress and outgoing events together. Deliver through the local console after commit.

For an image arriving with a caption, hide the caption from the image-to-text forecast. For a sequence of bytes, expose only the prefix at each prediction step. Never use a just-learned rule to improve the score on the event that created it.

During a pause, expire old matches, reconsider a pending action at its deadline, resolve observable timeouts, and do limited replay. A pause can change the estimated probability of a turn ending. It cannot create additional examples of a word or a shape. Once work is exhausted, sleep until the next input or deadline.

## Signals and models

An **observation** is an external occurrence. An **activation** is one model's report about an occurrence. A **definition** describes how to recognize a configuration. An **association** predicts what else tends to happen. A **decision** selects an action. These records need distinct identities.

A single line detector may fire twice in one image. Those are two instances of one model. A list of unique model IDs loses that distinction, and the order in which software calls detectors carries no visual meaning.

| Input | Minimal adapter | Information that must survive |
|---|---|---|
| Text | UTF-8 bytes with reversible decoding, including spaces and punctuation | Byte offsets, speaker, turn or packet boundaries, arrival times |
| Vision | Binary occupancy at each coordinate, with observed empty space retained in the frame | Frame ID, position, extent, resolution, time and visibility mask |
| Audio, later | Timed samples or short spectral frames | Channel, sample rate, start, end, uncertainty and speaker if known |
| Another small model | A versioned adapter for its categorical outputs, numeric channels or sparse vector | Producer ID, value, local coordinates, support, strength and provenance |

Start with one active pixel as an event and a mask for which other cells were observed. Do not hardcode a line or corner detector in the main experiment. Keep the six existing detectors as a comparison. For dense numeric inputs, learn a small codebook online and emit a few nearby code IDs with distances. Freeze and version a codebook before its IDs acquire dependent definitions. A replacement needs a measured mapping or a new identity.

An adapter supplies measurements. The common learner can accept any model whose outputs can be given stable identities and meaningful coordinates. It cannot infer arbitrary encodings, timescales or units from an opaque model file.

### What it means to create a new model

The first executable model is a compact record interpreted by a fixed matcher. A later model may attach a small trained scoring function. Model creation allocates data and parameters inside the sandbox. It grants no new system capabilities.

```text
Definition M47, revision 2                    illustrative
  parts       a = M12, b = M12               two occurrences
  relation    relative displacement near (0, 2) in frame coordinates
  constraint  same frame, different evidence, aligned orientation
  output      parent activation at the union of the child regions
  support     child instance IDs, originating observation IDs
  forecasts   next occupied cell, later text chunk, competing alternatives
```

The numeric offset above would come from the data. A model ID is an internal name. A word used by a person is a separate learned association. One model can have several words, and a word can refer to different models in different contexts.

- **Composition** has a directed acyclic dependency graph. Every definition points to earlier immutable revisions. A learned parent can be a child of a later definition. Shared subgraphs are stored once.
- **Association** has a weighted, directed graph. It may contain cycles. A prediction of B from A can focus attention on B. It cannot certify that B was observed.
- **An occurrence** has a trace through its matched parts to original inputs. Alternative parses can coexist. An ancestor and its descendants must not each supply an independent vote from the same pixels.

A local pattern is complete when its required bindings have evidence within the learned tolerances. A partial match may expire. A complete match can still become part of something bigger. More than one model can finish at the same time.

## How relationships emerge

### 1. Propose a few explanations

For each new firing, retrieve a small neighborhood of earlier or nearby firings. Mix nearest neighbors, recent surprises, frequent contexts and a random sample of less common events. Include some pairs of peers even when neither is already predictive. Two individually uninformative features may become informative together.

For every sampled pair, measure what's available. Time supplies a signed delay. Spans supply order, overlap and distance. Coordinates supply relative position and size. Values supply equality, difference or similarity. Co-observation supplies a shared episode. Do not enumerate the power set of active models.

Track coarse histograms over these differences. Split a broad bin if two narrower distributions predict better on later events. Compare absolute and relative coordinates, and raw versus scale-normalized displacements. Keep the version that generalizes. A repeated unknown relation can also be tested by fitting a small classifier on the continuous differences against shuffled pairs. This gives the system a way to discover a conjunction of measurements that a single bin misses.

For example, equivalent pixel pairs at many origins can concentrate around the same displacement. That lets a pattern move. A second, broader hypothesis can test whether the displacement scales with the size of a part. Learning these tolerances is preferable to assuming every rotation or reflection preserves identity.

### 2. Use Hebbian updates for discovery

Coactivation increases evidence for a link. To distinguish a real relationship from two common events, record the opportunities on which either could have occurred alone. Use the same unit, population and time window for the joint count and both marginals.

For a relation under test, let one opportunity be a visible region and a following text window in the same session. A is the presence of a visual configuration. B is the presence of a text chunk. At closure, each contributes at most one vote. Count unique episodes separately.

```text
decay = 2 ^ (-elapsed / half_life)
N   = decay × N   + 1
nA  = decay × nA  + present(A)
nB  = decay × nB  + present(B)
nAB = decay × nAB + present(A) × present(B)

base      = (nB + 1) / (N + 2)
given_A   = (nAB + k × base) / (nA + k)
link      = log2(given_A / base)
```

Here `k` is a prior sample weight. Tune it on validation streams. A negative link can predict absence. Missing or unobservable evidence is excluded. Use lazy decay and shared marginal counters for comparable opportunities. For ordered relations, measure whether B arrives within the candidate delay after A, with matched windows where A is absent. Reverse prediction has its own denominator.

Suppose a chunk occurs in 20 of 100 windows and in 16 of the 20 windows with A. The unsmoothed rate goes from 20% to 80%, a fourfold lift. A filler that occurs in every window has no such advantage. A perfect link seen only once still needs new evidence. Match negatives by speaker, scene and time where possible. If a relationship disappears when the speaker changes, keep the narrower context or reject the general claim.

This is a Hebbian-style association with a base-rate correction. Its job is to find candidates. A higher score alone never turns a link into a definition or a response.

### 3. Compile a candidate and test it privately

For a repeated configuration, freeze a proposed definition. Index it under the least common required child and track partial bindings. A second matching child can complete a parent. Send that parent through the same machinery until no new matches qualify or the work budget is exhausted.

Fit an exact recognizer first. Then compare it with a tolerant variant trained on the distribution of offsets, delays or part strengths. Test mandatory versus optional parts by obscuring them on separate examples. A missing required part leaves a hypothesis open. Store raw match quality separately from a calibrated probability of a future event.

A candidate runs in **shadow** on new episodes. It receives the same information as the active model but cannot influence public output or train descendants. Compare predictions made with and without the candidate, using an equal compute budget. Evaluate at least one external target, such as the next byte, an unseen cell or the next speaker. Predicting its own firing earns no credit.

```text
gain in bits = sum over later targets of log2[p_with(actual) / p_without(actual)]
net gain     = gain in bits - definition bits - priced compute and memory
```

Use a common smoothed probability model over the same outcomes, including misses and the absence of an expected event. Charge for the encoded structure and parameters. Convert compute and resident memory to a cost using fixed experiment settings and report the raw costs too. For a purely structural chunk, an alternative test is lossless coding of future observations, including the dictionary cost. Choose one test per proposal before evaluation. Never add overlapping savings twice.

A chunk can therefore survive because it makes the stream cheaper to represent even before it predicts a word. When a candidate saves 48 bits on later inputs and costs 32 bits to store plus 6 bits of resource cost, 10 bits remain. That is only one block of evidence. Require repeated gains across independent blocks and a fresh confirmation set before promotion.

### 4. Learn reusable roles and grow depth

A library of fixed pairs can still memorize every phrase. The next operation is to compare definitions that share structure and vary in one place.

- Collect the contexts in which each part fits. Propose a variable when several fillers have similar predictive behavior in the same structural position.
- Fit a distribution over compatible fillers. A binding records which actual occurrence filled each position. Preserve identity, so two references to the same object remain linked.
- Compare the variable rule against separate fixed rules on new fillers. Keep the variable if it transfers and reduces cost. Split it if exceptions form a stable subgroup.

Imagine seeing `A then B`, `A then C` and `D then B`. A rule with two positions can propose `D then C`. Its ability to bind D and C separately is what makes the new combination possible. Whether the combination actually makes sense must be checked against the context. Shared parts do not guarantee interchangeability.

For many simultaneous objects and words, maintain several possible alignments. Compare pairings with nearby distractors and scenes where only one part changes. Begin with brief scenes containing a single referent, then introduce several. If two objects always occur together, their individual names may be unidentifiable. Preserve that uncertainty until a distinguishing example arrives.

### 5. Keep useful models, remove expensive ones

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Shadow : enough distinct observations
    Shadow --> Active : confirmed gain
    Shadow --> Discarded : no gain or budget expired
    Active --> Archived : utility fell and dependents are safe
    Archived --> Shadow : new evidence
    Archived --> Discarded : retention expired and unreferenced
```

A promotion installs a matcher in the next graph revision. The next occurrence can emit its ID, and the neighborhood search can propose a parent containing that ID. A definition change creates a new revision. Existing parents retain their original dependencies until replacements pass validation.

Track recent and long-term gain, false alarms, cost and downstream use. Measure a foundational detector by disabling it **and its dependent paths** in a copy during replay. A rarely firing model might support a valuable descendant. Prefer retiring weak leaves. Before retiring a dependency, validate an alternative, keep it pinned, or retire the affected group together. Archive definitions separately from evidence. A restoration recovers a retained record. A genuine relearning experiment deletes all derived support for the held-out motif and excludes its old replay examples.

Use bounded replay of old, rare, surprising and randomly sampled episodes to protect earlier abilities. Replay can update parameters, but each original event is counted once for support and never serves as fresh confirmation. Freeze a rollback snapshot before a large change. If a new distribution conflicts with old experience, first test whether the context can predict which meaning applies.

## How it learns to talk

### Predict small units before generating long ones

Start with a smoothed, variable-length model over bytes, with shorter contexts as a fallback. Let active visual, text and temporal models contribute features. Each useful feature can maintain a sparse distribution over next symbols. Learn how to mix the distributions from future prediction error. Test a small recurrent network as a second predictor once the baseline is measurable. Both consume the graph and train on the same stream.

For an initial implementation, a candidate feature adds a vector to the base next-byte logits. Learn the weights online by minimizing the negative log probability of the next external byte. Regularize large weights and use a bounded number of active features. A feature that predicts a particular next chunk may also offer a multi-byte continuation. Compare whole strings using the same byte scoring rule so that splitting a word differently cannot inflate its score.

**Binding must reach the decoder.** Learn a small attention or alignment model over the currently bound occurrences. Inputs include each part's identity, relative position, the prefix generated so far and a record of which occurrences have already been described. Train on observed descriptions by predicting the next byte or chunk. Start with all plausible region-to-chunk pairings for short scenes. Marginalize over possible alignments or retain the best few. Use scenes with swapped objects and different speakers to break ties. Keep the same learned word distribution when a familiar part moves to another position.

During generation, expand a few candidate prefixes privately. At each step, condition on the selected occurrences, the previous symbols and the dialogue state. Include a learned end-of-turn outcome. Only release complete, valid text within a hard length limit. If no supported continuation remains, stop or wait. Measured novelty means a whole output was absent from training. A novel string can still be wrong.

This makes the existing exact whole-message lookup a useful baseline. With sufficiently rich data, a learned decoder can assemble new utterances. A small graph alone gives no guarantee of fluency, factual knowledge or reasoning.

### Learn a separate decision about timing

Predicting the most likely next sound or sentence in a conversation does not identify who should say it. Supply actor identity and which role the system may take. From timestamped demonstrations, predict whether the current speaker continues, another speaker takes the turn, the designated responder begins, or everyone stays quiet over several horizons. Record silence only if the channel was open and observable.

At each meaningful change, compare **wait, begin, continue and stop**. For example, a high-quality phrase may be ready while a person is still speaking. Waiting can be a better action. At the next learned pause deadline, the probability of interruption may fall enough to speak without another input arriving.

Learn timing from demonstrations first. Learn usefulness from explicit corrections, accepted responses, interrupted responses and task outcomes tied to decision IDs. Keep separate estimates for content quality, interruption risk and delay. The experiment owner chooses how those outcomes trade off. A possible policy ranks actions by expected task reward minus interruption and delay costs, including the expected value of more information when waiting. Evaluate alternative policies in replay and a simulator where it is possible to observe counterfactuals. A log of only the chosen action cannot reveal the reward for every alternative.

Start in listen-only mode, then log private proposed replies, then enable delivery to the panel after the timing and content tests pass. Avoid rewarding output frequency, repetition, or silence by itself. A new observation invalidates any stale draft. One pending decision may produce at most one committed response. Further output needs a new opportunity or an ongoing authorized turn.

A self-produced token may be used as context for the next token in the same utterance. A device echo, retransmission or replay of it must never be counted as independent confirmation. Record human feedback separately. If the system sees only unstructured speech with no role information, it can learn regularities in that speech but cannot reliably infer which role the user wants it to play.

### From written replies to speech

Use live text as the first output because its evidence can be inspected exactly. Later add time-aligned audio as another input. Compare learned acoustic units with a fixed transcription adapter as two different experiments. A local speech synthesizer can render an approved text stream and stop when a person interrupts. This introduces prior speech knowledge. Learning acoustic generation from scratch would require a separate prediction and listening test. Tag all playback for echo exclusion.

## How we will know

The decisive comparison is a lab with composition enabled versus the same lab with only primitive features and associations. Both receive the same observations, timing, storage budget and decoder capacity. If the larger model merely remembers more training examples, pause expansion. If it predicts unseen structures better, remove an important part, measure the loss, and see whether restoring or relearning it recovers the ability.

Read the [runtime design](runtime.md) for the concrete event contract, storage, scale and migration. Use the [experiment plan](experiments.md) to decide which capabilities the system has earned.

## Research behind the choices

These references motivate individual mechanisms. This combined architecture remains a proposal.

- [Nevill-Manning and Witten on SEQUITUR](https://arxiv.org/abs/cs/9709102) describe incremental hierarchical grammar induction over discrete sequences. The spatial relations, statistical tests and role binding here extend beyond that setting.
- [Radford and colleagues on matching images and captions](https://proceedings.mlr.press/v139/radford21a.html) motivate contrasting matching pairs with alternatives. Our small online experiment has different sensors, data and objectives.
- [Grave, Joulin and Usunier on neural language models with a continuous cache](https://arxiv.org/abs/1612.04426) motivate comparing a short-term memory contribution with the base language predictor.
- [Chaudhry and colleagues on episodic memory](https://arxiv.org/abs/1902.10486) motivate measuring how a small replay store affects forgetting.
- [Ekstedt and Skantze on voice activity projection](https://arxiv.org/abs/2205.09812) motivate forecasting speaker activity separately from the content of a reply.

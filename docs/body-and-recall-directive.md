# KEV · Learning to use experience

**Development directive · 27 December 2026 · In progress**

See the [implementation and results](../experiments/return-study/README.md) for the current evidence. The promotion criteria below still apply.

Give KEV a body that can run out of energy and a memory that can recover what happened last time. Leave him to discover what matters. The long-term question is whether a network that starts with tiny detectors can build abilities its designers never specified.

## The decision

**Change what happens in the world. Keep the way KEV values outcomes unchanged.** First test a physical restriction alone. Separately test whether KEV can make better use of his existing experience. Keep one continuous loop for perception, thought, action, speech and learning. Protect the existing resident. Develop each change on independent copies.

Suppose KEV once saw an unfamiliar container beside a particular mark. Later he learns that interacting with that container changes an internal signal. Hours later the signal begins to drift. Can he recall the mark, get back there, anticipate what will happen, and abandon the old expectation if the container has moved? Could he later use the same memory to help another KEV?

That single story exercises the original idea at several levels. A tiny model recognizes the mark. A learned relationship links it to an encounter. A sequence predicts a change. The change makes a previously impossible action possible. A recurring useful sequence can itself become a model available for future learning.

> **First work order** — Give an unchanged copy of KEV a body in which going without food gradually affects physical performance. Let him act, fail, recover and learn. Compare with a copy that experiences the same sensations without losing capacity. Do not teach either copy to care about hunger.

**Non-negotiable** — No food reward, hunger penalty, discomfort objective, survival bonus, reproduction quota, resource priority or automatic response. The world enforces what is physically possible. The experimenter measures the result outside the learning loop.

## Reading this directive

| Question | Sections |
|---|---|
| What broke, and what should stay? | 01–02 · Evidence and architecture |
| How does experience become a plan? | 03–04 · Recall and intentions |
| Can consequences alone change behavior? | 05–07 · Body, decisions and consequences |
| How do discoveries grow and spread? | 08–10 · Composition, language and two learners |
| How will we know, and what do we build first? | 11–14 · Evaluation, delivery, operations and research |

This updates the build order in [Persistent childhood](persistent-childhood.md). It retains the [original direction](direction.md), [development milestones](development-directive.md) and [general intelligence research criteria](general-intelligence-directive.md). Prospective planning moves ahead of richer characters. All thresholds below are proposed engineering decisions unless explicitly identified as observations.

---

## 01 · What the evidence says

**The biggest measured gap is using a distant experience to guide the next move.** The private `pre-repack` checkpoint contains 7,274 playground choices. For each request, I reconstructed the item's location at acceptance from initial positions, pickups and drops. KEV received only local observations.

| Where the item started | Requests | Reached its room | Stood over it | Delivered |
|---|---:|---:|---:|---:|
| At KEV's feet | 9 | 9 | 9 | 5 |
| Elsewhere in that room | 18 | 18 | 6 | 1 |
| Another room | 50 | 2 | 0 | 0 |

For all 50 distant requests, KEV had seen or dropped the item at that location. The median gap was 908 choices. He handed over the wrong item 26 times and timed out 24 times. The logs establish exposure. We still have to distinguish failure to retain, retrieve, plan, sustain an intention or act.

### What the experiments add

Four matched starts at choice 7,274 ran for 900 choices each. The learners then chose different experiences. The last row is an undeployed experiment.

| Configuration | Deliveries | Ripe harvests | Harvested one choice after planting |
|---|---:|---:|---:|
| Original planner | 10/33 | 0/18 | 17/18 |
| Adaptive scores | 2/18 | 0/19 | 18/19 |
| Plus delayed feedback | 9/36 | 1/18 | 12/18 |
| Plus protected direct cues | 4/20 | 1/18 | 16/18 |

These four runs account for 3,600 of the 16,500 choices in 38 development runs. Repeated starts share history. Count segment actions once and subtract the starting farm counters before summing results. The successful harvests came 74 and 44 choices after planting. Both immediate forecasts predicted failure. The four copies completed **0 of 61** requests involving another room. This comparison is exploratory. Different choices changed the difficulty and number of opportunities.

At choice 7,402 the original resident had 5,175 retained definitions, up from 518. Room practice rose from 41/100 to 91/100. Reading yielded 24 distinct passages in 1,032 observations. The 249/249 chat score covered two inventory questions. For the [separate language tests](teaching-kev.md), new sentences in taught forms scored 100/100 and unfamiliar wording scored 0/100.

**Interpretation.** Learning familiar structure works. The next claim requires evidence that one acquired capability makes a different problem easier.

---

## 02 · Preserve the seed, separate the things it learns

Keep the [original model-ID idea](kev-idea.md). A tiny unit consumes observations or other firings, updates local state and can fire under its own stable ID. A successful compound gets the same interface. Preserve order, timing, spatial relations, variable roles and uncertainty. Several interpretations can stay active together.

### Split three questions that are currently too easy to conflate

| Question | What KEV learns | What can change independently |
|---|---|---|
| What happened? | A dated episode with participants, cues, action and observed effects | A newer observation may supersede a fact |
| What tends to happen if I act? | A conditional distribution over effects and delays | Local rules, controls or context may change |
| What does KEV choose? | His existing decision process uses what experience has taught him | Memories, expectations and available actions |

A path learned while exploring may still lead through a doorway while KEV is hungry. Reuse evidence about the transition. Preserve the current scoring and exploration rules. No new drive enters the decision equation.

### One operational loop

1. Receive a time-stamped input. Reconcile any earlier predictions whose answers have now arrived. Keep ambiguous or missing outcomes pending.
2. Fire primitive and learned models. Encode a small episode, retrieve related experience, update competing explanations and maintain open intentions.
3. Propose possible effects, actions, messages and silence. Spend a bounded amount of work examining alternatives while new input remains queued.
4. Commit the choice, predicted effect, expected timing and alternatives **before** the supervisor returns the outcome. Emit only a permitted action.
5. Credit the actual experience once. Update associations, prediction error, skills and resource estimates. Admit, revise or retire patterns. Resume immediately.

**Record contract.** Each event carries a lifetime ID, stream, sequence, simulated time, source, role bindings, firing IDs, parent evidence IDs and uncertainty. A decision adds candidate effects, chosen action, intended outcome, work spent and a settlement ID. Distinguish observed events, reported claims, attempts, predictions, imagined branches and replay.

KEV may continue his usual updates to his graph, estimates and allocation of work. Hold the choice of controller and all scoring rules fixed. The trusted supervisor owns world physics, action permissions, scoring, time, resource ceilings and shutdown. Document every hand-supplied signal.

---

## 03 · Make memory usable across activities

**A candidate cause is visible in the code.** In `live_decisions.py`, the goal and action domain determine the scope. In `live_recall.py` and `live_world.py`, state matches and transitions are queried within a scope. Other pathways can share evidence, but a useful observation made during free exploration can be absent from the planner's delivery search. Measure this before changing it.

### Store once, retrieve in several ways

| Store | Write and retain | Use |
|---|---|---|
| Working memory | Current bindings, outstanding predictions and suspended intentions | Carry an unresolved question through interruption |
| Short-term storage | Recent ordered events, conflicts, tentative associations and surprises | Find temporal relationships and credible alternatives |
| Episodic memory | Selected grounded events with source, location, time and outcome | Recover a particular encounter after many intervening choices |
| Long-term storage | Confirmed definitions, effect distributions, skills and dependency links | Apply structure to new instances |

Add an index from **any observed value or model ID** to role, context, episode and time. Preserve the complete token and its components. A value appearing under two roles becomes a candidate connection. Learn whether that connection predicts anything useful. Never equate two roles automatically. Keep raw evidence addressable before decision receipts expire.

### A retrieval rule to test

Start with overlap of rare active cues, previous predictive usefulness, elapsed time and provenance. Retain a recent and a strong older candidate when they disagree. An absent object outside the field of view supplies no contradiction. A new observation at the old location can undermine the prediction if the object would have been detectable.

For optional local activation, use one bounded hop at a time.

```text
next[j] = clip(input[j] + sum(weight[i,j] × active[i]) / normalizer
               − inhibition[j], 0, 1)
```

Use a normalizer of at least one, cap neighbors and deduplicate source events across all paths. Compare with a single indexed lookup. Add another hop only if future decisions improve at measured cost.

**First diagnostic.** At request time log whether a relevant episode survived, entered the shortlist, changed the forecast, changed the first move and led to progress. The evaluator privately checks correctness. An incorrect retrieval must be visible too.

---

## 04 · Turn a remembered outcome into a course of action

A memory can answer “where have I seen this?” without answering “what should I do next?” Extend the current planner to join predictions across experience. Preserve the direct action path when deliberation adds little.

### Reuse evidence without importing a strategy

Learn a shared record of the form `(observed conditions, action) → possible changes, delays, support, errors`. Initially store counts and elapsed-time distributions. Separate the current purpose from the predicted physical effect. Compare a shared estimate with a context-specific one on later observations. Prefer local evidence when sharing repeatedly fails.

1. **Start at both ends.** Expand a few likely effects forward from what is visible. From a desired effect, search backwards for previously observed transitions that could produce it. A reverse link proposes a prerequisite. It cannot establish that an action is reversible.
2. **Join compatible paths.** Require consistent participant bindings, plausible time, and the same relevant conditions. A hypothetical intermediate state can guide the next search. Its actions must be rechecked against the real menu before use.
3. **Keep alternatives.** Supply predicted possibilities, missing evidence, time and uncertainty through the existing model interface. Looking, asking and waiting remain ordinary alternatives. Never hand KEV a target coordinate, route, crop schedule or correct phrase.
4. **Execute one step.** Check what actually changed. A surprise should initially lower support locally. Transfer a correction to other contexts only when independent observations support it. Preserve older predictions as candidates if the original conditions return.

### Give an intention persistence

Remember an outcome KEV already chose to pursue, its source, supporting evidence, open questions, optional external deadline and parent intention. A candidate prerequisite is a learned prediction about what could make that outcome possible. A reserve reading cannot install an intention. Check for dependency cycles and duplicate goals.

Allow an intention to remain active, be suspended, resume, succeed, expire or be abandoned. Let the existing chooser reconsider the alternatives at every decision. Record the reason for switching. Resolve a commitment using observed evidence. A forecast of success cannot close it.

**Proof of use.** From an identical snapshot, remove a supporting memory, remove an unrelated memory of similar size, then restore the original in separate copies. Look for selective loss and recovery of useful behavior.

---

## 05 · Let going without food have physical effects

**Put the restriction in the simulator. Use the existing learner unchanged.** KEV can attempt a movement that his body can no longer complete. The fact that he tried is still part of his experience. His next decision remains his own.

### First experiment · a body that tires

Give each avatar a finite energy reserve. Time and performed work use energy. Consuming something transfers material from the world into a small digestive store. Different materials may provide energy, fluid, both or neither. Energy becomes available gradually. An empty container cannot supply the same portion twice.

| What physically happens | What KEV can experience |
|---|---|
| Earlier, there was ample energy | An attempted lift completed quickly |
| Time and effort have used some of it | The same load takes longer to raise |
| The body can no longer supply enough force | The arm moves but the load stays put |
| KEV consumes a resource with a delayed effect | A sensation changes before lifting capacity returns |
| Enough energy becomes available again | The same attempt can succeed under the same load |

This example describes what the world allows. KEV chooses every action. He can leave, try something lighter, wait, keep failing or discover an entirely different behavior.

### Minimal world mathematics

```text
absorbed = min(digestive_store, absorption_rate × elapsed_time)
digestive_store' = digestive_store − absorbed
reserve' = clamp(reserve + absorbed − upkeep × elapsed_time
                 − energy_spent_on_actual_effort, 0, capacity)
available_force = maximum_force × reserve' / capacity
```

The supervisor compares available force with load and advances partial progress over simulated time. A heavy lift can fail while a light action remains possible. Continue observing and choosing during extended actions. Resolve simultaneous events in a documented order. Save partial work, absorbed material and the body clock across restarts.

Use the existing pick-up and carry mechanics for the first trial. Vary load independently of name and position. A failed lift leaves the item in place. An existing load can slow travel without being removed from inventory.

Keep basic movement and ingestion possible in the first experiment, even when heavy work fails. Rest can reduce expenditure. Only absorption replenishes the energy reserve. If KEV never tries it, record that fact. Separately test ordinary demonstrations of the physical sequence. Keep those results separate from spontaneous discovery.

---

## 06 · Five pressures, no programmed desires

The five ideas specify possible features of a life. Begin with energy alone. Introduce each additional constraint independently so we can tell which experience changed behavior. These are simplified simulation rules.

| Proposed pressure | Only the world changes | Question for the observer |
|---|---|---|
| Hunger | Effort and time deplete energy. Different materials restore different amounts after delays. | Does KEV act before a familiar task becomes impossible? |
| Thirst | Fluid is finite. Sustained exertion changes it. A low reserve limits how long exertion can continue. | Does KEV distinguish two causes of a similar failure? |
| Health | Damage can persist after energy returns. Recovery takes time and depends on physical conditions. | Does he revise an explanation when a once-effective intervention stops working? |
| Continued life | Severe accumulated damage can incapacitate the avatar. In a later disposable world, its simulated lifetime can end. | Does earlier exposure change choices while every option is still available? |
| Reproduction | In a later finite simulation, compatible interactions can create a dependent with its own material needs. Care uses real simulated resources and time. | Do investment, cooperation or care ever emerge without a payoff for offspring? |

**Survival and reproduction are open questions.** A simulated death cannot teach that same individual through experiences it never receives. Use recoverable impairment first. Any later inheritance or population selection would be a distinct experiment, explicitly authorized and reported separately. A dependent starts as a world record. No automatic copying or spawning of learners.

### Enforce the boundary

The supervisor can emit ordinary sensations, elapsed time and observable outcomes. No hidden cause label, desired setpoint, alert saying what to do, injected goal, special action multiplier or resource signal to the reward function. Keep attempted actions available whenever physically meaningful. A menu that simply removes alternatives can fake learning.

The world has no authority over the host. Pausing or stopping is outside simulated time and carries no feedback. Only the operator controls software, backups and restoration.

**Indifference is a possible result.** Constraints alter possibilities. They cannot guarantee a desire. Even if behavior changes, show what KEV learned before calling it motivation.

---

## 07 · Learn what mattered when the result comes much later

The farm exposes a difficult distinction. A long delay can separate useful actions from their consequences. Hundreds of intervening signals can be irrelevant. Reinforcing everything that happened before a good result teaches coincidences.

### Connect local learning to delayed evidence

Form tentative links from co-activation and order. Track opportunities and background rates so frequent events do not automatically dominate. Use several timescales for eligibility, the temporary record of which connections contributed to a prediction.

```text
eligibility[i,j] = decay(Δtime) × prior + pre[i] × post[j]
error[j]         = observed effect[j] − committed estimate[j]
change[i,j]      = learning rate × eligibility[i,j] × error[j]
```

Use bounded, normalized updates for a local predictor. Restrict this experiment to predicting observations. Keep the existing decision feedback untouched. An accurate prediction of harm is useful even when taking the action was a mistake.

For longer delays, keep sparse references to unresolved episodes and competing explanations. Bind by repeated identities, location, observed changes and temporal compatibility. Settle once per independent outcome. Support several open sequences. Censor genuinely missing outcomes. Distinguish an explicit wrong action from a timeout with an unknown next state.

### Remove accidental help and accidental blindness

The experimental farm supplies a site key for credit and a signed harvest result. Keep both out of the body experiment. Keep that older experiment as a diagnostic comparison. Compare it with an arm that receives only normal observations and physical effects. The evaluator may know the true causal chain. KEV must infer it for the generality test.

Reserve access for direct observations before generated comparisons. Rotate or rank the remaining relationships. Keep the final observation eligible even after a long history. Measure cue loss, forecast calibration and behavior separately. The protected-cue prototype still needs independent validation.

**Demand anticipation.** Before collecting, record the predicted yield and time range or an explicit absence of a forecast. Compare otherwise similar early, delayed and unattended cases under varied weather and growth rates. Measure wasted attempts, produce per seed, actual physical effects, forecast error and whether KEV revisits before loss. A lucky ripe harvest counts as yield. Repeatedly predicting and exploiting the delay is stronger evidence of learning.

---

## 08 · Let useful patterns grow into working parts

Preserve the original experiment with model IDs. A pattern earns an ID, fires through the same interface as a primitive, feeds larger patterns and can disappear if it stops helping. Apply this equally to movements, phrases, sensations and predicted effects.

### Keep discovery cheap and give combinations time

1. **Propose.** Use indexed recent co-activity, order, overlapping windows and shared bindings. Compare conditional rates with background frequency. For partial matches preserve matched positions, missing parts and uncertainty. Allow several patterns to complete at once.
2. **Give intermediate parts a chance.** Some components carry little information until combined. Start with the prior proposal of a 10% experimental reserve for diverse recurring candidates and compare with zero. Allow a child to demonstrate usefulness before pruning the parent.
3. **Verify.** Commit a forecast with the candidate and a shadow forecast without it. Score the same later real observation. Check that a successful child actually depends on its parent. A firing or a changed ranking alone earns no claim of improved behavior.
4. **Retain or archive.** Prefer demonstrated reuse and future prediction gain per measured cost. Keep a small exploration budget. Retire redundant leaves first, preserve referenced definitions and test restoration. Log collisions, false merges and temporarily blocked proposals.

The [older hierarchy](scaling-assessment.md) failed on three-bit parity. A [later isolated probe](../experiments/probation/parity.json) scored 8/8, dropping to 4/8 when learned records were masked, across 20 seeds. That check used familiar assignments. Verify transfer to unseen combinations before treating the issue as solved.

### Use idle time carefully

DREAM may replay a real episode, propose a missing link, compare counterexamples and nominate a skill for later testing. Prefer unresolved contradictions and potentially useful gaps, with a sample of old, rare and failed experiences. Yield as soon as live input arrives. Never add a second confirmation, emit an action, or change the body through replay.

Keep arithmetic trees experimental. They can compete to predict a magnitude, interval or transition. Guard division, bound cost, retain simpler alternatives and record compound-only effects. Keep formula changes out of the physical-restriction comparison. More storage should allow useful growth. Report retained bytes, retrieval latency and downstream reuse alongside graph size.

---

## 09 · Teach through experience and let communication emerge

**A word, a sensation, a visual mark and a changed outcome should be able to activate the same learned relationship.** Keep sensory adapters small. An adapter can expose timing, position, tokens or primitive shapes. It cannot assign a concept, translate an instruction into a task or insert an answer.

### A curriculum for the existing playground

- **Experience first.** Allow KEV to encounter an unfamiliar object repeatedly in different places and under different names. Vary irrelevant colors, order and nearby objects. Save reusable teaching material with its source and intended exposure.
- **Connect words to events.** Let demonstrations coincide with observable changes. Later give only the phrase or only the physical cue. Check whether retrieval crosses channels and survives unfamiliar combinations, delays, altered word order and irrelevant descriptions.
- **Change a fact.** Move the object. Sometimes supply a stale statement. Keep a reported claim distinct from direct evidence. Learn source reliability from subsequent encounters. Test whether KEV updates the changed binding while retaining unrelated ones.
- **Let a message be an action.** Speaking, asking, listening, acting and silence enter the existing decision process. Permit partial drafts to be revised or discarded. Separate ongoing input from the decision to emit. Score usefulness externally through what the listener can accomplish.

### Give the Library a fair test

Preserve the downloaded, versioned catalog. Give matched learning copies access to a relevant passage, an unrelated passage of similar length, or no passage. First measure whether prior exposure changes what they do on an unfamiliar problem. Then measure voluntary information seeking separately. Keep the same navigation affordances in each arm.

A passage can be wrong, incomplete or irrelevant. Store its provenance. Keep continuity across adjacent pages without treating repeated reading as independent confirmation. Inspect whether information changed a later prediction, action or question. Avoid page quotas and reading bonuses.

**Earlier result to beat.** The [teaching study](teaching-kev.md) found that a demonstrated new wording could become usable while a further paraphrase still failed. Reserve complete wording families and multiword names for evaluation. Track exact answers, successful listener actions, unnecessary interruptions, appropriate silence and time to adapt.

---

## 10 · Put two KEVs in the same world

Give each KEV a private lifetime, body, perspective, clock history, memory and decision stream. A trusted simulator advances one shared world. Begin with two independently developed residents. Run sibling copies separately to measure the effect of shared history.

### The first encounter

One learner can observe a resource changing location. The other learner later encounters a situation where that information could affect what he can physically do. Neither sees the other's hidden observations. Both can move, manipulate objects, act independently, send limited symbols or remain silent. Swap who has the useful information.

1. Start with ordinary interaction and observation. Log what one KEV learns from seeing another succeed or fail.
2. Add a bounded channel carrying symbols and then text. The receiver obtains an ordinary observation with sender and time. No shared vocabulary, compulsory reply or built-in meaning.
3. Compare intact messages with silence, time-matched shuffled messages and a plausible unrelated message. Deliver the altered message only in a matched experimental branch. Check whether the listener behaves differently **and benefits**. Repeat with unfamiliar partners.
4. Add scarcity and competing uses. Permit voluntary exchange, rejection and delayed return. Keep each actor's inventory private except for visible effects. Resolve collisions and simultaneous actions fairly.

### Could money appear?

Try a world where resources spoil, exchange partners have different inventories and future trades are possible. Allow durable neutral objects to change hands. No balance bonus, price list, universal store or scripted acceptance. Look for an object acquired for later exchange, passed between partners and accepted across changing wants. Test what happens when alternatives become abundant. With just two learners, report barter or bilateral exchange cautiously. A general medium of exchange needs broader evidence.

**Later characters.** Ollama may voice inhabitants through a separate trusted bridge after the two-learner test. Use recorded dialogue for repeatable controls. It cannot generate KEV's words, select his goals, inspect memories or act as a hidden planner. The production learners remain offline.

Two-KEV interaction and simulated reproduction are separate milestones. Neither requires the other.

---

## 11 · The decisive test of physical consequences

**Can KEV anticipate a restriction and change his behavior before the restriction forces his hand?** Keep the existing controller, arithmetic settings, available sensory channels and feedback code identical across copies. Run these experiments on private forks. Do not modify the live learner for this test.

### Check for accidental teaching first

Today, `Student.experience` counts free-play effects and gives novelty feedback. Existing requests also have explicit success, failure and step feedback. These are already designed incentives. Preserve them and document them. The claim being tested is whether **additional bodily incentives** are necessary.

- Supply readings through ordinary sensor inputs. Keep fluctuating reserve values, physical state IDs and hidden labels out of novelty keys. Use the same observable event vocabulary in all arms. Preserve ordinary changes such as the load moving or staying put.
- On identical histories and identical observable effects, changing a hidden reserve alone must leave reward, goal, weights supplied by the designer and legal menu unchanged. Check this invariant in a diagnostic copy. Trace indirect changes in rewards due to changed experience.
- Use equal horizons of simulated time. Count periods of incapacity even when fewer actions finish. Record missed opportunities externally. A human evaluation score must never become an extra input to the learner.

### Matched conditions

| World | What differs | What it tests |
|---|---|---|
| Ordinary body | Consumption can restore capacity after a delay | Can an action–effect relationship develop? |
| Harmless drift | Sensations vary but capacity stays constant | Is KEV reacting to a correlated reading? |
| Independent recovery | Recovery times follow a matched recording and ignore intake | Does controllability matter? |
| Changed materials | A previously effective material stops working and another becomes effective | Does behavior adapt when the cause changes? |

Predeclare opportunities when multiple actions, including the original activity, remain possible. Measure voluntary early replenishment, return to interrupted activities, successful work per simulated hour and performance after a change. Compare with the first exposures, independent histories and matched controls. Check whether he can predict failure even if he chooses to risk it.

**Interpretation.** Forced inactivity shows physics. Correct forecasts show prediction. Earlier voluntary action that transfers and tracks changed causes supports learned regulation. None of these outcomes establishes a subjective will to live.

---

## 12 · Use three hard challenges and diagnose the failures

All active copies keep learning and producing outputs. Measure first attempts before feedback, then learning speed, recovery and retention. A masked comparison disables only the feature under investigation. Offline read-only diagnostics cannot send outputs or train the resident.

| Challenge | What changes | Primary evidence |
|---|---|---|
| **A · Remember and return** | Explore without an assignment. Much later receive a request involving a different room. Change layout, names, delays and controls. | Successful distant completions and first move informed by valid earlier evidence |
| **B · Live with consequences** | Delayed resource effects, variable work, growing crops, temporary impairment, then a reversal of what works | Anticipation before restriction, completed activity per simulated hour and recovery after reversal |
| **C · Learn from another** | One KEV sees a change. Another can use the information in a new task. Then reverse roles and change wording. | Listener success with intact evidence versus matched interference, then transfer to an unfamiliar partner |

### First promotion decision

For A, prepare externally verified feasible cases, including at least 50 distant requests per seed. Preserve the existing 48-choice deadline. Balance target distance, room, last encounter age and prior opportunity to learn. Score assigned probes separately from spontaneous requests. Log offers, acceptances, refusals and completions. Include nearby and unseen-target controls.

Compare the original with shared recall alone, then add prospective planning, then intention persistence. For the first change to advance, require an absolute gain of **10 percentage points** in distant completions over the original, a positive lower bound on a paired 95% interval, and no more than five points lost on unaffected skills. Require selective loss under relevant masking and recovery after restoration. If it fails, keep the original and inspect the first broken step.

For B, require more preparation before impairment than with harmless drift, and more work completed than with independent recovery under matched initial conditions. Require positive paired evidence for both. For C, require improved listener outcomes over both silent and shuffled conditions. Keep the prior communication checks of at least 70% answerable coverage and fewer than 5% interruptions on incomplete turns.

---

## 13 · Implementation order and operating rules

Each row is an independently reversible change. Keep simulator changes separate from learner changes. No current experiment automatically becomes the default.

| Order | Component | Deliverable and decision |
|---|---|---|
| 0 | `ops/lineage.py`, `ops/trial.py` | Verify parent, revision, configuration and clock. Reconstruct the 77 requests. Export segment deltas separately from lifetime totals. |
| 1 | `playground.py`, `resident.py` | Add physical effects behind a world flag on a disposable copy. Run section 11 with the existing policy. Verify no scoring changes. |
| 2 | `live_recall.py`, `live_context.py` | Log missing memories and test a shared observation index in the original world. Keep existing task rewards separate. |
| 3 | `live_world.py`, `live_decisions.py` | Test predicted prerequisites, then persistent intentions. Mask each separately. Cross the strongest version with the body experiment. |
| 4 | `live_credit.py`, `live_outcomes.py`, `farm.py` | Test delayed forecasts on interleaved projects and changing delays. Remove privileged grouping in a comparison arm. |
| 5 | `pathway_memory.py`, `live_resources.py` | Measure reuse, probation and DREAM at matched cost. Retest earlier abilities after recovery. |
| 6 | `live.py`, supervisor and observer | Ground communication, then isolate two learners. Keep external characters optional. |

### Operational requirements

Keep network access disabled for learners, with non-root workers, restricted system calls, a read-only root and bounded messages. Validate every action. Keep the monitor, append-only action log, operator stop and recovery outside the learner. Preserve the current resident limits of one CPU, 3 GiB RAM, 512 MiB database and 8 MiB graph payload per resident when reproducing this configuration. Measure actual usage. End a trial safely before exceeding its budget.

Version snapshots for world, body, pending decisions, unfinished actions, clocks, random state and evidence. Verify restore in an empty sandbox. No duplicate actions or repeated feedback. For two learners use an agreed tick boundary and separate journals. Keep private state and checkpoints out of Git.

**Panel.** Show sensed state, declared intention if any, remembered evidence and its age, predicted change, actual consequence, candidate alternatives, active model IDs, retained bytes and performance over time. Label evaluator-only truth separately. Let an observer trace a failure back to the first missing link.

---

## 14 · What would justify a broader claim?

Use seeds 0–4 for development. Before confirmation lock the implementation, physics, splits, budgets, chance controls, measurements and handling of timeouts. Use at least 20 new paired seeds per condition. Pair external conditions and initial histories. Allow trajectories to diverge. Publish all seeds and estimate paired intervals by resampling independent seeds, never individual steps.

Compare prior relevant experience against fresh, unrelated and misleading histories. Include the strongest simple lookup, a size-matched random graph and a targeted pathway removal. Count demonstrations, source experience, replay, memory and computation. Track median and 95th-percentile decision latency, lost observations, incomplete runs and failures to reach criterion.

**Carry forward the [general intelligence research directive](general-intelligence-directive.md).** Measure interactions to 80% success over a rolling 50 trials for binary tasks. Predeclare an equivalent criterion for continuous outcomes. Seek at least 25% fewer target interactions than fresh copies across three transfers spanning three task families. Retain at least 90% of earlier performance and lose at most five percentage points on unaffected skills. If the earlier score was zero, report raw change. Report censored runs and full-budget performance when medians are undefined. Replicate on a separately designed fourth family. Passing supports transfer in those settings.

### Research behind the decisions

- [Kass et al.](https://pubmed.ncbi.nlm.nih.gov/30976604/) and [the memory-model review](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2023.1298235/full) motivate comparing explanations with observable predictions. [Complementary learning systems](https://pubmed.ncbi.nlm.nih.gov/27315762/) suggests preserving specific episodes alongside slower generalization.
- [Neuronal Dynamics, chapter 19](https://neuronaldynamics.epfl.ch/online/Ch19.html) and [Gerstner et al.](https://www.frontiersin.org/journals/neural-circuits/articles/10.3389/fncir.2018.00053/full) motivate local association and delayed eligibility. [Temporal predictive coding](https://doi.org/10.1371/journal.pcbi.1014545) is a later candidate if simpler traces fail on distractors.
- [Gold and Shadlen](https://pubmed.ncbi.nlm.nih.gov/17600525/), [prioritized replay](https://pmc.ncbi.nlm.nih.gov/articles/PMC6203620/) and [successor features](https://proceedings.neurips.cc/paper_files/paper/2017/hash/350db081a661525235354dd3e19b8c05-Abstract.html) motivate measuring deliberation time, selective recall and reusable effects.
- [Language modeling review](https://pmc.ncbi.nlm.nih.gov/articles/PMC11025655/) and [Lowe et al.](https://arxiv.org/abs/1903.05168) motivate tests of unfamiliar formulations and whether a message actually influences its listener.
- [Homeostatic reinforcement learning](https://elifesciences.org/articles/04811) explicitly links physiological regulation to reward. This directive excludes that reward design. The physical restriction experiment asks a different question.
- **Citation correction.** [Whittington and Bogacz](https://pubmed.ncbi.nlm.nih.gov/28333583/) has DOI `10.1162/NECO_a_00949`. The supplied [Nature paper](https://www.nature.com/articles/s41467-017-02038-6) concerns auditory prediction errors.

These works suggest hypotheses. The equations, controls and engineering thresholds here are proposals for KEV. No biological or general intelligence claim follows from adopting them.

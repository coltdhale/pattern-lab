# Feature: KEV · Abstract relationship discovery

**Specification v1 · Proposed research and engineering milestone · 21 December 2026**

**How a relationship becomes a new model**

**Can a machine discover that two measurements add up to a third, use the same relationship to find a missing quantity, and later use it to decide what to do?**

Imagine KEV watching a cart. It sees three packages on board, watches two arrive, and later counts five. It sees the same thing happen with different loads. One day the camera looking into the cart goes dark. Can KEV anticipate the load? Can it tell how many packages disappeared between two counts? Can it decide whether to send a second cart?

```text
Count before       Arrivals             Count after
     A        +       B          =           C

Predict the result        C = A + B          3 + 2 = 5
Infer a missing input     B = C − A          5 − 3 = 2
Build a new model         D = capacity − C   8 − 5 = 3 free spaces
Act on the result         D ≥ next load      Compare before dispatch
```

The operator library gives KEV elementary ways to manipulate values. Experience must determine which observations fill the roles, when the equation applies, whether to trust it, and whether its output helps another model. The evaluator keeps the correct quantities, actions and messages private until feedback is due.

**The central deliverable is a learned relationship with its own identity.** It must produce an occurrence, participate inside a later model, survive restart, and have a measurable effect when removed. A correct answer alone does not establish that chain.

### Reading guide

- **The idea and the mathematics** cover variable binding, arithmetic, equations, uncertainty and recursive discovery.
- **The implementation** covers the shared graph, evidence, memory, planning, communication, runtime and operator controls.
- **The proof plan** defines the first experiment, the Unfamiliar World Challenge, matched controls and release decisions.

This is a specification for future work against revision `2243024`. The examples are illustrative unless explicitly labeled as measurements. General intelligence is the long-term research question.

## The gap this milestone must close

The current system can discover **which inputs matter**. A selected pair can still lead to a lookup table that has never seen a particular combination. The next capability is learning **what operation connects the inputs**, then binding new observations to that operation.

The exploratory same/different check used 20 seeds, 1,280 labeled observations per seed, balanced probes and a changed background. Each cell below covers 80 frozen decisions. The source projection for the two lookup learners already selected the relevant fields.

| Input at evaluation | Hierarchy | Model reuse | Calibrated memory | Supplied equality signal |
|---|---:|---:|---:|---:|
| Familiar pairs | 80 correct | 80 correct | 80 correct | 80 correct |
| Withheld pairs of familiar IDs | 40 correct | 80 abstentions | 80 abstentions | 80 correct |
| Entirely new IDs | 40 correct | 80 abstentions | 80 abstentions | 80 correct |

A supplied equality signal directly exposes the critical comparison. Its score establishes that the downstream learner can use the signal. The hierarchy also received position-specific symbols, while the lookup learners received values in individual fields. Repeat with a shared typed adapter before attributing the gap to a particular learner. This small diagnostic motivates the design. It is development evidence.

### What stays, what changes

- Keep [Hierarchy](../../../pattern_lab/hierarchy.py) for unordered activations and its later confirmation checks. Add ordered argument bindings alongside it. A set of ingredients cannot distinguish subtraction in opposite directions.
- Keep [LearnedScope](../../../pattern_lab/transition_policy.py) and [ModelReuse](../../../pattern_lab/model_reuse.py) as proposal sources and controls. A selection of fields is a useful starting point for discovering a function of those fields.
- Keep the live sensory, grounded and room paths independently selectable during migration. The current offline planners and memory variants do not all run inside the live worker.
- Preserve the methods and costs in the [integrated challenge](../../../docs/integrated-challenge.md). The earlier reuse and primitive-only arms both scored 2,525/2,560 on frozen naming probes. Reuse must earn its place.

**Scope boundary.** First deliver a reproducible offline learner and its traces. Then connect that learner to the sandboxed live loop. Open-ended conversation, arbitrary executable models, real-world actuation and a claim of general intelligence are outside v1.

## What the letters stand for

A, B and C are **roles**. A particular occurrence supplies a value for a role. The same definition can run thousands of times without storing thousands of new equations.

Suppose model 17 counts visible objects. It fires once for the left tray and once for the right. Its occurrences carry counts 3 and 5. The expression uses the counts. Adding the two detector IDs would give 34, an accident of how the software numbered its models.

| Kind | What can be compared or combined | What must be rejected |
|---|---|---|
| Opaque symbol | Identity within a shared namespace, repetition, ordering in time | Arithmetic on ID numbers, lexical sort as physical order |
| Scalar or count | Compatible measurements, rates, changes and totals | Counting overlapping evidence twice as separate objects |
| Point or timestamp | Point minus point gives displacement or duration. Point plus displacement gives a point. | Adding two absolute times or mixing coordinate frames |
| Vector | Componentwise difference, distance or dot product with compatible axes | Mismatched dimensions or incompatible embedding versions |
| Boolean | Predicates, conjunction, negation, conditional binding | Treating an unknown observation as false |
| Strength | Evidence weight with declared calibration and source | Treating activation strength as the measured quantity |

### Binding is part of learning

A tuner might find that the first and last gauges predict a pressure drop. Swap the display columns at test time. The learned operation should follow the gauges when their identity is observable. If the roles cannot be resolved, keep multiple bindings or abstain.

Use producer, type, unit, extent, time, neighborhood and earlier relationships as possible selectors. Distinguish a stable sensor port from a transient array index. Record any identity or alignment the adapter supplies. Opaque symbols in different namespaces need a learned correspondence or an explicitly declared shared vocabulary.

**A measurement needs a source.** A row of four black pixels may be one mark. A count of pixel firings is a pixel count. Counting physical objects requires a separate grouping or tracking mechanism. Test raw perception separately from a trial that supplies object counts.

## The arithmetic available to a tiny model

A primitive is a small, registered operation. It has a type signature, deterministic evaluation, a defined failure result and a cost. Each can become a leaf or an internal node of the same graph. Begin with the smallest useful set and record the enabled registry for every run.

| Operation | Expression | Example of a possible use |
|---|---|---|
| Difference | `A − B` | A door is three cells to the left of an agent |
| Magnitude | `abs(A − B)` | Two readings are close regardless of direction |
| Sum | `A + B` | Contents after an arrival |
| Product | `A × B` | Travel at constant speed for a duration |
| Safe quotient | `A / B` | Units moved per elapsed second |
| Comparison | `A < B`, `A ≤ B`, `same(A,B)` | Order, sufficiency or repeated identity |
| Change | `A(t) − A(t−k)` | A reading is rising |
| Count | `count(distinct occurrences in W)` | Repetition within a window |

Ship subtraction, magnitude, addition, ordering and an identity comparison control first. Add products, quotients and temporal aggregates after the first blind arithmetic probes. Extend to vectors, dot products, distances and trainable micro-models only with matched controls.

### Rules of arithmetic

1. Use exact bounded integers for counts and exact symbolic identity for comparable categories. Validate types before using Python equality. Keep booleans separate from integers.
2. Normalize declared unit conversions before scoring. Addition and subtraction require compatible dimensions and valid point or displacement semantics. Multiplication adds unit exponents. Division subtracts them. Preserve entity kind, frame and calibration version separately.
3. If a denominator is zero or its uncertainty includes zero, return `unknown`. Reject nonfinite inputs. Return a typed failure on overflow, clock mismatch, missing arguments or stale observations. Log the reason.
4. Do not permit hidden shortcuts such as `count_correct_items`, `desired_side` or `same_as_target`. A generic identity operation is a supplied capability. Experiments must say whether KEV selected it or constructed an equivalent relationship from smaller operations.

A library is finite at a given revision. The useful combinations, their order and the number of clues a rule needs are learned under explicit resource budgets.

## From A + B to A + B = C

**Computing a sum and discovering an equation are different accomplishments.** The first evaluates a function. The second requires evidence that its result consistently explains a separately observed quantity in a particular context.

Suppose the following three dimensionless streams arrive from different sensors. The system sees two before the third. The column letters are for the reader. KEV gets typed occurrences and a forecast deadline.

| Trial | A | B | C revealed later | A + B | A × B | Absolute difference |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 2 | 2 | 4 | 4 | 4 | 0 |
| 2 | 1 | 4 | 5 | 5 | 4 | 3 |
| 3 | 7 | 3 | 10 | 10 | 21 | 4 |
| 4 | 0 | 6 | 6 | 6 | 0 | 6 |
| Frozen illustration | 11 | 8 | 19 | 19 | 88 | 3 |

After the first observation two hypotheses agree. A useful next example is one where they disagree. In a simulator KEV can choose a permitted experiment to reveal that difference. In a passive stream it can wait. The table illustrates the logic. Four observations are insufficient for the proposed promotion gate.

### Represent one equation with several queries

```text
Equation E17          residual r = (A + B) − C
Forward query         A, B visible     predict C = A + B
Missing input         B, C visible     infer   A = C − B
Missing input         A, C visible     infer   B = C − A
Consistency check     all visible      measure abs(r)
Underdetermined       only C visible   keep the constraint open
```

The inverse rules for registered operators are supplied arithmetic. Track evidence separately for each query direction. Predicting a future reading and reconstructing a past reading have different visibility requirements. An inverse becomes eligible for use only when its inputs are available and its direction has been checked.

If `A × B = C` and `A = 0`, then `C = 0` leaves B undetermined. A nonzero C contradicts the exact equation. If `abs(A − B) = 3` and B is 7, A might be 4 or 10. Preserve both feasible values until another constraint resolves them. Never manufacture a unique answer.

## Discovering equations without a named target

Consider a panel of gauges with unfamiliar labels. No one says “predict the third gauge.” KEV can look for recurring relationships among the gauges, then test whether a candidate helps reconstruct a missing measurement or predict a later one.

| Frame | Port U | Port V | Port W | Port X | Port Y |
|---|---:|---:|---:|---:|---:|
| 1 | 9 | 2 | 7 | 5 | 4 |
| 2 | 1 | 3 | 11 | 8 | 6 |
| 3 | 8 | 6 | 10 | 4 | 2 |
| Later masked replay | 3 | 7 | ? | 9 | 4 |

An observer might notice `V + X = W`. Equivalently, `W − V = X`. If the relationship holds, the hidden reading is 16. A single frame also supports `V + W = U` in frame 1. Frame 2 disproves that guess. A useful discovery engine should keep several possibilities long enough to see this difference.

### A bounded search for triples

1. On discovery frames, group observations by compatible type, unit, clock and session. Index measured values for each group. Use exact integer keys or sorted ranges for uncertain values.
2. Pick pairs from the neighborhood budget. Compute a legal result such as `v + x` or `w − v`. Query the index for nearby third values. With distinct, independent measurements, nominate a signed equation such as `(+V, +X, −W) = 0`.
3. Canonicalize linear identities by collecting signed coefficients in stable role order and fixing the leading sign. Keep temporal roles and units. Index inverse queries under the same equation. Preserve separate evidence for each visible-input mask.
4. Reject self-fulfilling identities such as `(A + B) − A = B` when the left side already consumes the target B. A total made by KEV itself cannot independently confirm its own definition.
5. On later frames choose the mask before seeing values. Withhold one channel and every derived feature that depends on it. Commit the estimate, reveal the sensor reading and score every opportunity, including misses. Search hits on discovery frames earn no confirmation credit.

Track reconstruction and future prediction separately. Add a distractor that copies a true operand during discovery and diverges later. A model should report ambiguity until evidence can separate the alternatives.

## When an equation is almost right

A child pouring water from two cups into a jug will see a little variation. Some water sticks to the cups. A measuring device rounds its reading. An occasional spill changes the process itself. KEV should distinguish ordinary measurement error, missing observations and a change in the relationship.

### Give an error a physical meaning

For a candidate forecasting C, write `p = f(A,B)` before C arrives. When the measurement arrives, compute the signed residual `r = p − C`. A sequence of positive residuals means the model regularly predicts too much. Preserve the sign even when ranking by absolute error.

```text
Reading A       1.20 L ± 0.02 L
Reading B       0.80 L ± 0.02 L
Forecast        2.00 L ± 0.04 L
Observed C      1.97 L ± 0.02 L
Residual       +0.03 L
Error bound     0.02 + 0.02 + 0.02 = 0.06 L
```

For declared worst-case absolute bounds, sum the bounds for addition or subtraction. Propagate intervals for products and safe quotients. A residual inside the combined interval is compatible with the equation. It does not prove it. A device reading 1.60 L in the same example merits investigation.

### Score every eligible opportunity

- Exact tasks use 0 for a correct answer and 1 for an error or abstention. Report abstentions separately. Record coverage and accuracy among attempted answers.
- For scalar ranking use `loss = min(1, abs(r) / S)`. S is a positive scale in the target unit fixed from sensor range or training data before comparison. Log absolute error and the proportion within the predeclared measurement bounds too. Never fit S on the test stream.
- For binary probability forecasts use `(p − y)²`. Keep probability, match strength and measurement precision in separate fields.
- When the real target is missing, mark the example unresolved and count it separately. If the target is present and a candidate declines an eligible forecast, charge maximal task loss. A resource failure gets its own flag and cannot improve headline accuracy by dropping a difficult trial.

A broad tolerance can make a useless model appear reliable. Lock tolerances, audit their width and compare point errors against the same baselines.

## How KEV finds a useful formula

Imagine a workshop containing small tools. Trying every arrangement of every tool quickly consumes the entire day. KEV should spend most of its effort on parts that have appeared near one another, while reserving opportunities for combinations it has never tried.

### A proposed search loop

1. Index visible occurrences by session, time, type, producer and location. Pick nearby or repeatedly associated partners. Include a seeded sample of rarely tried compatible partners.
2. Enumerate legal unary and binary operations within the work budget. Keep both directions of subtraction and division. Deduplicate symmetric operations by sorting whole argument subtrees with their bindings.
3. For each possible forecast, bind an observable target channel and time horizon. Learn a separate categorical decoder when feedback is an arbitrary name or polarity. Fit it on past examples only.
4. Run promising expressions privately alongside the current policy. Store all their forecasts before any feedback. Score on the same later events. Only a promoted expression may drive a live decision.
5. Propose new parents using the confirmed model's output. Permit a limited number of unconfirmed intermediate expressions to supply other private candidates so a useful chain can be discovered.

```python
for occurrence in newly_visible:
    for partner in neighbors(occurrence, budget, rng):
        for op, args in legal_bindings(occurrence, partner):
            signature = canonical(op, args, output_type, horizon)
            if already_known(signature) or creates_cycle(signature):
                continue
            if budget.consume_proposal():
                stage_for_future_events(signature)
```

**Keep structure in the signature.** Use operation version, ordered child references, role constraints, units, time offsets and parameters. The unordered leaf set used by the current hierarchy would merge `(A + B) × D` with `A + (B × D)`. They give 20 and 14 when A, B and D are 2, 3 and 4.

Start without fitted constants beyond typed zero and one. Later allow a bounded constant fitted on training residuals, freeze it during confirmation and charge for the extra parameter. Keep arbitrary identifiers, future values, sample indices and evaluator metadata out of the search.

## How a formula earns a permanent identity

An activation that occurs often can be an excellent clue or a persistent distraction. Association nominates a candidate. Predictions on new evidence determine whether it remains useful.

### A reproducible first promotion policy

These are proposed development defaults. Keep them in a versioned configuration, log their effect, and lock them before evaluation.

| Decision | Initial rule |
|---|---|
| Nominate | At least 8 distinct resolved events spanning 4 different operand tuples. |
| Start confirmation | Freeze the candidate structure, parameters, active reference and scoring rule. Use the next 32 eligible resolved events. |
| Promote | At least 90% coverage and mean loss improvement of 0.05 or more over the reference. Require both classes on binary tasks and variation in every claimed input. |
| Check scope | Test altered backgrounds, argument swaps, repeated values and a competing rule's strongest counterexample on development data. Narrow the scope or defer on failure. |
| Keep or retire | Recheck on later windows. Two losing windows trigger review. Protect dependencies and rare skills until a masked comparison establishes the cost of removal. |

For each common opportunity compute `gain = loss(reference) − loss(candidate)`. Use the best simpler reference selected on prior data, such as persistence, a running estimate, one operand, an exact lookup or an existing parent. Use the same target, visibility and loss for both. Charge one independent teaching event once per hypothesis. Overlapping matches from one frame cannot become multiple confirmations.

**A concrete decision.** If the reference misses 12 of 32 exact forecasts and a fully covered candidate misses two, its gain is `(12 − 2) / 32 = 0.3125`. This clears the gain gate. The scope and diversity checks still apply. A tie favors the cheaper definition. Rank remaining ties by a stable signature.

Report the number of proposals tried. Selecting the best of thousands of guesses can produce lucky winners. Confirm again on a locked family, compare against shuffled outcomes and publish failures. A promotion is an internal engineering decision. The research claim has a separate test.

## Learning a model that helps another model

The defining experiment is a relationship that earns a name and later becomes an input to a different computation. Consider a cart with capacity K and an incoming load L.

```text
A = 3       B = 2          K = 8         L = 4
   ↘       ↙                 │             │
  R17 = add(A,B) = 5         │             │
             ↘               ↓             │
              R29 = subtract(K,R17) = 3    │
                           ↘               ↓
                            R42 = ge(R29,L) = false
```

The numbers identify example definitions. The equations illustrate what discovery could produce. The simulator may offer wait, load, unload or request another cart. It supplies only permitted action names and consequences. Whether a false R42 should favor requesting a cart depends on the learned cost of waiting, spilling or requesting help.

### The difficult case is an invisible middle step

Suppose the learner observes A, B, K, L and the result of trying to load. It never receives the subtotal or remaining capacity. A correct subtotal might have no direct reward. A system that retains only individually useful parts could discard it before a useful child exists.

Reserve 10% of shadow slots, rounded up, for diverse recurring intermediates. Give each a bounded opportunity to participate in a child. Allow a chain of private proposals within the depth budget. Credit the chain on a later prediction. Compare the child with the intermediate masked, with a simpler direct expression, and with a random replacement of similar cost. Promote the required dependency closure together if justified. Label unobserved internal quantities as inferred. Several formulas may predict the same feedback.

### Prove reuse by intervention

- Record the exact revision of R17 used by both a numerical forecast and the later R29 computation. Test R29 on unfamiliar values.
- Disable R17 and its dependent cached results in a frozen copy. Compare predictions and task outcomes. Restore the same revision and replay identical inputs.
- Give a fresh learner the same primitive operations and target experience. Measure how many examples, operations and bytes the prior graph saves. A separately rediscovered copy gets credit for rediscovery only.

## When several explanations fit

Two rules can agree for a long time. A room light may switch on whenever a motor starts. It may also switch on whenever someone presses a button. If both events always coincide, passive observation cannot tell which intervention matters.

### Keep alternatives that make different predictions

Store a bounded set of hypotheses for each target and context. Include the incumbent, simple references, recently useful archived definitions and new candidates. Retain alternatives with distinct prediction histories. Evict by measured redundancy, loss and cost. The number present can grow or shrink within the configured resource allowance.

Start with decayed prediction losses on common resolved opportunities. Set `S ← 0.95 × S + loss` and `W ← 0.95 × W + 1` per hypothesis. Rank by `S / W` after a minimum support check. Compare candidates of different ages over an overlapping window. Keep a newly introduced candidate in private evaluation until it has earned support.

When two hypotheses disagree, record what observation would distinguish them. If a safe simulated action is available, compare expected disagreement reduction against its cost. A first implementation can rank allowed probes by the fraction of candidate pairs predicting different discrete outcomes, breaking ties by cost. Never grant new permissions to resolve uncertainty.

### Let small models coordinate

Borrow the swarm idea from the [research directive](../../../docs/general-intelligence-directive.md). A neighbor shares evidence, a dependency or a target. Permit one hop of scalar votes per tick. Group repeated root evidence before combining votes. If two votes share a source, count that source once or keep only the stronger supported vote from that group.

For comparable binary forecasts with independent support, start with a weighted mean `sum(w × p) / sum(w)` using nonnegative, clipped weights. Abstain if the denominator is zero. Update a connection only after comparing recorded predictions with and without its contribution. Keep exact measurements and competing categorical interpretations separate from the voting calculation.

Compare independent models, local coordination and a pooled predictor under equal budgets. Duplicate one vote 100 times, drop a sensor, and introduce a correlated distractor. Agreement alone may never create evidence. Keep voting optional if it does not improve outcomes.

## One network across senses and decisions

Use one definition registry per experiment. Give each live session isolated working state. Share durable definitions across sessions only through an explicit, recorded import or a declared shared experiment. Every source of activity produces the same kind of occurrence.

```text
Pixels · text · sensor values · actions · feedback
                     ↓
        Typed, located occurrences  ←  working memory
                     ↓
         Executable definition graph  ←  archived experience
           ↓          ↓           ↓
        Forecast    Compare     Propose new models
           ↓          ↓           ↓
        Action or wait           Private evaluation
           ↓                      ↓
        Consequence          New graph revision
```

### Three uses for the same mathematical idea

| Experience | Available input | Candidate relationship | Later use |
|---|---|---|---|
| Vision | Two horizontal coordinates | `x₂ − x₁` | Direction or spacing of an unfamiliar pair |
| Text | Located occurrences of two learned chunks | `start₂ − end₁` | Order, separation or overlap |
| Environment | Position before and after an action | `x_after − x_before` | Predict movement after another action |

Subtraction is a supplied primitive. Its presence in three places is weak evidence for transfer. A stronger demonstration reuses a **learned structure**, such as a signed gap followed by a learned direction test, with the same definition ID and new argument bindings. Keep channel-specific calibration and units in the binding. Moving between pixels, bytes and seconds does not make those units interchangeable.

### Prevent a shortcut at the adapter

Preserve the separate row identity and slot in [grounded outcome](../../../pattern_lab/grounded_outcome.py). A single opaque string such as `row:0:r7` cannot expose that another occurrence of row 7 occupies slot 2 unless an adapter preserves both attributes. Supply the two raw identities, their positions and provenance to every arm. Keep `same(top,bottom)` hidden in the primary comparison.

Keep repeated text occurrences and their ordered byte spans. The sorted set of cue IDs in the experimental room loses order and repetition. A relation learner cannot recover evidence discarded by its input adapter. Test byte order, two copies of the same glyph and one detector firing at two positions before proceeding.

## Executable records and interfaces

Implement the following data contract in Python 3.10 or newer. The broker supplies experiment, session and journal offset on an enclosing event. IDs below are local to that scope. Persist versioned data records. Never load generated source as a model.

```python
from dataclasses import dataclass
from typing import Protocol

@dataclass(frozen=True)
class Value:
    kind: str
    unit: str
    frame: str
    data: int | float | bool | str | tuple[float, ...] | None
    error_bound: float = 0.0
    reason: str | None = None

@dataclass(frozen=True)
class Occurrence:
    id: str
    model: tuple[str, int]
    time: tuple[int, int]
    extent: tuple[int, ...]
    value: Value
    parents: tuple[tuple[str, str], ...]  # role, occurrence ID
    roots: tuple[str, ...]               # original evidence IDs
    origin: str

class Operation(Protocol):
    def infer_type(self, args: tuple[Value, ...]) -> str: ...
    def apply(self, args: tuple[Value, ...]) -> Value: ...
```

| Additional record | Required fields and invariants |
|---|---|
| Definition | Stable ID, revision, registered opcode and version, ordered role selectors, child revisions, result schema, parameters, cost, status. Immutable once published. |
| Hypothesis | Expression ID, target channel and horizon, context, query direction, reference, distinct evidence counts, loss, scope and confirmation state. |
| Forecast | ID, graph revision, issue offset, visible inputs, prediction or abstention, expiry, alternatives and supporting occurrences. |
| Resolution | Forecast or action ID, outcome event ID, source, observed value, eligibility and loss. Resolve at most once. |

An operation evaluates values. A binding engine assigns occurrence IDs to roles. The graph executor creates an output occurrence, unions root evidence and records dependency edges. Stable serialized parameter order and revisioned signatures ensure reproducible reloads. Cycles require a strictly earlier time reference through working memory. Reject same-tick dependency cycles.

## The live cycle and the experimenter’s view

Run one serialized update function from live events, deterministic simulations and bounded replay. The event that teaches a rule cannot benefit from that update in its own score.

```python
def step(event, snapshot):
    verify_scope_sequence_and_origin(event)
    if is_retry(event):
        return original_receipt_or_conflict(event)
    evidence = visible_values(event, snapshot)
    results = resolve_prior_forecasts(event, snapshot)
    fires = activate_affected_definitions(snapshot, evidence)
    forecasts = predict_before_learning(snapshot, fires)
    decision = choose_action_or_wait(snapshot, fires, forecasts)
    change = stage_learning(snapshot, results, fires)
    return commit_once(event, forecasts, decision, results, change)
```

The trusted ingress separates observations from answers. For a labeled event, split the observation and resolution in journal order. A current decision may use an earlier action's now-visible consequence. Its training update becomes available on the next committed revision. A prediction about C cannot use C, any descendant of C, or an earlier copy of the answer from another channel.

### Proposed integration surface

- Route opt-in relation sessions through the same service from REST, WebSocket and simulation. Keep existing payloads and endpoints compatible. Add `POST /api/relations/{session}/events` for one typed event and `GET /api/relations/{session}/events?after=N` for ordered catch-up. Use the existing WebSocket with an explicit subscription and the same event IDs.
- Accept a client event ID, stream ID, sequence, time, schema reference and bounded values. Resolve later feedback by forecast or decision ID. Return a durable receipt on admission. Use 409 for conflicting retries, 422 for invalid values and 429 for capacity rejection before admission.
- Keep prediction, public output and feedback distinct. A decision can defer until a timer. Process new evidence ahead of a simultaneous timer and cancel stale drafts. Independent delivery must survive retries and reconnects.

### What the operator should see

Show a live trace such as “R17 predicted 5 from 3 and 2. The observed count was 4. R29 used that prediction. The system waited because a second explanation predicted 4.” Let the operator inspect bindings, measurements, errors, selected alternatives and later revisions. Masking and restoration run on disposable copies. Preserve start, stop, resume, restart, URLs and console history.

## Memory, revision and DREAM

An occasional wrong label should not erase a useful relationship. A persistent change should not leave KEV indefinitely defending an old answer. Give each kind of memory a distinct job.

| Store | Keeps | Revision rule |
|---|---|---|
| Working memory / STS | Recent occurrences, incomplete bindings, open forecasts, surprises and candidate explanations | Expire by event time and budget. Preserve evidence needed by unresolved decisions. |
| Long-term memory / LTS | Executable definitions, role selectors, retained examples, scope statistics, associations and archive references | Version on change. Protect live dependencies and rollback checkpoints. |
| DREAM workspace | A private snapshot, replay plan, proposed edits and validation scores | Discard proposals whose base revision is stale. Never deliver an imagined action. |

### Learn where a change belongs

On an error, keep alternatives alive. A sensor might have failed, a word may have changed meaning for one speaker, or a physical rule may have changed everywhere. Reuse the conflict search in LearnedScope to propose contextual bindings. Track recent prediction loss and unaffected skills to decide between local revision, retrieval and broader relearning. Never expose the evaluator's change flag.

[Earlier calibration trials](../../../docs/integrated-challenge.md) scored 9,652/13,440 during long bursts versus 8,499 for the original threshold. Immediately after genuine changes the adaptive variant scored 570/1,600 versus 741. Report both effects. Measure false switches, time to recover and missed changes independently. Include streams of previously unseen keys at full memory capacity.

### Idle work must earn its cost

1. Snapshot a committed revision only when foreground work permits. Select recent surprises, rare older skills and cases where plausible models disagree.
2. Try a small edit such as a new expression, a split by context, an archive retrieval, or a cheaper equivalent. Use one portion of the history to propose it and later disjoint events to compare it with leaving the graph alone.
3. Test previous skills, resource use and dependencies. Reject regressions beyond the declared tolerance. Commit with a revision check and a rollback record. Interrupt on new foreground work.
4. Compare no idle work, ordinary replay and selective structural edits at matched budgets. Count the extra work. Replay cannot create independent support, access locked probes, or provide the answer to a pending live forecast.

Keep restoration, reconstruction from surviving evidence and genuine relearning as distinct experiments.

## First experiment · Can KEV discover the rule?

Before building a larger world, run one small experiment that distinguishes recall, operation selection, composition and reuse. Score the first frozen prediction on every held-out example. Report each condition separately.

### Track A · Same and different

Use opaque identities and two roles. First reproduce the earlier four-identity check. Then use eight training identities and eight unseen identities. Withhold the ordered pairs in a two-by-two block of training identities. Both held-out identities must appear in both roles elsewhere. Balance positive and negative labels by sampling and randomize the mapping from truth to output label per seed.

Compare the original learners, a supplied equality bit, a search with a generic identity primitive and a search with that primitive disabled. Keep the same background changes and test arbitrary consistent renaming of the IDs. The supplied bit is a positive control. Discovering which arguments to compare is a useful result even though identity is supplied. In the disabled arm forbid equivalent identity shortcuts at ingestion.

### Track B · Arithmetic with a hidden target

Use signed dimensionless integers. Randomly choose a target family per stream from sum, ordered difference, product and absolute difference. Present two operands plus two independent distractors of the same type. Randomize input ports per seed. The agent receives the designated forecast channel and deadline. It must select the operands and operation without a family label.

- Train on 256 distinct ordered pairs sampled from the 441 pairs in `[−10,10]²`. Reserve the other 185 pairs. Score 128 fresh pairs where at least one operand has magnitude 11–20. Score swapped arguments, zero, negative values and ties separately.
- Repeat with an irrelevant input correlated with the target on training data and independent during testing. Log ties between formulas and performance when the shortcut disappears. This stress test is reported separately from the clean gate.
- In a separate unguided arm use the five-port discovery protocol. Hide port names behind random stable handles. Report time to first valid equation, precision of promoted equations, reconstruction by hidden role and false promotions on independent streams.
- On new sum examples change which role is hidden. Withhold one input and expose the other input and total. Test reconstruction separately from forecasting. Withhold both inputs and expect an underdetermined result.

### Track C · Constructed comparison

Use measured counts on a fresh stream. Disable direct equality, absolute difference shortcuts and direct two-input order tests. Allow subtraction, magnitude, typed zero and a unary zero test. Search for a chain such as `is_zero(sub(A,B))`. Declare the zero test as supplied. Score on unseen magnitudes and mask the learned difference. Arithmetic on opaque IDs remains forbidden.

## Second experiment · Does a new model help later?

This is the central test of growth. The first task teaches a relation. The second changes the desired action and surface form. The third asks another participant to benefit from it.

### Task sequence for a shared checkpoint

1. **Predict a quantity.** Observe a container before and after transfers. Forecast the total from two independent counts. Include occasional removals in a separately observable context. Lock an addition model only after later confirmation.
2. **Make a decision.** Move to a packing station. Show remaining jobs, two incoming loads and a container limit. Give feedback on the selected action only. Present enough cases where either operand alone is misleading. A successful agent can use its previous sum inside a comparison to avoid overfilling.
3. **Communicate.** One agent sees the incoming loads. Its partner sees the available capacities. Let them exchange a bounded symbol message. Judge the delivery by whether the partner chooses a suitable container with minimal waste. The simulator owns the answer and private views.

For packing use two sizes with distinct capacities. Randomize sides. Always include at least one adequate option in the first family. Reward the smallest adequate choice. Balance which side wins. For communication, compare with silence, shuffled messages and an oracle carrying the exact total. Randomize capacities independently of the sending side's vocabulary and exclude cases where either participant can solve the task alone using a visible shortcut.

### What counts as transfer?

Use fresh, relevant-history, unrelated-history and conflicting-history copies. Include a copy with the learned sum masked, a restored copy, an exact table and a shallow search over the same operator library. Hold the primitive library, target budget and permitted observations constant. Compare a hand-supplied total as a ceiling.

A black-box win may come from a better shortcut. Log a source model revision inside the target expression, the output used, the alternative without it and the changed action. Mask every path from the definition, including derived cache entries, then restore it. If removal changes nothing, withhold the claim that the model was necessary.

Test unfamiliar values, partners, screen positions and a changed underlying law separately. Run a reverse curriculum and a delayed return after restart. Report source cost separately. A source investment of 512 interactions that saves 14 on each equally useful later task would need 37 such tasks to break even on interaction count alone.

## The Unfamiliar World Challenge

Build one persistent simulated world that can demand several abilities together. Use the smaller experiments to diagnose a failure. The evaluator controls the following stages privately. The learner sees only the evolving world, permitted actions, observable requests and consequences.

| Stage | Experience | What to measure |
|---|---|---|
| 1 | Explore movable objects and unfamiliar controls | Learned effects and useful exploration per action |
| 2 | Encounter objects with repeated properties | Which relationships persist across identities |
| 3 | Operate switches and observe delayed changes | Prediction before intervention and assigned credit |
| 4 | Open a path, collect items and satisfy a capacity constraint | Full completion, steps, wasted actions |
| 5 | Encounter new arrangements, values and identities | First attempts before feedback |
| 6 | Reverse one convention for a subset of contexts | Time to recover and damage elsewhere |
| 7 | Coordinate with a participant holding different information | Listener success, timing and message cost |
| 8 | Move into a separately designed world with unfamiliar layouts | Transfer across new bindings and action effects |
| 9 | Learn a different objective within a fixed budget | Interactions saved versus fresh experience |
| 10 | Return after delay, interruption and restart | Old skill retention and exact recovery of committed state |

### Planning and communication

Use the existing action graph as a comparison. A proposed relation may predict an effect in a state never visited. Mark inferred edges separately from observed edges. Replan after each external consequence. Limit lookahead, prefer supported predictions, charge exploration to the action budget, and record failed plans. A simulator check of physical feasibility belongs to the evaluator.

Give two independent learners separate graphs and private views. Permit silence and a small neutral symbol alphabet with no predefined meanings. Compare messages received on time with delayed, omitted and shuffled delivery. Remove shared clocks or synchronize them across controls to detect timing shortcuts. A later human-language trial can ground learned messages in observed utterances. Keep external language-model assistance disabled in primary scores.

Advance to the large world after the blind relation and reuse probes can be replayed end to end. Record partial progress when full success is zero. A hand-authored policy may verify that a solution exists in the evaluator. It cannot supply demonstrations to a scored learner unless registered as a separate teaching condition.

## Measurements and decision rules

**Primary question.** Does acquiring one skill reduce the work needed to learn a different skill while earlier abilities remain available? Count all experience, including source training and replay.

### Lock the protocol before final runs

- Develop with seeds 0–4. Reserve 20 paired seeds per condition, initially 3000–3019, and an independently designed family using 4000–4019. If any reserved data guides a change, relabel it development data and reserve fresh worlds. Randomize both identities and the value-to-label mapping.
- For Track A use 1,280 balanced teaching events and 128 balanced frozen trials per condition, cycling through legal pairs with randomized nuisance features. Report distinct pairs as well as renderings. Track C uses 256 balanced teaching events and 128 frozen trials, with counts 0–15 in training and 16–31 on the unseen-range test.
- For transfer, allow 512 source interactions and up to 512 target interactions per comparison. Treat an interaction as one external decision opportunity, including waiting. For sequential rooms use 32 actions per episode and the separate episode budget below. Lock the task schedule, message budget, unit of analysis, stopping rule and chance policy in the manifest.
- Measure first attempt, coverage, cumulative reward and interactions to 80% success over the last 50 task trials. For long room trials use a separate budget of 512 episodes and report action counts. Mark failures to reach criterion as censored. If medians are undefined, report reward over the full budget and leave the interaction-saving gate open.
- Pair by world seed. Bootstrap seed differences with 10,000 resamples and a recorded random seed. Report 95% intervals, all denominators, negative transfer, training cost, peak bytes and p50/p95 latency. Log when action histories diverge.

### Proposed gates

| Claim | Minimum evidence |
|---|---|
| Basic relational generalization | Per clean family, at least 95% exact familiar accuracy and 90% on each withheld split with abstentions counted as failures. |
| Learned composition matters | Removing the relevant learned pathway lowers the claimed outcome by at least 10 percentage points. Restoring it reproduces the original frozen decisions. Rule out duplicate paths and target leakage. |
| Broad transfer | At least 25% fewer median target interactions than a fresh learner on each of three transfers spanning three task families. Require a positive paired benefit, independent replication and at most five percentage points of loss on unaffected skills. |

Retain at least 90% of each positive pre-change frozen skill score. Equal results with a simpler baseline narrow the architecture claim. A passing experiment supports the stated capability on the tested families. It cannot certify general intelligence.

## Tasks

Work in this order. Keep the experimental path opt-in. Each increment should produce a replayable result before relying on the next. Paths below are relative to the repository root.

### Task 1 · Establish a trustworthy baseline

1. Inspect the integration points with `rg -n 'class (Hierarchy|LearnedScope|ModelReuse|CalibratedMemory|LiveEngine|GroundedSessions)' pattern_lab`. Record the source revision, sandbox image digest, Python version and current unit-test results.
2. Create `examples/relation_trials.py` with separate generator, learner-facing adapter and evaluator. Lock visibility masks and seed schedules. Test label permutation, duplicate occurrences, renamed identities, reversed roles and no-answer controls.
3. Reproduce the exploratory failure with the original interfaces. For the four-identity split, withhold the Cartesian square of two IDs, expose the other 12 ordered pairs, repeat each remaining equal pair four extra times and shuffle 64 such rounds. Retain 4 probes per group per seed, seeds 2000–2019. Keep this separate from the larger locked test.
4. Add the shared adapter and matched baselines. Record a familiar success, a withheld failure, an abstention and a supplied-comparator trace. Inspect the actual serialized inputs seen by each arm.

### Task 2 · Implement typed math and equation queries

1. Add `pattern_lab/relations.py` for Value, Occurrence, Definition, typed failures and a versioned registry. Use standard-library arithmetic. Make registration an application startup operation.
2. Add a typed occurrence view to `observations.py` and `sensory_lab.py`. Preserve the current return format for existing consumers. Split values, roles and locations at the adapter boundary before any set conversion.
3. Implement exact scalar arithmetic and comparisons, then guarded inverse queries and bounded interval errors. Reuse one tested implementation of each operator for proposals, live execution and replay.
4. Add `tests/test_relations.py`. Cover equal IDs in distinct positions, subtraction order, unit mismatches, incompatible clocks, signed inputs, actual zero, unknown, overflow, inactive sensors, multiple solutions, forbidden targets and malformed definitions.

**First reviewable delivery.** Produce one end-to-end trace from unlabelled numeric inputs through an issued forecast and delayed score. A hand-specified sum may exercise the plumbing. Label it as a control.

### Task 3 · Discover and promote an executable relationship

1. Add `pattern_lab/relation_graph.py`. Index roles and descendants, canonicalize signatures, store predictions by event and horizon, and journal admission, expiry, confirmation, promotion and retirement.
2. Adapt proposal sampling and delayed confirmation from `hierarchy.py`. Preserve its unordered semantics for existing callers. Use `temporal.py` for time windows and `composition.py` as the earlier intermediate-credit comparison.
3. Implement the arithmetic search, five-port discovery and staged intermediates. Compare sampled and exhaustive search on small traces. Report missed candidates. Test a constant distractor, a correlated shortcut, an unhelpful parent with a useful child and a candidate equivalent to a cheaper formula.
4. Run Tracks A–C from scratch. Persist the winning expression, a losing one and a case on which their forecasts differ. Compare with the supplied operation, masked path and shuffled-feedback controls.

### Task 4 · Share the graph with action and memory

1. Add `pattern_lab/relation_session.py` as the common transition function. Adapt `transition_policy.py` and `model_reuse.py` to consume revisioned outputs. Keep projected fields and derived values distinguishable in traces. A numeric value must not be silently converted to a model ID.
2. Add `examples/relation_transfer.py` for the cart and packing experiments. Compare action learning through `policy.py` with the existing observed-transition planner. Measure the outcome of acting on a predicted result versus waiting for observation.
3. Extend `store.py` with a versioned relation namespace and a single writer. Add `tests/test_relation_session.py` covering input replay, late outcomes, conflicting retries, session isolation, stale proposals, full tables, interrupted updates and deterministic restart.
4. Reuse the snapshot and conditional commit approach of `GroundedSessions.propose` and `commit_proposal`. Test no replay, simple replay and DREAM. Test a repeated old convention after restart. Revisit both genuine changes and bursts of false feedback.

**Exit evidence.** Show a scalar learned in the first task appearing as a parent of a later acting model. Show the decision before removal, during removal and after restoration. Compare against a fresh learner under the same budget and publish the result even when reuse slows learning.

### Task 5 · Connect the live laboratory

1. Implement the trusted broker and isolated learner boundary in the [runtime plan](../../../docs/runtime.md). The learner receives bounded typed data and returns proposed state changes and allowed actions. The broker validates and commits them. Fail closed if the required isolation is unavailable.
2. Connect `api.py`, `live.py`, `grounded_session.py` and `panel.html` to the opt-in relation session. Preserve the original routes. Show expressions, input occurrences, visible roles, error bounds, alternative predictions, source revisions and exactly why a model was promoted.
3. Run a simulator and a live-shaped replay through the same session method. Disconnect and reconnect a viewer, interrupt a pending answer, deliver duplicate feedback and restart mid-session. Verify one committed result, one delivery ID and no extra model update.
4. Exercise 10,000 bounded events and at least two sessions. Check latency, queue age, graph pressure, dropped work and storage use. Use a disposable database. Never migrate an active operator session as part of an experiment.

### Task 6 · Test the Unfamiliar World Challenge

1. Implement `examples/unfamiliar_world.py` and isolated evaluator tests. Build on `world.py` and `challenge_world.py` while retaining their original benchmarks. Put hidden goals, stage counters, splits and acceptance scoring in the evaluator.
2. Build a two-participant exercise with separate stores, private observations, neutral symbols, delayed outcomes and a shared message budget. Score correct action by the recipient. Test silence, unrelated history and shuffled delivery.
3. Lock three transfers across independent families. Suggested transfers are visual spacing to navigation, temporal ordering to instruction following, and capacity prediction to cooperative packing. Verify that a new binding can reuse a source relationship at the correct level of abstraction.
4. Run matched histories and ablations, return to old skills, then replicate on the reserved family. Publish individual seeds, costs, successful and failed traces, and a decision for every acceptance gate. If a gate fails, isolate the smallest failing component before increasing scale.

**Defer** unbounded world expansion, autonomous code generation, general internet access and additional neural dependencies. A future trainable micro-model can participate through the same value and provenance contracts after its training cost and contribution are measured.

## Runtime and verification

The implementation target is the existing Python, SQLite, FastAPI and WebSocket stack. No new dependency is required for the first arithmetic and replay experiments. Follow the [development directive](../../../docs/development-directive.md) and [runtime limits](../../../docs/runtime.md). The following are proposed initial budgets per isolated trial.

| Resource | Initial budget and behavior |
|---|---|
| CPU, memory, process count | One CPU, 512 MiB, 64 processes. Stop and record any hard-limit breach. |
| Scratch, time and output | 32 MiB private scratch, 300 seconds and 8 MiB captured output per invocation. Split work by seed before a run if necessary. |
| Discovery | 16 neighbors per occurrence, 128 shadow definitions, 8 foreground levels, 4,096 recent occurrences per session. Count every deferred proposal. |
| Activity | 8,192 partial bindings per session, 10 ms foreground slice before yield, 256 bytes per public message. Charge all descendants to the same limits. |

Use a trusted launcher to enforce the output quota, record exit status and verify isolation. No network, external teacher, Docker socket, secrets, host mounts, real actuators or executable uploads. Keep the learner inside the sandbox. Use the following commands from the repository root for development after reviewing the image contents.

```sh
docker build -t kev-relations-v1 .
run_kev_relations() {
    docker run --rm --network none --read-only --cap-drop ALL \
        --security-opt no-new-privileges:true --pids-limit 64 \
        --memory 512m --cpus 1 --user 10001:10001 \
        --tmpfs /tmp:rw,noexec,nosuid,nodev,size=32m \
        kev-relations-v1 timeout 300 python "$@"
}
run_kev_relations -m unittest discover -s tests
# Proposed commands, available after the corresponding tasks
run_kev_relations -m examples.relation_trials --split development
run_kev_relations -m examples.relation_transfer --split development
run_kev_relations -m examples.unfamiliar_world --split development
```

Use a disposable database under `/tmp` for integration tests. Record the checked image digest for locked evaluation. The shell function illustrates the inner run. The outer launcher must also bound captured bytes and stop the container on timeout. A resource ceiling protects the host and defines the trial's cost. It does not prescribe how many concepts KEV may ultimately learn.

## Acceptance Criteria

### Implementation

- [ ] A typed expression can produce a new occurrence on a later event. Every argument is bound to a visible occurrence and every value has an auditable source.
- [ ] The learner can distinguish a measurement from an opaque ID, infer missing operands safely, represent ambiguity, and abstain on invalid arithmetic.
- [ ] A useful intermediate can survive through a child. Equivalent definitions are deduplicated without discarding order or grouping. No dangling dependencies or uncontrolled feedback loops survive validation.
- [ ] Labels stay hidden until predictions are committed. Feedback is applied exactly once. Replayed examples, echoed messages and duplicate votes add no independent support.
- [ ] The same learner code handles simulated clocks and live events. Frozen copies cannot mutate training state. Recovery reproduces the decision stream from the last commit.
- [ ] The operator can inspect an example through its whole history, interrupt idle work, observe a rollback and replay a masked decision without changing the live model.

### Research evidence

- [ ] Report separate scores for familiar tuples, unseen combinations, new identities, changed contexts and new value ranges. Separate supplied comparisons from discovered compositions.
- [ ] State the operator library, permitted observations, source training cost and any assumptions about alignment. Report the strongest matched baseline even when it wins.
- [ ] Demonstrate or falsify recursive reuse through removal and restoration. Measure helpful and harmful transfer, communication outcomes, retention, uncertainty and compute cost.
- [ ] Publish a verdict of passed, failed or unresolved for every research gate. Finishing the software does not require a positive research result.

### Deliverable for each run

Store a manifest, per-seed scores and a small set of synthetic traces under `experiments/relations/<run-id>/`. Include revision, image digest, schema versions, operator list, budgets, split fingerprints, seed schedule, stop reasons, exclusions, costs, and one success and one failure when available. Keep raw private streams outside Git.

**The first milestone is complete when an independent reviewer can follow an unfamiliar input through the graph, identify the relationship KEV used, remove it, and measure what changes.** The long-term question is whether accumulating those relationships makes each new capability cheaper to acquire.

Related reading · [KEV vision](../../../docs/kev-idea.md) · [General intelligence directive](../../../docs/general-intelligence-directive.md) · [Reward transfer](../../../docs/reward-transfer.md) · [Room and memory trials](../../../docs/integrated-challenge.md)

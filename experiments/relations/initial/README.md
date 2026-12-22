# Initial arithmetic prototype

Run `python -m examples.relation_trials` in the restricted offline container.
Twenty seeds each generate 100 training pairs and 100 frozen out-of-range pairs
for each of addition and ordered subtraction. The evaluator supplies the two
operand roles and target. The learner chooses between two registered operations
and scores them against the previous target. The first prediction is made
before each update. Results are development measurements, not the locked
directive evaluation. Both conditions scored 2000/2000 held-out. Persistence
scored 59/2000 for addition and 0/2000 for subtraction.

The target channel, operands, available candidate operations, exact matching,
and promotion threshold are supplied. This prototype does not discover
arbitrary relationships, retain a graph, handle delayed feedback, integrate
with the live worker, or implement the remaining directive milestones.

## Composition and delayed feedback

Run `python -m examples.relation_composition` in the same container. After
100 addition examples per seed the selected operation becomes a named graph
definition. A manually specified subtraction uses its output to compute
remaining capacity on 100 new examples per seed. Across 20 seeds the graph
scored 2,000/2,000. Masking the learned parent caused 2,000/2,000
abstentions. Restoring it is automatic when the mask is removed.

The selected parent participates in a later computation. The second definition,
bindings, target and two possible initial operations are supplied. This is a
mechanism test and does not establish autonomous composition or transfer
advantage over a simpler baseline.

`DelayedDiscovery` additionally stores each candidate forecast and its
baseline before feedback arrives. Unit tests exercise out-of-order feedback
and duplicate receipts. The graph and discovery receipts have fixed capacity
and reject new entries rather than forget old receipt IDs. Neither implementation
yet persists to SQLite. Promotion uses a fixed threshold without a separate
confirmation window. Those directive requirements remain open.

## Prospective confirmation and restart

`python -m examples.relation_confirmation` exercises a separate SQLite-backed
session. A candidate is nominated after eight comparable forecasts. A new
generation begins. Only forecasts issued in that generation can count toward
its 32-example confirmation window. The current check requires at most 10%
exact prediction errors and a 5 percentage point improvement over persistence.
The target arrives after the public prediction. Stale forecasts still resolve
and update the latest observed baseline but do not count toward the new phase.

The [development data](confirmation.json) uses seeds 200–219. In the stable
condition all 20 runs promoted addition and scored 2,000/2,000 on frozen
out-of-range sums. In the adversarial condition the evaluator changes from sum
to subtraction during each confirmation window and returns to sum during
nomination. All 20 initial confirmations were rejected. No run had a promoted
model at the end of the 100-event budget. The same totals held on
[replication seeds 220–239](confirmation-replication.json). This is a
development test, and each session receives explicit operand roles and the
target.

We added the 10% error requirement after observing that four of the first 20
adversarial runs promoted addition under a relative-gain-only rule. The
replication seeds were run after that change. This remains a fixed engineering
threshold, and 32 separate events need not have distinct operand tuples.
The session compares only the persistence reference and does not yet implement
all diversity, scope, coverage and promotion requirements in the specification.

The session checkpoints pending forecasts, confirmation state and receipts in
SQLite. The separate `GraphStore` checkpoints definitions, pending forecasts,
and feedback receipts with revision checks. Tests close and reopen both stores,
retry feedback and reject a stale graph checkpoint. These paths assume one
serialized writer. They are not connected into one transactional graph/session
or the live API. Graph checkpoints and session updates are separate operations.
Receipts default to 4,096 per session and new forecasts are rejected at that
limit. The single-process tests do not establish concurrent-writer safety.

## Learning operand bindings and downstream expressions

The binding experiment gives the search six anonymous scalar ports. It tries
absolute value, addition and ordered subtraction on the available inputs and
previously promoted models. A unique lowest-error candidate after at least
eight examples enters a private 32-example confirmation window. Promotion
requires at most three exact errors and at least two fewer errors than the
last observed target. The experimenter supplies feedback for each target stage.

On seeds 240–259, both source and downstream definitions scored 2,000/2,000
on new operand ranges. Masking the first definition caused every downstream
prediction to abstain. No model was promoted for random targets. The downstream
operation and its parent were selected from candidates. The task was designed
so an earlier subtotal was reusable. This measures execution and selection,
not an advantage over other symbolic search algorithms.

The separate five-port experiment generates a hidden sum relation plus
distractors without labeling any target. It initially duplicates an operand
on another port. The learner searches the supplied additive equation family,
waits for ambiguity to clear and privately confirms on 32 later masked
readings spanning all three roles. On seeds 260–279 it recovered 20/20
equations and reconstructed 800/800 values per role on a new range.
Independent random streams produced zero promotions in 20 runs. All values
are exact scalar readings of the same unit. The inverse arithmetic is supplied.
These discovery paths currently run offline in memory.

Reproduce in the restricted container with `python -m examples.relation_binding`
and `python -m examples.unlabeled_equations`. See [bindings](bindings.json)
and [unlabeled equations](unlabeled.json) for per-seed results.

## Continuous arithmetic transfer

Run `python -m examples.continual_relations` in the restricted container.
Seeds 280–299 each use six randomly named scalar ports. A single in-memory
graph receives five 96-label blocks, each followed by 64 frozen extrapolation
probes. Only the evaluator sees boundaries. Three misses in five observations
suspend the active definition. Five consistent recent observations may recall
a unique earlier definition. Otherwise the existing expression search tests
new expressions using raw inputs and all retained definitions. These thresholds,
the operator library and the fixed input layout are supplied.

| During learning, correct out of 1,920 | Continuing | Fresh per block |
|---|---:|---:|
| Sum | 1,120 | 1,120 |
| Capacity minus sum | 1,060 | 0 |
| Difference using unrelated fields | 1,060 | 1,120 |
| Difference using the original fields | 1,060 | 1,120 |
| Return to original sum | 1,760 | 1,120 |

Continuing scored 1,280/1,280 frozen per block. Fresh matched that for all
but the compound block. The fresh search is shallower, so an additional
fresh exact-fit control searches signed sums of three distinct ports under
clean feedback. It scored 1,120 during compound learning and 1,280 frozen.
Its 6,037 candidate evaluations each represent a three-term expression.
The continuing learner used 22,513 primitive registrations' evaluation calls
in that block including inference, monitoring and shadow search, plus 14,240
in its source block. These work units differ and exclude Python/graph overhead.

The advantage supported here is rapid recall of the same mapping and the
ability to assemble a deeper expression from prior experience. The compound
control learned from scratch with fewer mistakes. Returning to the original
sum took a median of 16 observations through the first eight consecutive
correct forecasts, versus 48 from scratch. This test uses a clean scalar
stream, exact feedback and identical sensor semantics throughout. The new
controller is offline, with one outstanding forecast and a bounded search
space. [Per-seed results](continual.json)

## Choosing how much recent evidence to trust

The optional EvidenceRelations controller compares forecasts from all retained
definitions. A correct forecast contributes −1, an error +1, and abstention 0
to the internal ranking. Each history length recommends the rule with the
lowest cumulative loss, admitting a tie with abstention via a one-observation
prior for confirmed models. Unavailable past predictions contribute zero.
Lengths double from one up to the configured memory limit (default 64).
Choose the history length with the lowest running loss on feedback received
after its recommendation. A confirmed new rule receives first use. A private
search continues through tentative recalls and duplicate definitions with
identical operations and arguments are collapsed. The old controller remains
available. Search confirmation and the loss function are supplied.

The evaluator cycles through three arithmetic functions across six blocks per
seed. It gives the same observations and feedback to both learners. A noisy
block has one 3–8 event burst labeled by a different function. Report accuracy
against the clean target, with abstentions scored as misses. Each block has
96 learning examples followed by 32 frozen examples.

| Fresh seeds 340–359 | First 16 per block / 1,920 | Remaining 80 / 9,600 | Frozen / 3,840 |
|---|---:|---:|---:|
| Clean, original | 480 | 8,040 | 3,840 |
| Clean, evidence | 898 | 8,121 | 3,840 |
| Noisy, original | 480 | 7,138 | 3,840 |
| Noisy, evidence | 839 | 7,055 | 3,648 |

During development (320–339), canceling private searches on recall hurt even
clean frozen scores (3,616/3,840). Continuing those searches recovered perfect
clean frozen scores on both cohorts. In noise the revised controller favored
the shortest history throughout both runs. Its noisy-distribution performance
shows that predicting observed feedback can reward sensitivity to corrupted
labels. It also evaluates more definitions per observation. These are fixed
schemas and exact scalar feedback in offline tests.

Run `python -m examples.evidence_relations` inside the restricted container
for [development data](evidence.json). The [replication](evidence-replication.json)
uses the same run function on seeds 340–359.

## Forecasting with a tentative relationship

The optional ProvisionalRelations controller can use a unique search leader
to answer while recall abstains. It keeps the candidate outside the reusable
graph until 32 further labeled predictions have been scored. Promotion requires
both correct minus incorrect forecasts and the reduction in mistakes versus
repeating the previous label to exceed ceil(log2(number of candidates)).
This margin is a heuristic. The operations, search budget and validation window
are supplied. The learner gets no phase IDs, boundary markers or corruption flags.

On seeds 360–379, with corruption in the middle of training, the following
counts use the clean arithmetic answer as ground truth. All correct frozen
forecasts in this table came from confirmed rules.

| Feedback | Controller | First 16 / 1,920 | Next 80 / 9,600 | Frozen / 3,840 |
|---|---|---:|---:|---:|
| Clean | Evidence | 900 | 8,121 | 3,840 |
| Clean | Provisional | 1,333 | 9,583 | 3,840 |
| Mid-block corruption | Evidence | 854 | 7,128 | 3,680 |
| Mid-block corruption | Provisional | 1,297 | 8,898 | 3,840 |

A stress test on seeds 380–399 put the same 3–8 corrupted labels immediately
before each freeze. Frozen scores fell to 6/3,840 for the original controller
and 38/3,840 for both evidence and provisional recall. Incorrect feedback
consistently follows another available arithmetic function, so it looks like
a genuine switch until further evidence arrives. Confirmation protects graph
admission. It does not protect selection among already confirmed rules.
Frozen prediction supplies no new feedback to correct that choice. This
experiment changes tentative prediction and confirmation together, so it
cannot attribute the gains to either change alone.

Run inside the restricted container with
`python -m examples.evidence_relations --first-seed 360 --seeds 20 --provisional`.
For the stress test use `--first-seed 380` and add `--late-burst`.
The per-seed files include the original controller, the evidence controller,
and the new controller. [Middle bursts](provisional-mid.json) and
[end bursts](provisional-late.json).

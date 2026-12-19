# Pattern Lab · Runtime and storage

[Learning design](live-learning.md) · [Experiment plan](experiments.md)

This is the proposed implementation contract. The first release targets a single machine, one serialized learner, FastAPI, SQLite and a browser. The learner's model is a versioned graph of reusable definitions and trained weights. The graph can be much larger than the portion running for any one input.

## Where the branch stands

| Current path | What it does today | Migration |
|---|---|---|
| [models.py](../pattern_lab/models.py) | Six hand-written whole-grid tests. The corner test can also fire on an ordinary horizontal segment. | Keep as a comparison adapter. Introduce located pixel and byte instances. |
| [core.py](../pattern_lab/core.py) | Counts sequences in a single call. Each detector ID appears at most once per image, so no repeated subsequence can reach the default support of three. | Replace the discovery path with persistent proposal statistics and matching over occurrences. |
| [associations.py](../pattern_lab/associations.py) | Scores co-occurrence of image features and words in explicitly paired examples. | Keep the current method as a baseline. Generalize to relations, comparable opportunities, lags and absence. |
| [dialogue.py](../pattern_lab/dialogue.py) | Retrieves previous successors to an exact normalized message. | Evaluate against a prefix predictor and a learned decoder. |
| [live.py](../pattern_lab/live.py) | Waits for an observation, ranks candidates with fixed thresholds, then learns. REST and WebSocket are treated as two source histories. | Schedule observations and deadlines, isolate sessions, and record forecasts before updates. |
| [api.py](../pattern_lab/api.py) | The older image route and live queue are separate. Status counts older inputs and rules. Slow WebSocket sends can delay the worker. | Use one journal, a durable work cursor and independent output delivery. |
| [panel.html](../pattern_lab/panel.html) | Combines polling and WebSocket delivery using the largest observed ID. A later live message can skip earlier journal entries. | Advance the replay cursor only through an ordered catch-up response. |
| [store.py](../pattern_lab/store.py) | SQLite tables are created in several modules, with separate commits. | Introduce versioned migrations, a single writer and atomic checkpoints. |

Keep existing records in a legacy namespace. Import once using the original event ID if a run needs them. Legacy observations lack trustworthy speaker and session identity. Exclude ambiguous transitions from timing supervision. Preserve the raw history for comparison.

## Input contract

The body below illustrates a future request to `POST /api/live` or `/ws`. The server supplies the authenticated principal, assigns a journal position and records receipt time. In this example the visual channel and a speaker are part of the same room.

```json
{
  "session_id": "room-7",
  "episode_id": "example-34",
  "stream_id": "camera-1",
  "event_id": "frame-201",
  "sequence": 201,
  "event_time_ms": 48320,
  "kind": "image",
  "image": ".#..\n.#..\n.##."
}
```

```json
{
  "session_id": "room-7",
  "episode_id": "example-34",
  "stream_id": "mic-2",
  "event_id": "turn-52",
  "sequence": 52,
  "event_time_ms": 48640,
  "actor_id": "speaker-b",
  "kind": "text",
  "text": "mip"
}
```

- **Session** scopes ephemeral context. **Episode** optionally groups related evidence. **Stream** identifies a producer. **Actor** identifies a participant. The transport is metadata. A device or speaker can change transports.
- Use event time relative to a shared session clock, with uncertainty recorded at sync. Use monotonic server time for work deadlines. When clocks cannot be aligned, use arrival order and disable fine delay learning across those sources.
- Deduplicate by session, stream and event ID. Return the original receipt on retry. Reject conflicting payloads for the same key. The learner chooses neighborhoods only within permitted context.
- Allow legacy `{image}`, `{text}` and `{image,text}` inputs in an isolated default context. Require a stable session for cross-request links. Split paired observations into co-timed components, with a visibility mask per prediction task.
- Registered external producers may send bounded activation data. Validate identity, schema, lengths, finite values, coordinate frames and revisions. The gateway sets origin. External clients cannot claim internal or feedback privileges.

### Internal records

```text
Activation
  instance_id, definition_id, revision, session_id, episode_id
  observation_ids, producer_id, coordinate_frame, extent, time_interval
  value_or_code, raw_strength, child_bindings, provenance

Definition
  id, revision, input_roles, constraints, parameter_ref, output_schema
  dependencies, creation_epoch, status, cost, support, utility, evidence_refs

Forecast
  id, state_version, origin_offset, visible_inputs, target_channel
  target_window, distribution_ref, alternatives, resolved_at, outcome, loss

Decision
  id, session_id, model_version, context_version, due_at
  candidates, expected_outcomes, selected_action, supporting_instances
  delivery_id, completion_state, feedback_refs
```

A score of 0.9 from one sensor need not mean the same thing as 0.9 from another. Store the producer's reported strength with its units. Fit a calibration on future outcomes before combining probabilities. Represent uncertain, absent and unobserved explicitly. Keep model definitions immutable by revision and version fast parameter updates by journal offset.

## Process boundaries

```mermaid
flowchart LR
    UI[Panel and producers] --> API[Local authenticated gateway]
    API --> J[(SQLite journal and outbox)]
    J --> B[Scheduler and storage broker]
    B -->|Bounded observations| W[Isolated learner]
    W -->|State deltas and proposals| B
    B --> J
    J --> R[Replay and delivery]
    R --> UI
    B -->|Snapshot| X[Isolated evaluation]
    X -->|Measured changes| B
```

The gateway and broker can share one trusted process initially. Run the learner with no outbound network, mounted secrets, host directories, Docker socket or general database access. Give it only a bounded local IPC channel. The broker checks revisions, dependency depth, evidence references, resource limits and permitted output types. It alone commits state. Evaluation has a separate copy, no delivery capability and an independent quota.

Keep the original non-root user, capability drops, no-new-privileges setting, read-only root, bounded temporary space and resource limits. Treat the existing shared web and worker container as a prototype. For untrusted executables or model loaders, require a dedicated disposable VM or stronger isolated runtime, with startup denied if the configured isolation is missing. The initial format accepts declarative records and bounded numeric tensors only. The first available action channel is text in the local panel. Model output is data throughout.

Bind the gateway to loopback on the host, authenticate HTTP and WebSocket clients, and restrict browser origins. A separate gateway can publish the local port while the learner has no network. Check reachability from the host when deploying. Never rely on a fixed container address.

## Scheduling, recovery and delivery

1. Validate and durably append the observation before acknowledging it with HTTP 202 or a socket receipt. When the backlog exceeds its quota, reject before admission with a retry hint. Reserve capacity for controls.
2. Order eligible items by session time with a small configurable reorder allowance. Use a watermark based on advancing clock time so an idle stream cannot hold the queue forever. Break ties deterministically. Log gaps and late arrivals. Save late data for offline analysis without changing what a past forecast could see.
3. Feed a bounded slice of observations, deadlines and feedback to the learner. Serialize mutations in one writer. Keep an in-memory heap of due decisions, indexed by session and context revision. A newer input invalidates older drafts. On ties process new evidence before delivering a due reply.
4. Commit resolved scores, graph and weight deltas, new forecasts, pending timers, journal progress and outgoing actions in one transaction. A unique processing key prevents twice-applied updates. Publish only committed revisions. Discard uncommitted in-memory state on failure and recover from the last checkpoint plus deltas.
5. Drain an outbox independently. Use stable delivery IDs with at-least-once transport and client deduplication. A stalled socket can disconnect and catch up without stalling learning. Suppress expired speech on recovery. Preserve a record of why delivery was skipped.

Stop closes admission and cancels unsent speech, then finishes or checkpoints accepted work. Restart clears transient conversation bindings, advances a session generation and reloads committed learning. A separate explicit reset starts a new model namespace. No control silently erases learned knowledge. A deterministic replay records the chosen ordering, clock ticks, model and adapter versions, configuration, sampled candidates and random seed.

## Memory and scale

Use separate lifetimes within one store before introducing another database.

| Lifetime | Content | Lookup |
|---|---|---|
| Working, per session | Recent activations, spatial bins, unfinished bindings, deadlines, drafts | Ring buffers, maps and a time heap |
| Recent learning | Decaying evidence, candidate costs, negatives, comparisons against a baseline | Bounded tables by relation and context |
| Durable knowledge | Definitions, weights, dependencies, archived models, independent support, feature indexes | Versioned SQLite tables and memory-resident active indexes |
| Episodic evidence | Selected source windows, contradictory cases, replay samples and raw inputs under a retention policy | Journal offsets and immutable segments |
| Accountability | Predictions, decisions, scores, delivery results and feedback | Indexed by session, output, model revision and time |

### Storage keys

| Table group | Essential key or index |
|---|---|
| `observations`, `journal` | Unique producer event key, append offset, index on session and event time |
| `activations`, `bindings` | Instance ID, postings by definition and session and time, child-to-parent reverse index |
| `definitions`, `dependencies` | ID and revision, unique canonical specification, indexes in both dependency directions |
| `relation_stats`, `proposals` | Context, relation, ordered participants and parameter bucket |
| `forecasts`, `deadlines` | Resolution state and due time, session and origin offset |
| `decisions`, `outbox`, `feedback` | Decision ID, unique delivery ID, feedback event ID |
| `checkpoints`, `updates` | Namespace, graph epoch and last applied offset |

Persist all decisions and promotion evidence within the configured retention period. Keep full activation traces for selected episodes and recent windows. Compact ordinary raw streams into segments, with provenance references and expiry markers. At 1,000 activations per second, even 64 bytes per activation costs about 5.53 GB per day before indexes or raw inputs. Permanent per-pixel JSON logging would dominate the lab. When a trace expires, mark the evidence unavailable. Retain enough sampled traces to audit every active revision. A fresh retention policy applies to new runs. Leave the existing database intact.

### Matching known patterns

| Question | Starting method |
|---|---|
| Which new rules could this firing advance? | Inverted index from required child to rules plus a bounded index of partial matches waiting for the next child |
| Which exact ordered sequences just ended? | Incremental trie with failure links for many stable sequences, a smaller delta index for recent additions, and state carried across packet boundaries |
| What is near this region? | Grid buckets by frame and scale followed by exact geometry checks |
| Did two events occur within a learned delay? | Time-ordered postings, bounded interval joins and expiration of pending matches |
| Where did a specific model fire historically? | Indexed postings by model revision and session, then intersect offsets or verify nearby evidence |
| How do we find a new sequence retrospectively? | Scan recorded token segments in order with carried state, resetting at genuine boundaries. For sparse queries anchor on the rarest required part first. |

Use integer symbol IDs and explicit relation constraints. Regex remains an optional baseline on unambiguous serialized sequences. Benchmark the alternatives with identical match semantics and report index build, updates, memory, match count and latency separately. Many overlapping results can dominate any scan.

### Making a large graph affordable

Keep one canonical definition per equivalent structure and share the children. Preserve order for ordered relations. Sort children only for symmetric relations with equivalent roles. A chain of 20 doubling definitions can describe a span of 1,048,576 identical primitive occurrences. It still takes evidence to recognize that span, and it is a poor measure of intelligence.

For 10,000 simultaneous firings, considering every unordered pair would inspect 49,995,000 possibilities. Sampling 16 neighbors per firing visits at most 160,000 directed proposals before deduplication. This bound applies to the proposal stage only. It trades recall for work. Run small exhaustive comparisons to estimate what sampling misses.

Set explicit ceilings for each kind of work. Initial values below are engineering hypotheses for a small lab, subject to measurement.

| Control | First profiling value | At the limit |
|---|---:|---|
| Working history | 4,096 recent instances per session and a separate current frame | Evict resolved entries, keep compact summaries for long dependencies |
| Discovery neighborhood | 16 candidates per new instance | Reserve some random exploration and count missed opportunities |
| Partial bindings | 8,192 per active session | Expire low-value or late alternatives and report truncation |
| New composition | 8 levels and 4 children per definition | Queue deeper proposals for offline evaluation |
| Shadow evaluation | 128 concurrent definitions globally | Prioritize estimated benefit and sample the remainder |
| Foreground slice | 10 ms before yielding | Resume later, prioritize due decisions and mark incomplete observations |
| Draft response | 256 bytes or one short turn | Stop at a valid boundary or abstain |

Enforce global memory and session ceilings before per-session allowances. Charge activations created by parents against the same budget as primitive firings. Mark incomplete work as censored so pruning does not train false negatives. Store an aggregate of evictions and truncations per session. Rebuild stable indexes in the background and swap immutable revisions at a committed boundary.

When the hot graph outgrows RAM, page in subgraphs selected by the active context. Partition historical segments by session and time first. Add parallel read-only match workers with a deterministic merge only after profiling one writer. Moving to multiple writers requires explicit ownership of model revisions and evidence counts.

## API and panel

| Proposed interface | Behavior |
|---|---|
| `POST /api/live`, `/ws` | Same input schema, acknowledgment and session semantics. An acknowledgment carries a receipt, never a model reply. |
| `GET /api/live/events?session_id=…&after=…` | Ordered authorized events plus a server-issued next cursor and an explicit retention gap when needed |
| `POST /api/feedback` | Decision ID, feedback ID, actor, outcome and optional correction. Reject stale or repeated updates. |
| `GET /api/models/{id}` | Definition revisions, parts, parents, utility, negatives, supporting episodes and active status |
| `GET /api/decisions/{id}` | Inputs available at decision time, model version, alternatives, scores, selected action and delivery |
| `GET /api/status` | Actual live backlog, processed inputs, forecast quality, active and shadow models, timers, drops and memory |
| `POST /api/start`, `/api/stop`, `/api/restart` | Idempotent controls with a serialized lifecycle and visible processing state |

The panel should show a live timeline of observations, recognized structures and actual outputs. Select any output to see which evidence supported it, which alternatives competed and whether it was corrected. A separate graph view expands one dependency path at a time. Show the current queue delay and the last confirmed cursor. Advance it through ordered replay, never by the maximum WebSocket ID seen. Include a pause-display control that leaves the learner running.

Keep legacy image and paired endpoints as adapters or isolated diagnostics during migration. Label prediction-only queries read-only. A diagnostic run must not mutate the live graph, advance an actor's conversation or emit a second reply. Retire duplicate writable paths once parity is verified.

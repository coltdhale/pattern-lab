# Pattern Lab

The [single-resident architecture](docs/brain-architecture.md) continues Main KEV with an observation-only garden. It implements the [specialist learning directive](docs/motivated-learning-directive.md). The [specialist review](docs/specialist-review.md) describes the earlier paired runs. The new code leaves those lifetimes in place until an operator explicitly migrates them.

The [earlier body and recall directive](docs/body-and-recall-directive.md), [first fresh start](docs/fresh-start.md) and [matched delivery study](experiments/return-study/README.md) document previous experiments. In the [observatory](http://127.0.0.1:8014/returns/), choose **Delivery tests** to compare those recorded runs.

[KEV’s persistent childhood](docs/persistent-childhood.md) lays out the next eight phases. The [implementation log](docs/childhood-implementation.md) covers recovery points, independent learners, the downloaded Library, voluntary deliveries, and a repeatable 300-choice trial. The [observatory guide](docs/observatory.md) explains how to watch the resident.

[The full KEV idea](docs/kev-idea.md) traces the project from digit patterns to a network that grows through experience, explains what makes the design distinctive, and separates demonstrated abilities from the long-term vision.

[Abstract relationship discovery · Specification v1](.agents/specs/abstract-relationship-discovery/spec-v1.md) describes how KEV could discover equations such as `A + B = C`, reuse them inside later models and test whether they help it solve unfamiliar tasks.

The [general intelligence research directive](docs/general-intelligence-directive.md) sets the next experiments and criteria for transfer across tasks.
Pattern Lab explores how small detectors can learn useful relationships from a live stream. The current prototype learns image–word associations, retrieves repeated text continuations and composes new replies from demonstrated relationships. The live worker and the early composite experiment are still separate.

**Background.** The [KEV development directive](docs/development-directive.md) gives the implementation order, experiments and acceptance criteria for transfer, shared decisions, memory and DREAM, communication, a continuous world and learning across tasks.

The [execution report](docs/execution.md) includes the grounded learning panel, feedback API, memory experiments and reproducible transfer results.

The [reward transfer and generation trials](docs/reward-transfer.md) test how many experiences a new task requires, when prior learning interferes, and whether KEV can generate a new image for a cue.

## Watch one KEV learn continuously

The [live observatory](docs/observatory.md) shows KEV exploring a persistent four-room playground. He can move objects, trade with two simulated residents, speak, review memories and choose optional exercises. Tap a tile to inspect the world. Open [the read-only viewer](http://127.0.0.1:8014/) on the host after setup. Click **Network size** to see exactly what the dots count. The resident has its own memory and no network interface beyond loopback. It runs separately from the experimental API below.

## Teach KEV from saved texts

Run `docker compose run --rm --build classroom` to teach the [first](examples/lessons/english-01.txt) and [second](examples/lessons/english-02.txt) English books. The offline worker saves a separate SQLite learner, logs its decisions, and skips previously learned passages on restart. [Teaching KEV](docs/teaching-kev.md) covers adding passages, replaying the saved comparisons, the hard simulations and the measured limits.

## Proposed architecture

1. [How the model learns, composes and speaks](docs/live-learning.md) follows a pattern from its first occurrence to a reusable detector.
2. [Runtime and storage](docs/runtime.md) covers session boundaries, deadlines, memory limits, sandboxing and migration from this branch.
3. [Experiments and build order](docs/experiments.md) defines the evidence needed to demonstrate transfer, timing and retention.

## Layout

- `pattern_lab/`: API, detector chain, activation-sequence learner, SQLite store, and web panel.
- `labs/online_pattern_tools.py`: supplied digit-by-digit simulator, runnable standalone.
- `labs/live_pattern_lab.py`: available excerpt of the first lab. The prompt ended in the middle of `observe_and_learn`; the missing source is explicitly called out rather than guessed.
- `data/`: local SQLite database (created on first run; ignored by Git).

## Run the isolated container

```sh
docker compose up --build
```

Compose requests a loopback binding at http://127.0.0.1:8000. The internal Docker network can prevent that mapping on some hosts. The container drops Linux capabilities, sets `no-new-privileges`, uses a read-only root filesystem and a dedicated data volume, and applies PID, memory and CPU limits. The prototype runs the API and learner in the same container.

Start the lab in the panel or use `POST /api/start`. Submit JSON such as `{"text":"hello"}` to `POST /api/live` or the `/ws` WebSocket. View the live journal at `/api/live/events` and API documentation at `/docs`. The older `/api/history` and the input and pattern totals in `/api/status` refer to the separate image experiment.

## Standalone simulator

```sh
python labs/online_pattern_tools.py --digits 5000 --seconds 15 --damage-mode restore
```

Outputs go to `online_pattern_results/`. Pattern frequencies are exploratory signals.

## Live actions and delayed feedback

Supply optional `goal` and `actions` fields on a live observation to let KEV choose an action label. Rate the immediate effect of a decision from −1 to +1 in the panel or via `POST /api/live/feedback`. Use `reset_context: true` on the first observation of a new episode. KEV can revise skill credit after late ratings, reuse a route in a similar situation and combine learned arithmetic expressions into sensor forecasts. The [live decision guide](docs/live-pathway-learning.md#outcome-driven-decisions-in-the-live-model) describes decision IDs, episode boundaries, planning, skill reuse and the role of reward in learning.

## Model-ID pattern learning

The older `/api/input` route takes a rectangular image grid where `#` (or `1`) is an active pixel and `.` (or `0`) is empty. The primitive detectors have stable IDs (`M0001` dot, `M0002` horizontal line, `M0003` vertical line, diagonal and corner detectors). Use `GET /api/models` to inspect them.

Example for the image route

```sh
curl -X POST http://127.0.0.1:8000/api/start
curl -X POST http://127.0.0.1:8000/api/input -H 'content-type: application/json' \
  -d '{"image":".###.\n.#.#.\n.#.#."}'
```

Each hand-written detector reports at most one activation per image. The composite learner currently counts repeats only inside that one call, so it cannot reach its default threshold of three on this detector list.

## Cross-modal association experiment

This first experiment associates whole-image primitive activations with word tokens from paired examples. Start the service, then submit several varied paired examples using `POST /api/associations/train` with JSON such as `{"image":"#..\n...\n...","text":"dot"}`. Use `POST /api/associations/predict` with `{"image":"..#\n...\n..."}` to retrieve ranked words and their supporting counts. Prediction is read-only; training counts each feature and word once per pair. At least two co-occurrences are required and positive log lift discounts words and features common across examples. Scores are heuristics, not probabilities. The association counts and training pairs persist in SQLite across process restarts; the existing restart control resets the separate experimental composite learner, not these counts.

Run `python -m examples.shape_words` for a tiny synthetic held-out demonstration, and `python -m unittest discover -s tests -v` for focused checks. These examples measure only a very narrow dot-versus-line task; the detectors are hand-written, report whole-image regions, and do not learn spatial relationships or trained neural representations. Composite discovery and cross-modal associations are separate experiments; the existing composite learner is not yet a working hierarchy. The endpoints are intended for trusted local use within the existing container constraints.

## Continuous input and independent output

Start the lab, then submit observations through `POST /api/live` or the `/ws` WebSocket. Each JSON object can contain an `image`, `text`, or both. An image and text sent together are treated as a paired observation. Inputs enter a bounded queue; the worker evaluates the image against prior associations, may emit an output, then learns from the current pair. Output is independent of the submission response and arrives on `/ws`; `GET /api/live/events?after=0` provides a persistent event log for reconnecting clients. The panel shows this stream.

The current policy requires a score of at least 0.25, a lead of 0.1 over the next candidate and a three-second cooldown per output string. These are adjustable heuristics. Stop drops queued observations from memory. The event log retains them without replaying them automatically. Associations persist across stop and restart.

Text-only observations from the same transport form transitions. A repeated message can retrieve an observed continuation after normalization. All REST submissions share one source, so interleaved conversations can mix. Image and text must arrive together to train a cross-modal association. The worker decides on each incoming observation, records the reason for emitting or waiting, and then learns. It waits for new input while idle.

## Experimental hierarchical prediction

The standalone [hierarchy](pattern_lab/hierarchy.py) predicts binary outcomes from unordered sets of primitive IDs. It shares 128 slots between trials and active models. It is separate from the live API.

For this learner, `(A + B) + C` and `A + (B + C)` both require the same three signals. One record stores their evidence and keeps its original dependency tree. Reversing or repeating an ID adds no evidence within an observation. Parts that share a primitive cannot be combined. This equivalence applies only to presence within one observation. Ordered sequences and spatial arrangements need different keys. Input IDs may be strings or integers. The learner reserves `C` followed by digits for its own models.

The default retention policy works as follows.

- Look for pairs that occurred together in a recent observation. Keep up to 16 recent samples of at most 256 IDs each. Try at most 128 pairs per step and admit up to eight new trials. Large inputs use seeded sampling, so rare combinations can be missed. Score every matching resident even if it was absent from the sample.
- Score a trial's prediction against the current model before updating either with the answer. Require at least 40 scored matches and four bits of accumulated gain. Check for continued improvement on the next 20 matches. One winner can become a detector per observation. Competing trials must confirm against the updated predictor.
- Reassess active models against simpler matching subsets. The gain score halves every 320 observations. Under pressure, replace the weakest eligible records with at most two bits of remaining gain, giving new trials 16 observations to establish themselves. Remove mature records with more than four bits of net loss or records unused for 1,280 observations. Keep dependencies until their last user is removed. Removed records must be learned again.

The constructor exposes `limit`, `minimum`, `gain`, `stale_after`, `proposal_budget` and `seed`. The record limit counts active and tentative patterns together. It does not measure bytes. The `stats` counter tracks peak occupancy, promotions, retirements, replacements, sampling and skipped proposals.

To reproduce the experiments and tests in a disposable container, run these commands from the project root.

```sh
docker build -t kev-hierarchy:review .
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges:true --pids-limit 64 --memory 512m --cpus 1 kev-hierarchy:review python -m examples.hierarchy_experiment
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges:true --pids-limit 64 --memory 512m --cpus 1 kev-hierarchy:review python -m unittest discover -s tests -v
```

The [experiment](examples/hierarchy_experiment.py) freezes learning for each evaluation. The structured and independent trials use 4,000 training observations and 2,000 probes per seed. The pressure trial fills every slot with pairs seen twice, introduces a new predictive relation with a different distraction on every input, then reverses the correct answers. Each phase uses 2,000 learning observations and 2,000 probes.

| Synthetic trial, seeds 0–4 | Peak slots | Active at evaluation | Mean loss in bits per probe |
|---|---:|---:|---:|
| Three binary signals, original learner | 128 | 128 | 0.003042 |
| Same signals, revised learner | 20 | 10–11 | 0.001629 |
| Independent random answers, revised learner | 12 | 0 | 1.000165 |
| Prefilled table, new relation | 128 | 4 | 0.002890 |
| Same table, answers reversed | 128 | 4 | 0.003025 |

Lower loss is better. The original structured runs had just 20 distinct primitive sets behind 128 active definitions. With composites disabled, the corrected structured mean loss is 0.551065 bits per probe. The previous evaluation accidentally used the enabled prediction on negative outcomes in the disabled comparison. These trials measure small synthetic tasks. The wide-input test in [test_hierarchy.py](tests/test_hierarchy.py) also exercises sampling and competing candidates with 1,000 simultaneous signals.

## Live hierarchy experiment

The live endpoint also accepts `{"symbols":["sensor-a","sensor-b"],"outcome":1}`. Each observation requires a binary outcome and at most 256 model IDs. The worker emits a `pattern_prediction` event containing its prediction from before learning, the active model IDs, and current counts. The hierarchy uses a 1,024-record limit and remains in memory only, so restarting the server loses it. It is a supervised experiment, separate from image and text interpretation, and does not create sentence output. `python -m examples.rich_experiment` exercises noisy six-bit inputs, four distractor channels, and a change in the target, plus an independent random control. Run it in the restricted container using the command pattern above.

In one run of `examples.rich_experiment`, three seeds achieved frozen losses of 0.1712–0.1985 bits per event before the relationship changed and 0.2174–0.2485 afterward. The corresponding disabled-model losses were 0.3912–0.4629 and 0.9861–0.9908. The independent random controls remained near one bit with no promoted patterns. Each run used 6,000 training examples and 1,000 evaluation examples per phase. The structured runs hit the 1,024-record limit in the second phase and replaced roughly 120,000–130,000 candidates. These results reveal substantial churn and are not evidence of language or vision learning.

## Ollama text stream

The Compose configuration routes text-only live observations through the fixed-purpose `ollama-gateway` service to the Ollama host configured by `PATTERN_LAB_OLLAMA_HOST` and `PATTERN_LAB_OLLAMA_PORT` in a local, ignored `.env` file, using `qwen2.5:0.5b`. The learner container remains on an internal network. The gateway has network access to reach Ollama and only forwards `/api/chat`. Model chunks appear as `model_chunk` events and the completed response appears as `model_output`, with the model name and source observation ID. While a generation is running, additional text observations are learned but receive a `generation_skipped` event instead of another model response. Model requests currently contain only the latest input, so they do not maintain conversation history.

The experimental text learner observes up to the first 512 UTF-8 bytes of each incoming text observation and learns to predict bits of the next byte from the previous byte. `text_learning` events show its cumulative byte and pattern counts. Its eight small hierarchies are in memory and are reset when the service process restarts. Generated Ollama text is logged as model output and is not used as training evidence. Ollama generation uses pretrained, fixed model weights. The byte learner does not yet select or generate the model response, and its learning does not change Ollama's weights.

The gateway's network request uses HTTP over the configured network and the Ollama endpoint itself has no application authentication in this setup. Use the service only on the intended trusted network. The existing panel/API remains intended for local trusted access. Container restrictions reduce exposure but do not provide VM-level isolation.

### Developmental sensory experiment

See [KEV development direction](docs/direction.md) for the architecture and
research milestones. The live worker now records `sensory_learning` events
with located 3×3 patch prototypes, byte prototypes, ordered byte chunks,
normalized scalar sensor activations and simultaneous learned combinations.
The prototype and chunk state is checkpointed in SQLite after each processed
sensory observation. Inspect definitions at `GET /api/development` or use the
developmental memory section of the panel.

Send sensor readings through REST or WebSocket using the same live input
format, for example `{"sensors":[0.1,0.8],"text":"warm"}`. Supply at most 64
finite readings between zero and one. Existing image and text inputs also
participate in this experiment.

The bounded two-target benchmark uses 400 training and 100 frozen evaluation
episodes per seed. It compares the supervised hierarchy with frequency-only,
single-feature, shuffled-cue and disabled-composition controls. Run
`python -m examples.room_experiment` inside the restricted lab container.
The five initial seeds scored 100/100 each with the hierarchy, 50/100 with
frequency, single-feature and disabled-composition controls, and 47–55/100
with shuffled cues. This measures a binary recognition task with explicit
supervised feedback and a supplied previous cue. Movement, autonomous
communication, learned temporal memory and session-scoped replay remain
research milestones.

### Temporal models and developmental memory

The developmental journal reports delayed co-occurrences as
`temporal_matches` on each `sensory_learning` event. Include an optional
`stream` string to associate successive observations from the same experiment
across transports. Up to 32 recent streams retain three prior frames each.
The shared statistics pool combines evidence across streams. A stream label
identifies continuity in a trusted lab and does not provide authentication or
privacy isolation.

The temporal learner discovers exact one-, two- and three-observation lags.
Its association trials compare observations in which both participating
channels were sampled. An intervening sensor-only frame does not count as a
missed visual occurrence. Four later comparable opportunities must confirm a
candidate before it becomes an executable detector. Established detectors
can participate in further timed combinations. Definitions with the same set
of timed leaf occurrences compete for one identity.

The learner samples up to 24 activations for proposals and evaluates existing
detectors against a larger bounded history. Generic and comparable-channel
joint statistics each retain at most 4,096 pairs, and old counts decay every
256 learning observations. Up to 64 unfamiliar pair proposals per observation
enter a separate 512-record probation pool. A pair needs repeated observed
support before competing for a main record. The learner admits at most 12
such pairs per observation and protects the evidence of active definitions
and pending confirmation trials. At capacity, stronger proposals can replace
weaker unpinned records. There are at most 64 pending confirmation trials,
128 active temporal detectors and 128 archived detectors. Stale leaves are
archived after 512 learning observations without a firing. An archived
definition requires fresh confirmation before restoring its original ID.
Definitions used by active dependents are protected, and records referenced by
archived dependents are protected from archive eviction.

The journal includes `temporal_firings`, `temporal_promoted`,
`temporal_retired` and `temporal_restored`. The development endpoint and panel
expose active and archived definitions and their counts. Temporal histories,
trials, definitions and archive records are included in the SQLite checkpoint.
In the live worker the sensory checkpoint and its learning journal event commit
in the same database transaction. The panel catches up from the ordered
journal rather than advancing its cursor from individual notifications.
Earlier checkpoints containing generic association statistics remain readable.
Lag here means observation count, and the public live stream still needs
wall-clock timing and an explicit episode boundary control.

The bounded experiment `python -m examples.temporal_experiment` uses real
single-character cues, binary marks and unrelated sensor readings with delays
of one to three observations. Across five seeds, 180 training episodes per
seed were followed by 120 frozen match/mismatch evaluation episodes. All five
seeds reached 120/120 correct, compared with 60/120 when every temporal detector
was disabled. There were zero cross-stream groundings. The benchmark uses
repeated, known target shapes. It does not measure natural-language understanding
or recognition of unfamiliar shapes.

### Neural micro-model experiment

`python -m examples.micro_model_experiment` trains a 9-input, 4-hidden-unit,
9-output autoencoder on noisy binary patches without class labels. On five
seeds the held-out reconstruction loss fell from approximately 0.70–0.76 to
0.22–0.23. Recognition through frozen hidden activations scored 2,588/3,000
(86.3%) with a nearest-reference evaluator, while the raw-pixel baseline
scored 2,647/3,000 (88.2%). This small network learned to reconstruct patches,
but did not improve that recognition test. It remains a controlled
experiment, and the live graph continues to use its existing patch
prototypes. A further experiment should establish reliable recognition gains
and a stable versioning mechanism for learned sensory representations.

### Interactive simulated room

The room is a bounded environment with two binary marks, an arbitrary
single-character cue, a position reading and a small action vocabulary. The
cue can arrive before the decision or after a wait. The environment keeps the
target and control mapping private and returns only sensory frames and the
reward for an action. In movement mode the agent can move left or right,
wait or touch a target. Choice episodes allow at most three actions and
movement episodes allow at most twelve.

The room uses the same developmental sensory learner as the live text,
image and sensor stream. Its experimental spatial adapter retains the most
recent cue activations for the episode and samples the center patch of each
visible target region. Two action learners are available. The finite action
value learner builds joint contexts from these model IDs and updates them
using SARSA with eligibility traces. The reward hierarchy creates and confirms
composite detectors for terminal choices using observed success or failure.
The latter is used for complete-cue, single-decision trials.

Start the lab and select **Simulated room** in the web panel. Choose a task,
run a training batch or frozen evaluation, and optionally reverse the
controls. The panel displays the latest episode, observations, action values,
selected actions and rewards. The room uses its own persistent experiment
database for each task, separate from the main live learner. Each request is
limited to 1–20 episodes, and Stop or Restart cancels the remaining batch
at the next completed episode boundary.

Programmatic access uses `POST /api/room/run` with a body such as

~~~json
{"mode":"movement","episodes":10,"learn":true,"reverse_controls":false}
~~~

Use `GET /api/room/choice`, `GET /api/room/movement`, or
`GET /api/room/hierarchy` to inspect the saved policy and latest episode.
The available modes are `choice`, `movement` and `hierarchy`.

Run the reproducible benchmarks in the restricted container using
`python -m examples.simulated_environment --mode both` and
`python -m examples.simulated_environment --mode graph`.
Per-seed results and limits are documented in [the experiments notes](docs/experiments.md).

### Opening the panel

Compose publishes the panel through a fixed-destination ingress service at
`http://127.0.0.1:8000`. The learner remains on the internal lab network;
the ingress service relays that one application connection and supports
WebSockets. The published port binds to the host loopback interface. Use an
SSH local port forward to reach it from another computer on your private
network. The room controls are available in the **Simulated room** section.


The temporal admission follow-up is measured by
`python -m examples.temporal_pressure`. This fixed 800-frame benchmark
uses 24 sampled IDs per observation. In the isolated one-CPU configuration,
the original joint updates took 6.829 seconds and the updated version took
2.377 seconds in one sequential comparison. Larger room experiments also
retained their movement and adaptation scores with far fewer tracked-pair
evictions. The [experiment notes](docs/experiments.md) give the complete
comparison and the remaining limits of this approach.

The [arithmetic room series](experiments/arithmetic-room/README.md) tests learned products, quotients, nested expressions and cue-dependent readouts during a switch-and-object navigation task. It includes paired dependency controls, room mechanics and a failure log.

The [continuous workshop](experiments/continuous-workshop/README.md) scores actions and arithmetic outputs from cold start through instruction, hidden-information, memory and control-reversal tasks while learning remains enabled on every step.

### Watch KEV in the room

Open [Room challenges](http://127.0.0.1:8000/arena) on the Docker host. Run one challenge or the full 60-episode suite. Once the run completes, click a score card and pick an episode. Use Play, the arrows or the timeline to inspect every action. The gold outline is visible only to the viewer.

The dedicated arena uses LiveEngine with practice memory in `/data/arena/context.sqlite3`. The previous `learner.sqlite3` and saved reports remain available for comparison. The first practice run uses new memory. Its finite runs operate independently of the main live session. Each decision receives a scene, normalized position, available actions and any cue currently revealed. The evaluator applies the action and supplies immediate feedback. Hidden cues require waiting. Classic navigation uses five positions. Reversal swaps movement controls and Recovery switches them back. Passing requires at least 10 wins in the most recent 12 attempts per challenge.

`POST /api/arena` runs the suite. Add `?challenge=Navigation` to run one room. `GET /api/arena` lists saved reports. Download any run with `GET /api/arena/{id}` or use the panel. Each completed run writes a UTC timestamped JSON file under `/data/arena/` in the persistent Docker volume. Reports include start and end positions, actions, rewards, decision IDs, expected returns and skill IDs. Reports and memory accumulate until removed.

### Layouts and memory

Select the layout in the arena or supply `profile` to `POST /api/arena/live/start`.

| Profile | Track widths | Memory |
|---|---|---|
| `classic` | 5 | Original fixed order, shared practice memory |
| `varied` | 5, 7, 9 | Shuffled trials and action menus, shared practice memory |
| `transfer` | 6, 8, 10 | Separate learning copy for each run |

Varied and transfer runs use the optional integer `seed` to reproduce the layout sequence. Leaving it blank generates a seed and saves it in the report. The widths cycle in shuffled groups of three. Each suite cycle keeps geometry consistent across control changes. The cue vocabulary stays the same. The learner receives visual spacing, normalized position and the current cue when visible. The viewer alone sees the target, action advice and mapping.

Transfer runs save their learning in `/data/arena/{id}-transfer.sqlite3`. They start from the current practice database if one exists, otherwise from empty memory. New experience stays in the copy. Learning continues throughout, so later scores include adaptation within the transfer run. The panel reports the starting condition. Each copy requires additional disk space.

Room feedback marks completed episodes. KEV uses retained signals, observed control effects and prior returns when selecting actions. The panel displays cue retention, exploration and replay. It also breaks down wins by target side and shows how often the most common second action occurred while KEV was between endpoints. That breakdown works with earlier saved traces too.

### Live long runs

The panel now starts a background job via `POST /api/arena/live/start?episodes=60000`. The total is across rooms, alternating 12-episode blocks. Each full cycle uses 60 episodes. For one room add `&challenge=Navigation`. The browser samples the latest decision every 250 ms and can skip frames. Correct actions use the visible cue, shortest route and current controls, solely for the viewer.

Closing the browser leaves learning active. Use the panel to pause at the next episode boundary, resume or stop. Server restarts interrupt the job. Check `GET /api/arena/live/status` for progress. The JSON summary updates every 12 episodes and keeps the latest 12 per challenge. Counts are cumulative and checkmarks refer to those latest 12. Download the complete action history from `/api/arena/{id}/trace` (one JSON object per episode). The dedicated arena rotates its internal event journal and commits a learner checkpoint and trace record after every episode. Runs stop below 1 GiB available space. The synchronous API above remains available for short batches.

The arena's **Learning progress** table tracks each challenge independently within the selected run. It compares the latest 120 attempts with the first 120 and preceding 120 by default. Choose 12, 600 or 1,200 to adjust sensitivity. With fewer than two windows it withholds trend labels. Stable means a change smaller than five percentage points in either direction. These descriptive changes do not demonstrate transfer to unfamiliar rooms. The chart samples up to 60 rolling windows. Live results use the completed episode records from `GET /api/arena/{id}/outcomes?offset=0`. Pass the returned byte offset to fetch only new outcomes.

### Adaptive learning and recovery

KEV scores task completion separately from efficiency. A live action client can send `"terminal": true, "success": true` with a negative final cost. The [decision guide](docs/live-pathway-learning.md#how-a-decision-changes-the-model) describes terminal credit, reusable relationships, reflection and work allocation. The live journal reports the evidence behind the allocation. The room view displays the resulting budgets, completion score, steps per win and memory that lasted beyond its default lifetime. Its first-encounter table compares wins on previously unseen opening states with repeats. Both groups continue learning during the episode. A first encounter can still use experience from similar observations.

The five work budgets share a pool controlled by `PATTERN_LAB_WORK_SHARES` (default 80, range 40–160). Changing the pool changes search limits, retention and credit chunk size. Longer linked episodes receive additional credit passes. The live journal records `credit_progress` events and the panel shows the number of pending episodes. Docker CPU and memory limits still apply. Larger budgets can increase latency and storage use. Background arena runs save the pool size for recovery.

To resume the latest stopped, interrupted or errored adaptive run, select **Resume saved run** or send `POST /api/arena/{id}/resume`. The private arena database commits model changes, the sensory snapshot, the decision generator's random state, replay position and an episode record together. Recovery regenerates the JSONL export and totals from the committed journal before continuing. An unfinished episode is discarded. The journal takes extra disk space. Starting a newer run ends the earlier run's resume eligibility. Historical reports remain readable. The synchronous short-run endpoint has no resume control.

### Comparing classic room runs

Download the two full episode traces from the arena. Compare equal prefixes from runs that started with the same memory condition and work budget. The checker verifies episode order, observations at the start, targets and available actions. The trace alone cannot prove that both learners started with empty memory. Check the run metadata for `warm_start`, `learning`, `profile` and `work_shares`.

```bash
python -m examples.compare_room_runs before.jsonl after.jsonl --episodes 3000
```

The [classic room comparison](experiments/classic-room-comparison.json) includes the matched run totals and shorter checks with different decision seeds. Count a rotation as successful when every room reaches at least 10 wins in its 12 attempts. Use both win rate and steps per win to spot costly detours. The [decision guide](docs/live-pathway-learning.md#how-exploration-changes-with-experience) explains when KEV reduces exploration, declines a proposed switch or discounts a route that led back to the same observation.

## Specialist learning

The [current directive](docs/motivated-learning-directive.md) covers skill discovery, competing explanations, investigations and imagined consequences. The [evaluation](docs/specialist-review.md) covers tests, limitations and proposed changes.

The unified resident operates the playground and garden with one learner. The [sensing guide](docs/sensing.md) explains what KEV observes, how alternatives reach the chooser and how to read the comparisons. To update an existing unified installation from the repository root, run

```sh
KEV_PAIR=generation2 KEV_VAULT=/mnt/data/kev-lifetimes bash ops/update-residents.sh active
```

The helper selects `kev-generation2` when that resident exists. Otherwise it checks for `kev-unified`. For an older installation where the `kev-agents_lifetime` volume exists the helper updates `kev-agents` and `kev-agents-farm`. Older installations default to the `kev-zero` pair. Set `KEV_PAIR=agents` or `KEV_PAIR=zero` to select explicitly. Updating a paused pair starts it and points the viewer at it.

The helper stops the selected resident, captures its checkpoint and journal under `data/childhood/checkpoints/pre-<project>-<timestamp>`, builds the image, restores the original volume and refreshes the read-only observatory. Set `KEV_VAULT` to a private directory on a larger drive to keep the archives there. A failed capture or build stops the script. The positional argument selects specialist computation. Use `shadow` to withhold specialist advice from choices or `off` to disable it. The separate `KEV_SENSES` setting defaults to the saved mode. To pause the unified resident without updating, run

```sh
COMPOSE_PROFILES=resident docker compose -p kev-generation2 stop --timeout 150 resident
```

Generation 2 targets **10×** simulated time. The original unified project defaults to **4×**. Override it with `KEV_SPEED=1 bash ops/update-residents.sh active`. Each resident can grow its SQLite database to **5 GiB**. Keep disk space for three complete snapshots, the separate journal and private backups. The live container memory ceiling is **14 GiB** per resident for a large database and its temporary restoration copy.

In **Agents**, the moving playground and network globe follow the same feed. **Trace inputs** isolates the current decision or a pinned specialist. Blue dashed links show consultations. Mint links show a nonzero share in an active forecast. Purple links identify predictions about later firings. The Observer row shows whether advice changed the action. Select a specialist depth to compare how many exist with how many recently received weight. **Follow KEV** returns to the whole network. **Overview** shows lifetime outcomes. The [observatory guide](docs/observatory.md#reading-a-decision) explains the counts and controls. The original [three roles](docs/specialist-review.md#three-kevs-one-action) remain in the planner. The [research advisers](docs/sensing.md) have separate experience stores and a single central action channel.

### Private skill transfer

`python3 -B ops/lineage.py specialists NAME` shows a saved resident's catalogue. Add `--after ID` for the next page or `--id ID` for a definition, versions, teaching examples, sources and local reliability. Treat the output as private. The database stays in a confined worker.

For a disposable recipient, the existing `ops/lineage.py trial` command accepts `--mixture active`, repeated `--teacher NAME` or `--teacher NAME:ID`, `--teaching skill|lesson|both`, `--skills N`, `--unplug ID` and `--plug ID`. Use `--save-as NAME` to retain that separate history. Teaching brings over compatible definitions and their dependencies as data. The recipient must learn its own routing weights. Teachers using incompatible local prototype IDs cannot export those definitions.

The separate FastAPI lab accepts `KEV_MIXTURE=active` or `shadow` at startup. Its catalogue is at `GET /api/live/specialists`. Inspect `GET /api/live/specialists/{id}` and `GET /api/live/beliefs/{id}`. Use `POST /api/live/specialists/{id}/offload` or `POST /api/live/specialists/{id}/enable` to change eligibility in that lab. The resident viewer remains read-only.

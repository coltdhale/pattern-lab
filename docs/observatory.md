# Watching KEV grow

The [Equation lab](http://127.0.0.1:8014/equations/) shows the isolated formula search, repeatability, all 644 simulated checks and saved equations. Select one of the 18 [evaluation dimensions](../ucee/TRANSFER.md) to inspect original, transfer, evidence, reversal and additional exercise failures. The [guided search](../ucee/nextlab/README.md) uses specialist pools. Its shifted selection score feeds back into ranking. Fresh replays are diagnostic only. The [runner guide](../ucee/LIVE.md) explains how to replay a formula.

Open [the observatory on the host](http://127.0.0.1:8014/). It follows one learner over time. The viewer works without a login on the local port, so keep access private. Closing the page, selecting a graph node or pressing **Hold view** leaves KEV running. **Save view** downloads the visible session data and graph. The private learning database stays on the host.

## Single resident

After [migration](brain-architecture.md), the main feed covers the whole lifetime including the garden. The total counts stored definitions. A smaller visible count means the graph shows a subset and its edges. The learning section of the live data tracks the prospective window from the fork.

## Earlier paired installation

Open [Main Agents](http://127.0.0.1:8014/#agents) or [Farm Agents](http://127.0.0.1:8014/farm/#agents). Both began at zero decisions with active routing. The new pair uses independent lifetime and telemetry volumes. **Previous run** shows the [earlier pair](fresh-start.md) after the specialist upgrade. The [evaluation](specialist-review.md) separates lifetime scores from gains since that upgrade.

| World | Running project | Blank checkpoint | Paused project | Final checkpoint |
| --- | --- | --- | --- | --- |
| Main | `kev-agents` | `start-kev-agents` | `kev-zero` | `paused-specialists-kev-zero` |
| Farm | `kev-agents-farm` | `start-kev-agents-farm` | `kev-zero-farm` | `paused-specialists-kev-zero-farm` |

The agent directory, network globe and moving playground share one feed. Each dot represents one stored definition. Input squares and the central KEV marker are excluded from the count. A specialist estimates an outcome from a pattern and a candidate action. Its parents can include other specialists. A blue dashed path means KEV consulted the specialist for the displayed choice. A mint path means it received a positive share in an active forecast. The path alone cannot tell you whether KEV would have chosen differently without the specialist. In shadow mode action forecasts stay blue and their shares are for comparison only. Purple paths show predictions about a future firing, which have a separate measure of predictive value.

The **Central KEV** row compares the ordinary planner's choice and the proposal with advice. The action at the top is the one actually sent. **Observer** reports whether the two agreed, KEV tried the advice, retained the original choice, or is waiting for the result of an earlier comparison. Hover over a disagreement for its assignment probability and estimated benefit. Scored comparisons include choices where the advice was withheld. Their count excludes pending episodes and agreements. The row identifies the largest forecast difference as a diagnostic. Multiple forecasts can contribute to a proposal.

**Challenger** looks for predictive relationships among later firings. Select **Future firings** in the agent directory. The inspector shows the signal, delay in observations, baseline and cumulative information gain. If a child used another predictor on this step, its exact numeric input links to the parent. Eligibility indicates that a model can supply a future cue. It can lose that eligibility as new evidence arrives. A prediction is scored only if the same stream reaches the matching horizon before a reset. These models are local to this learner.

The live clock defaults to four simulated seconds per wall second. At increased speeds, processing counts toward the delay between observations. Saving, rendering and thinking still take wall time, so real decisions per minute can scale more slowly. The UTC timestamps, supervision deadlines and file times stay on wall time.

### Reading a decision

1. **Trace inputs** reduces the globe to the specialists on the current choice and their recorded dependencies. If KEV consulted nobody, you see only central KEV. Choose **Hold view** for time to inspect one decision. This pauses the browser alone.
2. Tap a dot or choose a specialist in the directory to pin it. The inspector shows its inputs, depth, consultations, ratings and share of the current forecast. The before and after values describe the whole group. A specialist can have a tiny share, or be consulted with zero weight. A parent link can reflect shared triggers or an earlier consultation. It does not prove that a child used its parent's numerical output.
3. In the whole network, **D1** means a definition built directly from inputs or with no recorded parents. Each further shell takes one more step from the deepest parent. **Specialist depth** counts just specialist layers. **L2** means a specialist built using an earlier specialist. In a depth button such as **L2 31 · 2**, 31 are stored and two distinct specialists had positive forecast weight among the last 36 displayed events. Tap the button to show that level plus all its inputs. Older histories lacking depth metadata use the visible links to estimate specialist depth.
4. **Follow KEV** clears the pin and the graph filters. **Resume view** resumes the feed. The observer samples updates and can miss intermediate moves. The private journal is the complete record.

Drag to turn the globe, Shift-drag to pan, or use the arrow keys with the canvas focused. Use the wheel or **+** and **−** to zoom. The crosshair restores the camera. **Rotate** toggles automatic motion while live. Rotation pauses when inspecting a dot, holding the view or receiving stale data. The viewer starts with rotation off for browsers that request reduced motion. Motion is a display aid. Only the reported consultations produce pulses. All rendering runs locally in the browser, with no external scripts or command interface.

See [update and pause commands](../README.md#specialist-learning) to operate the workers.

To rebuild only the current viewer while the workers continue running, use the following command.

```sh
docker compose -p kev -f docker-compose.yml -f docker-compose.farm.yml -f docker-compose.shared.yml -f docker-compose.agents.yml up -d --build --no-deps observer
```

To verify both feeds and their saved histories from the host, use `python ops/check_globe.py --previous` in an environment with Playwright and Chromium installed. Omit `--previous` on installations without the historical volumes. This read-only check compares the rendered nodes, links, consultations and traced dependencies against the feed, tests the controls and checks for mobile overflow. It expects both live feeds to be advancing.

The rollout below predates both fresh starts. Its counts and project names are historical.

## Relational planner

**27 December 2026.** Both previous residents index their own observations, transitions and settled task results. KEV can infer which relationships were present at successful endings and propose actions using earlier sightings. The proposal adjusts a completion estimate. The regular chooser can still take another action. The farm retains its delayed outcome controller, crops and learned formulas. Both worlds retain their previous rewards and physical rules.

| Live view | Resident decisions at update | Playground observations indexed | Deliveries before update |
| --- | ---: | ---: | ---: |
| [Main](http://127.0.0.1:8014/paused/) | 40,068 | 28,617 | 29 / 343 |
| [Farm](http://127.0.0.1:8014/paused/farm/) | 42,073 | 28,587 | 18 / 290 |

The **Relational planner** panel separates deliveries since the update from lifetime totals. One request can generate many forecasts. Agreement means KEV chose the suggested action. It cannot tell us whether the forecast changed the choice. **Current decision** shows the evidence and estimate for that step. The [delivery tests](http://127.0.0.1:8014/returns/) are recorded comparisons on copies.

### Operator notes for this upgrade

The private archives are named `before-planner-<project>` and `with-planner-<project>` for `kev` and `kev-farm`. The first holds the clean stop. The second holds the same world and journal plus the derived index and planner metadata. The old images have tag `before-ccd8130-rollout`. The normal previous checkpoint rotates on the next save. For recovery after that, restore the named archive into a separate empty project using the [fork instructions](childhood-implementation.md). Preserve later activity before choosing any earlier state.

For another eligible reference or delayed resident, first capture a copy, stage it with `python3 -B ops/promote.py stage SOURCE DESTINATION --image IMAGE`, then try that archive with `ops/lineage.py trial` and variant `relational` or `delayed-relational`. The offline indexer checks the complete chain of journal archives and settled counts. It never runs a decision or assigns credit. A discontinuity or missing parent stops the migration.

After a clean stop, capture again and stage from the new archive using fresh names. Tag the verified image for the Compose project. Run `python3 -B ops/promote.py install DESTINATION --project PROJECT` and `docker compose -p PROJECT up -d --no-deps --no-build resident`. Installation requires the original checkpoint digest, exclusive volume ownership and a clear shutdown lock. Check for advancing decisions and a new save. Future code-only upgrades retain the planner automatically.

## What the dots count

Click **Network size** for the current breakdown. In **All families**, one colored dot represents one retained definition. A feature that fires a thousand times still counts once. A gray square is a supporting input outside the count. A line is a recorded dependency, including references to supporting inputs. A bright outline marks a reported activation. KEV sends up to 100 activations per observation along with selected rule and skill information.

| Group | One definition |
| --- | --- |
| Prototypes | A representative sensory observation that can adapt with more examples |
| Patterns | Two features that fire together |
| Text chunks | An ordered pair of fragments |
| Sequences | One activation followed by another at a learned delay |
| Byte models | A combination inside one of the text bit predictors |
| Rules | A text or symbol transformation with more hits than misses |
| Pathways | A pair of activations retained outside the archive |
| Skills | An action or chain with more successes than failures |
| Specialists | A retained predictor, including candidates and unplugged definitions |

The count can drop as rules lose support and patterns retire. The database also stores evidence, association weights, hypothetical rules and other state outside this graph. Network size measures the repertoire above. It does not measure intelligence, parameter count or memory usage.

Choose a color or family to focus on those definitions and their inputs. Tap a dot to inspect its components. Color shows family, radius shows depth, and the drawing groups definitions around their first recorded input. Angular proximity is illustrative. Use **Network growth** for changes in overall size, dependency count or decisions. The chart keeps a denser sample of recent history. **Decisions** includes any starting classroom experience. The journal lists the last 36 activities and includes review steps separately.

## What KEV does without a viewer

The resident chooses its next action in a persistent 8 × 6 world. KEV chooses freely between activities. When he takes a delivery request, he has a temporary goal. Every choice goes through KEV’s online planner. **Hold view** only pauses your display. Tap a tile to see its contents and tap again to follow KEV.

The human can see the full map. KEV receives its own position, local light, a 5 × 5 binary image restricted to its current room, the room name, nearby company, its inventory, objects at its feet and the available controls. It sees two tiles away by day and one by night. Each half-day takes 90 seconds of awake time. Movement, the sky and two simulated characters update at the next playground decision. Ada and Kit move on short routes in daylight and settle at night. Their movement and questions are scripted. KEV can choose to approach them, trade a carried item or start an exchange. The character reports its actual inventory and asks what it carries. KEV uses its existing text learner to answer or remain silent. Exact answers receive credit. This is a narrow language task.

Four doors connect the rooms. Linked green passages are open, gold doors are closed. Positions, door states, inventory, trades, visited tiles, local activity counts, the world clock and KEV’s memory persist in the same checkpoint. The world pauses during optional exercises, then the sky and characters catch up on the next choice. Short-term context starts fresh after a process restart.

### Why it explores

The simulator reports an observable effect after each choice, such as arriving at a particular position, picking up an object, changing a door or exchanging items. The learner counts how often it has seen that effect. Its curiosity credit is `1 / sqrt(encounters) - 0.1`, with −0.1 for no effect. **Discovered** counts distinct effects. This internal signal updates the existing action and transition estimates without recording a successful task or automatically promoting a whole chain of actions to a skill.

KEV also keeps two counts of controls tried, one for the current sensor readings and one across the playground. The planner combines a local and global exploration bonus, discounts controls used frequently in the last 64 choices and adds a bonus for falling prediction errors. The [implementation log](childhood-implementation.md) gives the exact formula. The panel shows how many correct effect forecasts KEV made on repeat attempts, with first attempts excluded. A control can become interesting even when the rest of the scene has changed. This is an engineered preference for novelty. All controls use the same formula. The procedure gives no answers about which direction to move or which person to visit.

### Optional activities

The target, wave and book tiles offer movement, timing and English. KEV can walk past any of them. Memory review is available everywhere.

1. **Room.** The simulator varies the starting position, target and side. KEV gets the word “corner” or “cross” on its first step, a small image of both marks and a position sensor. The goal stays on screen for the human. KEV can move left, move right, wait or touch. A correct touch earns +1. Touching elsewhere or using all 16 steps earns −1. An ordinary move or wait costs 0.03. The robot is a rendering of these seven positions.
2. **Timing.** Two identical pulses arrive roughly 1.35 or 5.25 seconds apart. KEV chooses amber or blue at the second pulse. Only the supervisor knows which answer pays before grading. The measured gap goes to the learner.
3. **English.** The teacher constructs a fact and question from the first saved book. KEV may reply or stay silent. The teacher scores exact replies and then supplies the example answer. Only the question counts toward the displayed score. Lesson score tracking began after the initial session. The resident has no access to the held-out exam files.
4. **Review.** KEV revisits remembered actions and considers up to two pathway proposals. Later evidence determines their usefulness. Review adds no simulated successful trials. One proposal can come from repeated co-activations in the last 64 playground choices. **Learning from actions** shows how many retained pathways have any scoring evidence, including negative evidence.
5. **Library.** Anywhere in this room KEV can choose a downloaded book, move between passages, reread or look up a carried item. The panel shows the most recent passage, its Project Gutenberg ID, unique passages and revisits. The journal filter shows reading events. The English practice tile remains a separate exercise.
6. **Delivery.** When empty-handed near a character KEV can choose a request. He must trade the requested item with that person within 48 choices. A wrong delivery to that person or a timeout counts as a miss. Other activities remain available. The simulator knows the answer and grades the exchange. KEV sees the requested item and recipient without a route.

The dashboard shows practice outcomes, including up to 100 recent scored trials per exercise. These tasks repeat and use feedback. A high practice score alone cannot establish broad transfer or conversational ability.

## How capacity grows

Every 64 sensory frames, a saturated group of patterns, text chunks or temporal sequences can grow by the integer square root of the number of distinct definitions reused in at least two frames. The available space and reuse evidence persist across checkpoints. Click **Network size** to compare current usage and capacity. Candidate confirmation criteria still apply.

The resident shares 4,096 slots among these three groups and pauses new capacity grants at 75% of the database or graph message limit. This is a resource guard. Other memory tables and learned groups consume storage too, and hitting a hard limit can still stop the resident. The standalone experiments retain their original budgets.

## What happened in the sandbox

The [recorded trials](../experiments/playground-choices.json) started on separate copies of the same classroom and resident memory. The supervisor advanced a simulated clock instead of sleeping. It ran the real isolated learner and journaled its choices. One choice is one playground action, excluding observations within a conversation, review or practice session.

| Planner | Choices | Tiles visited | Rooms | Pickups | Trades | Distinct effects |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Existing exploration plus effect novelty | 600 | 24 | 2 | 0 | 0 | 29 |
| With shared exposure counts | 600 | 48 | 4 | 31 | 5 | 92 |
| With shared exposure counts, extended run | 1,600 | 48 | 4 | 86 | 30 | 117 |

The two runs with shared exposure counts agreed on the action counts at every shared 100-choice checkpoint. The first 600 choices suggested useful exploration. The longer run also showed diminishing returns. KEV found no new effect between choices 1,400 and 1,600. These trials informed implementation on a single map. They give no independent evidence of long-term planning, general conversation or transfer to another world.

## Time and evidence

Time awake accumulates using a monotonic clock across saved sessions. The learner gets coarse signals for UTC hour, elapsed episode time, the current gap and its size relative to prior gaps. The prior estimate averages earlier intervals and then gives the newest interval a weight of 1/32 after 32 measurements. Restarting preserves that estimate and starts a fresh interval. Downtime between sessions does not become a training delay.

The [paired timing experiment](../examples/interval_learning.py) uses a virtual clock to speed up ten runs of 100 pairs each. Half the runs reverse the rewarded colors. Each run compares two new learners on the same delays with their own rewards. The [saved results](../experiments/interval-learning.jsonl) show 980 correct with timing available and 499 without it. This tests a narrow ability to use elapsed time. The running resident uses actual waits.

## First setup

Use Linux with Docker Compose and libseccomp in the resident image. From the project root, create a classroom memory and seed a separate resident once. The example assumes the Compose project name is `kev`. Substitute the actual project prefix on the classroom volume if different.

```sh
python3 ops/import_library.py
python3 ops/import_library.py --offline
docker compose run --rm --build classroom
docker compose build resident observer
docker compose run --rm --no-deps -T -v kev_classroom-data:/seed:ro resident seed
docker compose up -d --no-deps resident observer
```

Seeding copies the classroom once and refuses to overwrite a resident. For later upgrades, build both images before stopping the resident, then use the last command again. Keep the lifetime volume. For remote private viewing, [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve) can proxy the local observer to permitted tailnet users.

```sh
tailscale serve --bg --https=8445 http://127.0.0.1:8014
tailscale serve status
```

## Operator controls and recovery

Use the [named checkpoint instructions](childhood-implementation.md) before an upgrade or to fork a new learner with its own database and journal.

```sh
docker compose ps -a resident observer
docker compose exec -T resident tail -n 8 /data/actions.jsonl
docker compose stop resident
docker compose start resident
```

A clean stop saves the learner. A restart returns KEV to its saved tile with its long-term knowledge. An interrupted room is not resumed mid-move. The resident deliberately requires a manual start after host restart. The supervisor saves a checkpoint every 12 choices, after chats and exercises, and at clean shutdown. The latest and preceding snapshots live together with the private action log in the lifetime volume. Back up that volume privately before major changes.

A stale page means the last signal is over 16 seconds old or the connection failed. A locked page means the supervisor detected a failure. An abrupt kill can leave a stale page and a lock file. The file is also present during normal operation. Check the container state before diagnosing it.

```sh
docker compose ps -a resident
docker compose logs --tail=80 resident
docker compose run --rm --no-deps -T --entrypoint tail resident -n 12 /data/actions.jsonl
```

Leave the resident stopped while investigating. Review the last actions and resolve the cause before rearming. If the latest snapshot is damaged, the optional rollback command restores the preceding checkpoint and keeps the displaced file for inspection. The journal survives rollback and may contain repeated decision numbers across recovery.

```sh
docker compose run --rm --no-deps -T resident rollback
```

Once the cause has been addressed, rearm a locked resident and start it.

```sh
docker compose run --rm --no-deps -T resident rearm
docker compose start resident
```

## Containment and limits

The resident uses [Docker network mode none](https://docs.docker.com/engine/network/drivers/none/), a read-only root, no host bind mounts during operation, no Docker socket, a non-root account, dropped capabilities, no privilege escalation, one CPU, a 12 GiB memory ceiling and 12 processes. The model worker loads a default-deny [Linux seccomp filter](https://man7.org/linux/man-pages/man2/seccomp.2.html) before receiving the saved learner. It uses SQLite in memory. Opening files, creating sockets, launching programs and creating child processes are outside its allowed system calls. If the filter cannot load, the session stops.

A separate supervisor checks menu actions, treats text as data, owns the private files and enforces a 12-second response deadline. Startup and saving have a separate 120-second deadline. Its log includes the actual observation, action, feedback and timing. The observer mounts only the telemetry volume read-only and serves fixed GET routes. It has no commands for KEV. The older API and Ollama experiments remain separate.

The supervisor stops on protocol or storage failures and leaves a persistent lock. The database limit is 5 GiB per learner, the checkpoint metadata limit is 2 MiB and the graph message limit is 8 MiB. Between playground choices the supervisor checks for at least 2 GiB free space plus the current database size and stops if the journal exceeds 512 MiB. Archive the private journal securely before replacing it during maintenance. Old decision details are retired after roughly 8,192 decisions, cutting links to retired receipts for continuous streams. Up to 2,048 replay contexts are retained by surprise. Similarity search indexes the most recent 2,048 playground observations. Cue estimates with at most two weighted samples age out after 4,096 decisions. Exact transition records remain available. Skills, weights and the separate action journal survive that cleanup.

The storage cap applies to the SQLite image. A live volume can contain current, previous and staging images during a save. Each update also creates an independent archive. Above 512 MiB the supervisor transfers the database in pages. The resident image uses SQLite with `ENABLE_DBPAGE_VTAB`. Restoration copies a private scratch image into the worker and checks integrity before learning resumes. Older four-byte lengths remain readable. Extended lengths support images of 4 GiB and above. Keep backups made before this upgrade if rolling back to an older worker. The cross-channel association schema changed to store a repeated feature name once.

These controls reduce exposure. The [container shares the host kernel](https://docs.docker.com/engine/security/), the supervisor and viewer are trusted components, and telemetry intentionally carries data out. The monitor checks explicit limits and allowed operations. It cannot judge every possible text message or guarantee containment. Keep secrets out of lessons and use a dedicated isolated VM or machine before introducing untrusted code.

# Executing the developmental learning experiments

Start from the simulated room and the preliminary pair benchmark. The earlier lookup and prototype scores came from perfectly segmented glyphs. The immediate question is whether learned visual parts can participate in a later description and a spatial choice on the same stream.

1. Preserve the old learner as a strong baseline. Learn reusable row and shape definitions from isolated visual demonstrations. Match their occurrences across a scene, including touching objects. Infer phrase order and separators from complete captions.
2. Connect the learned definitions to live input, output and cue-directed selection. Record the contributing definitions and positions. Support bounded recent evidence, durable learned definitions, retry-safe updates and restart.
3. Exercise consolidation on a copy with independent checks before committing a change. Compare simple replay, selective reorganization and continued online learning under a changing convention.
4. Test withheld pairs, withheld positions and scales, reversed descriptions, shuffled teaching, pathway removal and a listener receiving an emitted description. Compare the earlier prototype and a fresh learner. Record failures and continue independent trials.
5. Exercise restart and interleaving in a continuous stream. Keep the complete criteria in the development directive open wherever a smaller experiment supplies only partial evidence.

Use seeds 101 through 105 for this development family. Use both existing splits, eight singleton names, one validation set and twenty final renderings per pair. Report exact counts. The fixed three-by-three baseline gets the same teaching observations. Evaluate strict pairs both at training scale and at double scale in new positions. Targets from the development directive remain in force. Use disposable offline containers and separate live experiment state.

## Results of executing this directive

The grounded session is available from the panel and through FastAPI. An image and caption teach a binding. A text cue followed by an image asks the learner to select a located occurrence. An image alone offers a choice to speak, wait or defer. Consequence feedback updates action values for singleton or sequence contexts. The loop checks a durable deferred message every quarter second. New evidence in its session cancels an obsolete draft. The delay itself is fixed at half a second. A known description can contain spaces or Unicode inside an individual name.

The matcher learns row definitions, the shape assembled from those rows, names, and the observed ordering and separator of two names. It tests horizontal arrangements at two supplied scales. It can match touching objects and preserves repeated occurrences. Ambiguous complete parses cause waiting. Vertically overlapping objects, new viewing angles, learned scales and free-form sentences are outside this experiment.

Twenty development runs crossed five seeds with two splits and two speaker conventions. Each condition used 6,400 pair presentations across those runs. Correct descriptions on the ordinary withheld pairs numbered 6,400 for both learners. Masking one shape reduced the new learner to 4,800 and independently shuffling singleton captions reduced it to 40. Both learners succeeded at new positions. Only the new matcher succeeded on the touching and doubled examples. Cue selection balanced left and right targets and scored 6,400 in each condition. The listener knew the dictionary and saw only the delivered string in the description trial. See the [per-run counts](../experiments/grounded-trials.json).

The ordinary split missed the required ten-point advantage over the stronger baseline. The changed matcher includes a supplied scale search and can compose adjacent templates. Its scores cannot identify a unique contribution from hierarchical representation over flat templates with the same search. The new random family also reuses the eight glyph designs. These remain development results.

In a 416-event name-change experiment, online counting still chose the old name. Replay and replacement of recent label weights both recovered the new name and preserved seven unaffected identities. Replay is the default idle policy. Consolidation fits at most 24 earlier recent episodes, checks up to eight later episodes and checks a bounded archive. These internal checks can include material seen by the online learner. They measure forgetting and adaptation within its experience. The final external transfer probes are separate. The current consolidation changes association weights. General structural graph reorganization and held-out retention on diverse tasks remain open.

In two interleaved sessions, the grounded core processed 10,000 events with 2 premature messages and 0 omissions. Restart at event 5,000 reproduced all selected actions and final session states. The two tasks taught the cost of speaking during a singleton and the benefit of speaking after a second mark appeared. These timings concern simulated observations. The endurance run exercised SQLite and the learning core. HTTP and idle delivery were tested separately. Each session accepts 20,000 unique receipts and the installation admits at most 32 grounded sessions. Higher-volume operation requires a checkpoint and receipt-retention policy.

On two transfer probes, learners with prior names required zero new demonstrations. Fresh learners required eight and learners with conflicting names required sixteen. One probe reused naming at a new location and the other selected a target among two touching enlarged marks. These results measure reuse of the eight names through supplied spatial operations. The first perfect eight-object probe defines this experiment's criterion. The longer rolling skill criterion in the development directive remains open. See the [adaptation curves and restart measurements](../experiments/grounded-continuity.json).

## Reproduce

Run the following modules in the restricted offline container described in the README. Give the container a bounded writable temporary directory. The paired experiment uses in-memory state. The endurance experiment creates disposable SQLite files.

- `python -m examples.grounded_trials` emits the per-seed conditions and three consolidation arms.
- `python -m examples.grounded_continuity` emits the stream comparison and transfer curves.
- `python -m unittest discover -s tests` includes rollback, duplicate feedback, learned order, overlapping interpretations, timer cancellation and restart.

The live endpoint accepts JSON such as `{"session":"marks","event_id":"demo-1","image":"##.\n.#.\n.##","text":"mip"}` at `POST /api/grounded`. Reuse an event ID only for a retry with the same contents. Read the graph at `GET /api/grounded/marks`. Send a reward of 1 or -1 with the same session and event ID to `POST /api/grounded/feedback`. Roll back an accepted consolidation at `POST /api/grounded/{session}/rollback/{revision}` while its revision is current.

## Two controls that distinguish the results

A frozen comparator expanded KEV's learned shapes into independent pixel templates and used a matching search with the same two scales. It tied the row graph on every description condition, including touching and doubled marks. The original prototype's failures on those two conditions reflect its input and matching assumptions. See the `flat` column in the per-run results.

In a separate outcome trial, the learner reused row IDs from eight earlier demonstrations. It received images and binary outcomes for eight whole glyphs. Two familiar rows jointly determined the outcome. Changing the middle row created eight new test glyphs per seed. Across five seeds, learned conjunctions scored 40/40. Masking all promoted conjunctions reduced that to 20/40, as did exact whole-glyph lookup. This tests compositional transfer of a binary outcome under a supplied positional encoding. The test is small, and storing a table of row pairs would also fit this task. [Outcome results and learned definitions](../experiments/row-transfer.json)

To exercise this path live, teach visual examples as above, then use `POST /api/grounded` with `task` set to `outcome`, an image, a session and a unique event ID. Include a binary `outcome` for feedback. The reply records the probability and fired models before updating the hierarchy. Omit the outcome for a frozen prediction. Run `python -m examples.row_transfer` to repeat the controlled trial.

The longer continuity trial filled two sessions with 40,000 total accepted events. The next event hit the configured receipt limit, and the rejected session retained its exact pre-request state. This is the measured boundary for the two-session configuration. [Pressure measurements](../experiments/grounded-pressure.json)

The idle worker evaluates a private snapshot on a worker thread. Its transaction checks that the foreground session still matches that snapshot before applying any changes. An intervening observation invalidates the stale proposal.

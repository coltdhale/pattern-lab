# Persistent childhood · Implementation log

27 December 2026 · [Development direction](persistent-childhood.md) · [Observatory guide](observatory.md)

The original resident continued from a verified save at playground choice **1,842** with 4,318 decisions in residence. A separate learner started from the earlier **1,500** save and ran to choice **1,524**. That branch is stopped and recoverable. Its memory and the accelerated trial results have never been merged into the live resident.

## What's working

| Phase | Shipped in this increment | Still open |
|---|---|---|
| 1 · Recovery | Named, checksum-verified checkpoints, journal capture, parent provenance, independent Compose volumes and disposable trials | Off-host backups and automatic scheduling |
| 2 · Reuse | Proposals from recurring observations, counts of evaluated pairs and outcome credit for voluntary delivery sequences | Whether the new pairs improve transfer |
| 3 · Curiosity | Effect forecasts recorded before feedback, progress bonus, recent repetition discount | Adaptive weighting, richer predictions and self-generated objectives |
| 4 · World | Existing home preserved, requests and deliveries with real inventory | New locations and inhabitants |
| 5 · Library | Four downloaded books, bookmarks, page navigation, item lookup and ordinary text input | Evidence that reading changes what KEV can do |
| 6–8 | The original isolation boundary remains in place | Ollama inhabitants, prospective simulation and broader independent trials |

## Preserve and branch

Run the following on the Docker host at the project root. A capture takes the latest complete save. To include every last decision, stop the resident cleanly before capture and start it afterward. The live supervisor saves at least every 12 choices and on clean shutdown.

```sh
python3 ops/lineage.py capture milestone-01
python3 ops/lineage.py verify milestone-01
python3 ops/lineage.py fork milestone-01 school
docker compose -p kev-school up -d --no-deps resident
docker compose -p kev-school stop resident
python3 ops/lineage.py capture school-01 --project kev-school
```

Recovery uses the same fork command with an unused name. It builds the current code and imports the saved learner into empty volumes. The original and fork can run independently. The fork command refuses an occupied volume. Keep the default observer on the main project to avoid a port conflict.

The private directory `data/childhood/checkpoints/<name>/` contains the framed learner and world, the corresponding journal and a manifest with both SHA-256 digests. Each fork starts a new journal referencing the parent. Keep the parent archive to retain the earlier audit history. Checksums detect accidental changes. Keep a separate trusted backup if the host might be lost. Each archive consumes disk space. Git and Docker build contexts exclude the private data.

The database contains long-term learning, action statistics, replay frames, clock estimates and random generator state. The saved world includes inventory, doors, bookmarks, open requests and time awake. In-flight working context starts fresh after restart. A request can survive a restart, but action-chain credit then covers only the new trajectory.

## What is in the Library

Run the importer on the host before building the resident. The first command downloads missing editions from the [XMission mirror](https://mirrors.xmission.com/gutenberg/). The second checks an installed library without network access. Use `--source /path/to/copies` to rebuild from an existing cache of the original files.

```sh
python3 ops/import_library.py
python3 ops/import_library.py --offline
docker compose build resident observer
```

| Project Gutenberg edition | Author | Passages |
|---|---|---:|
| [The Aesop for Children](https://www.gutenberg.org/ebooks/19994) | Aesop | 809 |
| [The Fairy-Land of Science](https://www.gutenberg.org/ebooks/5726) | Arabella B. Buckley | 1,917 |
| [Elements of Arithmetic](https://www.gutenberg.org/ebooks/68662) | Augustus De Morgan | 2,546 |
| [English Grammar in Familiar Lectures](https://www.gutenberg.org/ebooks/14070) | Samuel Kirkham | 3,366 |

The four original files total 1,693,442 bytes. The [catalog](../library/catalog.json) pins filenames, source IDs, hashes and starting lines. Original files and their notices stay in the local cache. A changed edition fails verification. With no cache the playground still works and omits missing titles. These are historical texts. They can contain dated claims, language, OCR errors and references to missing diagrams.

The supervisor constructs 8,638 passages of up to 170 characters by normalizing spacing, skipping illustration labels and stopping before the distribution footer. Page numbers identify these passages. Only a chosen passage enters KEV's regular online text stream. Each passage starts fresh conversational context. The learner can stay silent. No answer is graded for reading. Lookup searches for a whole word matching the held item in the open book. It returns the first matching passage. A miss delivers no text.

## What the new signals mean

A novice control can dominate an established learner's choices. At the first prototype stage, 239 of 300 decisions led to a reading event. That motivated the recent-use discount. The experiment also gained delivery requests, so the change in reading frequency cannot be attributed to a single cause.

For each position, light level and action, KEV uses the previously observed effect as its forecast. The first attempt establishes a reference. Subsequent outcomes supply error 0 for a match or 1 for a miss. Both averages start at 0.5. A no-change result is a valid effect. This simple predictor ignores inventory and the current book, which can make effects ambiguous.

```text
fast = fast + 0.5 × (error − fast)
slow = slow + 0.1 × (error − slow)
progress = max(0, slow − fast) × (1 − fast) × trials / (trials + 2)
local = sqrt(log(2 + local trials) / (1 + local uses))
global = 1 / sqrt(1 + overall uses)
exploration vote = (local + global) / sqrt(1 + uses in last 64 choices) + progress
```

The planner scales that vote by uncertainty and combines it with existing value, skill and planning signals. The displayed progress is the updated bonus available on the next matching decision. Novel effects still receive diminishing curiosity credit during free play. Receiving a novel effect alone cannot establish a successful skill.

A review can spend one of its two proposals on a pair that appeared together at least twice in the last 64 real observations. Rank the pairs by `joint count × frames − left count × right count` and consider only positive values. The bounded search checks up to 32 candidates and uses the existing dependency and duplicate checks. Remaining slots use the original replay queue. Future decisions supply the evidence. A scored pathway can help, hurt or have no impact.

A character can request a floor item when KEV asks empty-handed. The simulation supplies the recipient and item and gives 48 playground choices. There is no route hint. A correct exchange earns +1, a wrong item traded to the requester or a timeout earns −1, and intervening choices cost 0.01 each. These outcomes replace novelty credit during a request. The normal sequence and skill learner assigns credit across the attempt. The inventory check is independent of the learner.

## Reproduce the first trial

```sh
python3 ops/lineage.py trial home-1500 --steps 300 > results.json
```

The command requires the named private checkpoint on this host. To try a different resident, capture a new name and use it in the command. The trial builds a temporary learner from the current code, uses an offline container with temporary data and telemetry, advances waits on a simulated clock, and returns a JSON summary. The worker keeps learning throughout. A trial cannot advance the source resident. Keep the JSON if you need the results after exit.

The [recorded trial](../experiments/childhood-trial.json) visited 13 positions and encountered 45 distinct effects. KEV chose 27 passages including 21 revisits. It matched 117 of 149 repeat-action forecasts (78.5%) and made 2 of 13 requested deliveries (15.4%). At the end, 255 of 691 retained pathways had some scoring evidence across the learner's history. Repeating from the same state reproduced the counts. The repeat checks reproducibility. Independent evidence requires new starting conditions.

The strongest next test is to fork identical learners, give one access to relevant information and one to matched unrelated material, then compare first attempts on unseen tasks. Vary the objects, recipients, layouts and wording. Keep online feedback enabled for both and report first attempts separately from later adaptation. Neither a reading count nor two successful exchanges establishes comprehension or general reasoning.

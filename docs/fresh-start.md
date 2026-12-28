# KEV from zero · 28 December 2026

> Historical run. These residents are now paused. Use the [current observatory guide](observatory.md#current-residents) for the active projects and the [specialist review](specialist-review.md) for their comparison. The commands below operate on older volumes.

The live pair started in new worlds with zero learned definitions, decisions, associations, transitions and classroom examples. Each learner has its own empty database, action journal and telemetry. They retain the program's built-in detectors, spatial channels, learning rules, legal controls, feedback and clocks. Lessons, conversations and books become observations during play. The farm keeps the delayed consequence controller. No delivery, harvest or speech routine was added.

| Resident | Live project | Blank archive | Previous project | Paused archive | Decisions in previous residence |
| --- | --- | --- | --- | --- | ---: |
| [Main](http://127.0.0.1:8014/) | `kev-zero` | `start-kev-zero` | `kev` | `paused-planner-kev` | 40,210 |
| [Farm](http://127.0.0.1:8014/farm/) | `kev-zero-farm` | `start-kev-zero-farm` | `kev-farm` | `paused-planner-kev-farm` | 42,163 |

**Previous run** opens the last view of [main](http://127.0.0.1:8014/paused/) or [farm](http://127.0.0.1:8014/paused/farm/). Both stopped cleanly. Their large decision counters include 610 earlier classroom decisions each. The smaller residence counters exclude those. Both paused archives passed checksum verification and resumed on disposable copies. Original volumes remain in place. All archives are private under `data/childhood/checkpoints/`.

## What changed

**Exploration.** When KEV has tried every currently available control, he can look for a less familiar one at a location he has visited. He searches the directed transitions he has actually experienced. Only a legal first step can receive a curiosity bonus. The bonus is the difference in novelty between the remote option and the least tried local option, multiplied by the historical availability of the option and the reliability of the path, divided by path length. Novelty is `1 / sqrt(1 + local attempts)`. The strongest opportunity gets a vote. It has no effect during an active task. The actual reward calculation is unchanged.

**Learning from a contrast.** Previously a relationship needed successes with different values. KEV can now test a narrower hypothesis after a success and a closely matched miss. Both must involve the same stream, task and terminal action. Exactly one endpoint of the relationship must change, with the other observed role values held fixed. The suggestion applies only when the fixed endpoint still has the witnessed value. Generalizing to another value still requires varying successful examples. The current decision shows the earlier miss as evidence. This is an observational test and cannot establish cause by itself.

**Milestones.** The live panel records playground steps for first recall, first successful delivery, first completion forecast and first forecast using a matched contrast. A dash means the event has not happened yet. Agreement with a suggestion counts a matching choice, regardless of whether it changed the result.

## Disposable comparisons

Each world supplied one identical initial checkpoint to the published version at `7b03125` and to the new version. Both ran 900 free playground choices with simulated waits, continuous learning and sampled saves. The final main version tightened the condition on the fixed role after a preliminary run. The numbers below use that final version. The original running pair never received the trial experiences.

| World and code | Locations visited | Distinct effects | Deliveries | Ripe harvests | First successful delivery |
| --- | ---: | ---: | ---: | ---: | ---: |
| Main, published | 46 | 93 | 0 / 13 | — | — |
| Main, new | 42 | 92 | 2 / 13 | — | 517 |
| Farm, published | 41 | 97 | 0 / 8 | 0 / 8 | — |
| Farm, new | 48 | 125 | 1 / 13 | 0 / 9 | 429 |

Main chose the suggested exploration step 32 of 67 times. Farm did so 31 of 55 times. Main first used a contrast at step 686 and agreed with three of four completion forecasts. Farm issued no completion forecasts. Both first successes preceded those forecasts. None of the four runs answered a chat question correctly. The two versions chose different activities, including very different numbers of timing exercises. This is a small development comparison with one trajectory per condition. It cannot establish a general advantage.

## Operations

Use the explicit project name for all resident commands. The default project owns the older main resident and the viewer. Start or stop the new pair independently of the viewer.

```sh
docker compose -p kev-zero ps -a resident
docker compose -p kev-zero-farm ps -a resident
docker compose -p kev-zero start resident
docker compose -p kev-zero-farm start resident
docker compose -p kev -f docker-compose.yml -f docker-compose.farm.yml -f docker-compose.shared.yml -f docker-compose.zero.yml up -d --no-deps --build observer
```

Use `stop resident` on the chosen project for a clean checkpoint. To resume a previous run, use `start resident` with its previous project. The viewer links follow the corresponding telemetry volumes and do not start or stop a learner. Keep those volumes and the previous images tagged `paused-7b03125`. For independent recovery use the [archive and fork instructions](childhood-implementation.md).

To create another **unused** project, choose a new project name and either `relational` or `delayed-relational`. The latter initializes a farm. This command refuses an occupied lifetime volume, including a safety lock. The worker creates the new SQLite database inside its sandbox. The supervisor verifies zero learned state and writes the initial checkpoint before the first observation.

```sh
docker compose -p kev-new-example build resident
docker compose -p kev-new-example create --no-build resident
docker compose -p kev-new-example run --rm -T --no-deps resident blank --variant relational
python3 -B ops/lineage.py capture new-example-zero --project kev-new-example
python3 -B ops/lineage.py verify new-example-zero
```

Reproduce the disposable comparison on the original host with the pinned local images. The assignment never attaches a live volume.

```sh
for image in kev-resident:paused-7b03125 kev-resident:zero-release; do
  python3 -B ops/lineage.py trial start-kev-zero --variant relational --steps 900 --sampled --image "$image"
  python3 -B ops/lineage.py trial start-kev-zero-farm --variant delayed-relational --steps 900 --sampled --image "$image"
done
```

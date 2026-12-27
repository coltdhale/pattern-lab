# Can KEV use a memory to finish a distant task?

**Development result, 27 December 2026.** In two schedules KEV finished 41 of 50 assigned distant deliveries each time. Hiding the new forecast yielded zero in both. Restoring the full observation history in a fresh copy reproduced the first schedule case for case. The original resident and farm kept running independently.

[Recorded comparisons](../../observer/returns.json) · [Journal audit](audit.json) · [Directive](../../docs/motivated-learning-directive.md) · [Earlier pilots](../../docs/body-recall-progress.md)

## What changed

In the earlier playground the learner saw a bell, moved around, picked things up, and sometimes completed an exchange. Repeating old observations as input symbols did little for distant requests. The new experiment asks whether those separate experiences fit together.

1. The confined learner joins its own settled terminal decisions with its earlier observations. It looks for pairs of roles with equal values across successful endings, requiring at least two different values. It counts unsuccessful endings with the same equalities. A single demonstration cannot establish a variable.
2. It estimates how often each role changes. A more persistent field can supply a value for a missing or changing field. The learner checks its observed transitions for actions that reliably copied a value between roles. This is how a role for something on the floor can become relevant to a role for something carried.
3. It looks up past sightings and searches its observed directed movements. Local experience can also tell it which action previously made another control available. It checks the next action against the real menu at every choice. A conflicting observation at the remembered position rules out that sighting within the current context. An explicit context reset permits reconsideration of older locations.
4. The proposal enters the existing completion forecast before choice. If there are `n` matching terminal examples, the estimate is `(prior + n × projected_value) / (1 + n)`. The projection uses signed terminal success frequency and observed transition reliability. The withheld copy computes the proposal without blending it. The existing planner retains control and all copies learn during the test.

The role syntax, explicit goal, action menu, feedback on deliveries, spatial interpretation of the first two sensors, equality operator, majority test for copying, bounded graph search and blending formula are engineered. Action names, candidate role pairs, bindings, paths and outcomes come from experience. There is no delivery script in the worker. The projection is a heuristic and can be overconfident. A particular trip may never have succeeded even if its component actions worked before.

## What the comparison tested

The private `pre-repack` parent had 7,274 playground choices. The audit reproduced all 77 resolved requests, including 50 distant requests with a median age of 908 choices, two entries into the right room and no distant completions.

Each schedule interleaves 50 distant, ten same-room and ten unfamiliar-label requests. An unfamiliar label replaces the item name with a new alias with no prior binding. The supervisor balances feasible recipient–item pairs within groups, varies doors, daylight and starting positions, and verifies a legal solution in a separate simulator. It starts each request near its recipient with an empty hand. It resets the scene and signals the context boundary between cases. The learner remains active and keeps its updates. Each request allows 48 playground decisions. The slots are 2,700 simulated seconds apart plus a seeded phase offset to accommodate optional exercises. Total simulated duration here includes the gaps. Assigned tests have no acceptance decision. Free play measures voluntary requests separately.

| What the copy could use | Schedule 0, distant | Schedule 1, distant |
|---|---:|---:|
| Original planner | 0/50 | 0/50 |
| Recall alone | 0/50 | — |
| Prospective route symbols | 0/50 | — |
| Persistent route symbols | 0/50 | — |
| Hidden route symbols | 0/50 | — |
| Relational forecast before context fix | 6/50 | — |
| Relational forecast with context fix | 41/50 | 41/50 |
| Same forecast withheld | 0/50 | 0/50 |

The fix matters because picking up an object leaves an empty location. Previously that empty position could invalidate the old sighting even after the experimenter reset the scene. Reconsidering observations at explicit reset boundaries helped here. A permanent relocation in a continuous world is a harder case.

On schedule 0 the visible copy entered the target room 48 times, reached the item 48 times, picked it up 45 times, and returned and delivered 41 times. Four wrong exchanges and five timeouts remained. Both schedules scored 10/10 nearby and 0/10 for new aliases. The two schedules use the same childhood, map and three familiar targets. Bell requests account for roughly half the distant cases. These are repeated opportunities, not independent learners.

**Selective interference.** In separate schedule 0 copies, removing `here/bell` from 222 imported observations dropped bell deliveries from 25/26 to 0/26. Removing `here/box` from 211 observations instead gave 26/26. The two other distant items still scored a combined 20/24 with bell sightings removed. All arm differences can affect later experience. The intervention affects the new index and its transition estimates. It does not delete the old learner's other memories or block new sightings.

**Free play.** In 600 choices per copy without scene resets the visible arm completed 6/6, including 3/3 distant, and the withheld arm completed 0/7, including 0/4 distant, with one request pending. They selected different activities, so these rates are descriptive. The audit counts prior encounters only within the journal segment being inspected.

## Reproduce on verified private copies

Use a local parent with the corresponding journal, past successful examples, directly observed floor items in different rooms, and no pending delivery. Checkpoints and raw journals remain private. Reuse the same built image in each comparison.

```sh
docker build -f Dockerfile.resident -t kev-resident:study .
python3 ops/audit_resident.py pre-repack
python3 ops/lineage.py trial pre-repack --image kev-resident:study --probes 50 --seed 0 --variant relational --save-as visible-study > visible.json
python3 ops/lineage.py trial pre-repack --image kev-resident:study --probes 50 --seed 0 --variant withheld --save-as withheld-study > withheld.json
python3 ops/return_report.py visible=visible.json withheld=withheld.json > comparison.json
```

Repeat with `--seed 1` and fresh snapshot names. Use `--variant reference` for the original planner. Use `--omit-history-symbol here/bell` or `here/box` on relational copies to reproduce the interference checks. For free play use `--steps 600 --history` in place of the probe flags. The reporter checks the private snapshot digest, case ordering, completion, choices, parent and schedule. The observer serves a static export of aggregate counts at `/returns/`. It never reads the archives.

## What would change the conclusion

These tests establish that recorded episodes can guide action in this familiar world. Confirmation needs independent histories, new layouts and controls, longer gaps, misleading sightings, balanced exposures, additional unaffected skills and the paired intervals in the directive. Test whether a witnessed introduction grounds an unfamiliar name, then move the object during uninterrupted play. The longer-term language, social, consolidation and transfer milestones remain open. These trials ran on disposable copies. The [subsequent live rollout](../../docs/observatory.md#relational-planner) enabled relational planning on both residents. The body and harvest control experiments remain separate.

## Physical consequences and the farm

The body experiment uses the original reference policy. A load seed shuffles loads independently of names and locations. With sufficient force an action finishes immediately. Marginal force starts work that accumulates over simulated time. Repeating the action after enough progress finishes it. Choosing another action interrupts it. A depleted body can still move slowly while carrying a load, drop it or consume a portion on the ground when empty-handed. Portion count, digestive material, effort, clock, recovery schedule and cursor survive a checkpoint. No food goal or reward was added. The existing novelty feedback for an observed change still applies to a successful ingestion.

All experimental bodies use an energy reading. Energy can change sensory patterns and how often an exact observation repeats. The unrestricted control still experiences the reading. The observer counts early opportunities only when a portion is physically available, other actions are legal and reserve covers the largest load. Some lifts can already take longer at that point. Work here means completed lifts, including repeats. It does not measure usefulness.

**Natural start.** In 1,800 simulated seconds the restricted copy finished 11 lifts and made 88 consumption attempts without a usable portion at those decisions. The control completed 37 lifts and consumed six portions. Their opportunities differed. The independent schedule derived from the restricted run was empty.

**Separate initial exposure.** All four copies instead started holding a ration. The previously carried object was placed on the vacated tile. There was no instruction, demonstration or automatic ingestion. Each copy consumed the three portions at simulated seconds 0, 2 and 6. All four saw four early opportunities and no later opportunities. The independent copy received the restricted copy's recorded digestive doses regardless of its own actions. This is a replay of intake amounts and times, not a forced energy trajectory.

| World | Choices in 1,800 s | Completed lifts | After second 900 |
|---|---:|---:|---:|
| Restriction | 696 | 20 | 2 |
| No force restriction | 682 | 46 | 28 |
| Independent recovery | 696 | 20 | 2 |
| Material reversal at 900 s | 696 | 20 | 2 |

The three restricted copies had identical action, time, reward and effect traces. There was no measurable planning advantage. Because no portion was available to use after reversal, this run says nothing about whether KEV could adapt to the change. Next vary the environment to give repeated voluntary opportunities throughout the run, with varied reserves and timing. Compare against the same exposure schedule in every arm.

A timing bug made host processing time shorten simulated pulse delays. The table uses reruns after fixing the clock. Earlier held-material runs were discarded. Visible and interference delivery copies and the two free-play copies never chose the listening exercise. The original planner and withheld comparisons were repeated with the timing fix. The earlier exploratory route pilots predate the fix. Disposable probes and held-material runs sample the graph and save every 120 choices plus the end. Other trials can select the same cadence with `--sampled`. Every action is still evaluated and journaled.

```sh
for mode in restricted control reversal
do
  python3 ops/lineage.py trial pre-repack --image kev-resident:study --steps 1000 --seconds 1800 --body "$mode" --load-seed 0 --hold-material ration --save-as "example-$mode"
done
python3 ops/lineage.py trial pre-repack --image kev-resident:study --steps 1000 --seconds 1800 --body independent --load-seed 0 --hold-material ration --recovery-from example-restricted --save-as example-independent
```

**Farm audit.** At farm choice 23,136, eight harvests came from the parent copy. In the following 15,706 choices there were 44 harvests, including 18 one choice after planting. All three ripe harvests had been forecast as failures. The only forecast of a ripe harvest failed. This branch completed none of 125 distant requests that began and ended in its own journal.

**Observation-only farm.** The optional `--observed-farm` condition removes explicit plot IDs from symbols and effects, omits the credit transaction, and exposes the physical amount produced instead of a signed assessment. Local position is still sensed. This changes the effect vocabulary, which may indirectly affect existing novelty feedback. Compare both forecast arms in the same observed world. The `elapsed` variant adds logarithmic time since each prior action at that sensory location to the candidate predictors. A forecast or abstention is recorded before the supervisor acts. These context predictors do not vote on actions.

```sh
python3 ops/lineage.py trial pre-repack --image kev-resident:study --observed-farm --variant context --steps 300
python3 ops/lineage.py trial pre-repack --image kev-resident:study --observed-farm --variant elapsed --steps 300
```

Both copies harvested ten crops at the seed stage. Each made nine correct predictions of zero yield and abstained once. Nine harvests immediately followed planting. The timing model predicted 232 of 293 repeated effects correctly versus 233 of 293 for the ordinary context model. Neither encountered a ripe crop. An all-zero forecast would have been just as useful for yield. A mixed set of physical outcomes and a separate test of behavior are still needed.

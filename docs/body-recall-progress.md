# Physical body and recall experiments

These changes implement early experiments from the [directive](motivated-learning-directive.md). The resident is unchanged. Both experiments are opt-in and use independent checkpoint copies in offline containers.

## Body

The body starts with two material objects. The learner can pick them up, carry them and attempt to consume portions. One initially supplies energy and the other has no energy effect. The simulator tracks energy, a finite digestive store and elapsed time. Digestion gradually restores energy. A failed lift leaves the object in place. Other attempts remain available. There is no added hunger reward or goal. The existing exploration and task feedback still applies.

Use `--body restricted` and `--body control` with `ops/lineage.py trial`. Both copies observe the same kind of energy sensor. The control ignores energy when checking lift force. A fresh checkpoint without a body is needed for each arm. Save outputs and checkpoints under different names.

Use `--seconds` to specify a simulated-time horizon. The run also stops at its `--steps` choice cap. The report records elapsed simulated seconds and its stop reason. A 600-second matched pilot ended at the time limit for both copies after 247 choices. Neither consumed the material or encountered a failed lift. Both had the same recorded action counts, so this pilot does not test adaptation to a physical restriction.

The current model uses fixed experimental material and object loads. Material effects can be changed by the simulator, but there is no scheduled reversal experiment yet. It does not yet implement fluid, health, slow lifting, independent recovery or the full physical environment in the directive. The control does not replay a matched recovery recording. Equal numbers of choices are not equal simulated time, so do not treat these pilot runs as the directive's confirmation test. The recorded pilots used the earlier single-material setup.

## Recall

The `recall` variant indexes earlier role/value observations and retrieves a bounded number with matching values from any stream. Prior symbols and sensor readings become candidate cues on a later observation. The selected memories are recorded with the decision and can be displayed by the observer. The variant does not provide routes or alter task rewards.

The index starts empty when the variant is introduced. For disposable trials, `--history` imports earlier observations from the verified checkpoint's corresponding private journal into the confined worker. The supervisor sends past observations, their original IDs and times, and actions between consecutive observed states. It does not import rewards, results or evaluator state. A read-only temporary journal copy is removed when the trial ends. A 30-choice smoke run produced retrieved evidence on every choice.

Retrieval does not establish whether an old object location is still correct. A historical journal can span multiple lifetimes if it includes a fork marker, so a fork's parent archives are needed to reconstruct earlier ancestors. Retrieved cues and their effect on choices require further validation, and the current version does not implement intention persistence or planning across episodes.

## Pilot results

In a first 300-choice pair, both copies attempted consumption 64 times and completed no deliveries. A no-op consumption was incorrectly assigned a new effect, allowing it to receive the existing novelty feedback. That result is a historical pilot.

After correcting the no-op effect, two additional 300-choice copies each attempted consumption 54 times and completed zero of seven requests. The recall copy completed two of six requests and a reference copy completed three of eight. Each pair started from `pre-repack`. These are single exploratory runs with different action histories and opportunities. They do not establish learning, motivation, improved memory or performance.

A further 300-choice recall run imported the parent journal. It completed one of six requests. Its decision journal included recalled observations during 155 delivery steps. The reference pilot completed three of eight requests. This establishes that past observations reached the experimental decision input. It does not establish that KEV used them effectively or that the results differ reliably.

Two later 300-choice runs compared a shortlist that reserved matches across different roles with the earlier shortlist. Both imported the same history and supplied recorded transitions. The earlier version retrieved an observation containing the requested item in 10 of 167 delivery steps and completed one of six requests. The cross-role version did so in 105 of 248 delivery steps and completed zero of six. The copies encountered different trajectories, so these are diagnostic counts rather than a controlled estimate of improvement. The result highlights a gap between retrieving a relevant sighting and using it to complete a task.

## Remaining work

The new `SharedWorld` provides two separate observations, simultaneous movement, private carried objects, bounded messages and deterministic collision handling. `SharedResidence` connects two independent workers to the world. Each worker observes its own state and can produce a message from ordinary text. Both decisions are made before the world advances. The workers use the existing experience feedback.

The disposable command below starts two workers from verified independent checkpoint copies. Replace the names with locally available private checkpoints. It writes the action trace to standard output and, with `--save-as`, a private shared checkpoint and journal under `data/childhood/checkpoints`. `--resume shared-example` continues that shared world into another new checkpoint name. Each learner runs in a separate confined subprocess inside an offline container.

```sh
python3 ops/lineage.py shared-trial pre-repack resident-7k --steps 30 --save-as shared-example > shared-example.jsonl
python3 ops/lineage.py shared-trial pre-repack resident-7k --steps 30 --resume shared-example --save-as shared-next > shared-next.jsonl
```

A 12-step smoke run sent one message, `stone`, from one learner. The other learner sent none. This demonstrates an output path and does not show that the message improved the other's behavior. A four-step run saved separate learner snapshots and the shared world, then a second run resumed it to tick eight. A separate stop check saved cleanly at tick ten of a planned 30-step run. The action journal and snapshots carry checksums. Short-term state within a worker resets at restart.

The shared runner also supports `--messages silent`. In a 100-step silent pilot, one copy produced 15 messages and the other produced one. None was delivered. During the first 100 steps of the intact-message run from the same two parents, the copies emitted 68 and 64 messages. Many followed the other's previous message and repeated `stone`. This world does not yet provide a cooperative objective, so differences in behavior cannot establish helpful communication. The repetition is retained in the trace so later communication work can measure it.

For a paced read-only display, start a shared trial with `--feed --pace 2`, then start the observer with `docker compose -f docker-compose.yml -f docker-compose.farm.yml -f docker-compose.shared.yml up -d --no-deps observer`. The shared view appears at `/shared/` on the existing observer. The shared feed volume is created when the trial starts. The observer needs a rebuilt image after these changes. A 300-step live run started from `pre-repack` and `resident-7k`. The two copies share ancestry and have separate learner processes. The farm continues independently. This trial currently saves at its clean end rather than at intervals. Communication controls, richer objects and bodies remain open.

Continue with predeclared matched physical conditions, equal simulated-time horizons, direct observation of whether relevant evidence was used, persistent intentions, prospective planning and the two-learner environment. The larger confirmation protocol and the communication, body and transfer milestones in the directive remain open.

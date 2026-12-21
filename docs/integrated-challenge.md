# Integrated room challenge

The room gives KEV a word cue, two visual marks and its own position. To complete the task it must activate the switch at one end, open the door at the other, select the cued mark, and return to the switch. It can move left or right, interact, or wait. Selection uses left and right after the door requests a choice. Each action has a small cost and episodes end after 32 actions. The room owns the target identity and returns only observations and reward.

The experimental adapter supplies the center patches of two known visual regions, the cue's learned text activations, the position and observable switch, door and carrying states. It also supplies the most recent feedback message. The existing action-value learner chooses actions and updates from the consequences. Sensory encodings for repeated visual-cue pairs are cached. The same sensory prototypes and learned policy are copied into the prior and frozen learners at the source checkpoint.

The second room widens the corridor, reverses movement and swaps mark positions while preserving the cue meanings. The relevant-history learner continues learning. A frozen copy, a fresh learner and a learner trained for the same number of episodes with a different vocabulary receive the same 40 target episode seeds. These comparisons use each policy's own exploration and action history. The unrelated learner's source room is structurally similar. Results combine changes to corridor width, controls and arrangement, so they do not isolate any individual cause.

## Corrected diagnosis

The [pilot](../experiments/integrated-challenge/pilot.json) and [first diagnosis](../experiments/integrated-challenge/diagnosis.json) are historical. Checkpoint copies shared mutable action weights, allowing earlier arms to change later ones, including the frozen control. Disregard comparisons between those arms. Snapshot and restore now each copy the nested weights.

The [isolated joint rerun](../experiments/integrated-challenge/isolated-joint.json) uses seeds 0–4, 1,000 source episodes each and 40 adaptive trials per condition. Successes were 114/200 unchanged, 113/200 with swapped marks, and zero for each of reversed controls, wider room and combined changes. The earlier 5/200 on swapped marks was misleading. Mark order already varies during training.

## Learning paths from consequences

The experimental planner reuses KEV's sensory model IDs, observable state and decision interface. Each action links the current observation to the next. Positive terminal feedback marks a destination. A timeout provides no next observation. The policy searches for the shortest known path to success or explores a nearby unknown action. It receives neither a route nor a signal that controls changed.

When an outcome exactly matches a different action's unique prediction, the planner tests whether the two predictions differ in one field and both change it. It can then exchange those actions elsewhere where their old effects match. Numeric effects use differences and categorical effects use before/after pairs. Direct observations supersede predictions. These are designed rules for learning and planning. The routes, affected field and action pair come from experience.

## Paired trials

The [planning results](../experiments/integrated-challenge/planning.json) cover seeds 0–19. Each trained policy received 1,000 source episodes. Each condition started independently and received the same 40 trial seeds per training seed. The final column uses 40 further episodes per seed with learning disabled. Source and frozen controls stayed frozen throughout evaluation. The first ten trials are included in the first 40.

| Condition | First ten / 200 | All trials / 800 | Frozen follow-up / 800 |
|---|---:|---:|---:|
| Original room | 200 | 800 | 800 |
| Reverse movement | 200 | 800 | 800 |
| Swap marks | 200 | 800 | 800 |
| Wider room | 32 | 533 | 783 |
| All changes | 26 | 525 | 774 |
| All changes, local corrections only | 0 | 1 | 18 |
| All changes, frozen source | 0 | 0 | 0 |
| All changes, fresh planner | 0 | 14 | 60 |
| All changes, resampled source vocabulary | 15 | 285 | 447 |
| All changes, joint action values | 0 | 0 | 0 |

The local control uses the same planner checkpoint with sharing switched off during adaptation. Resampled vocabularies can overlap. The wider room alone accounts for much of the initial difficulty. Combined success varied from 22 to 30 out of 40 per seed. The frozen follow-up tests retention on new starts in the same room. Episodes within a training seed share a policy.

## Repeated changes

In the [reversal test](../experiments/integrated-challenge/reversal.json), ten additional seeds (20–29) each kept a single policy through four 40-episode blocks in the wider room with swapped marks. Movement alternated between reversed and original. Successes were 268, 395, 397 and 396 out of 400. Each block recorded ten total remappings. This tests repeated adaptation within a familiar task family.

The planner assumes stable observable effects, treats positive terminal outcomes alike and stores at most 2,048 transitions. Once full it can correct existing entries but cannot add new ones. A local change can still cause an incorrect global correction. A useful next test changes controls in only one context and measures damage elsewhere. The adapter supplies structured observations and this offline experiment leaves the live panel and default learner unchanged. These results do not establish general intelligence.

## Reproduction

Run inside the restricted offline project container with the repository mounted read-only.

```sh
python -m examples.challenge_diagnose
python -m examples.challenge_planning
python -m examples.challenge_reversal
python -m unittest discover -s tests
```

The diagnosis command also emits other representations and traces. The isolated joint file keeps only the joint counts.

## Conflicting contexts

The synthetic [context conflict experiment](../examples/context_conflict.py) gives the planner two observable rooms with identical action effects. It then reverses actions only in the first room and supplies one changed observation. With shared corrections, all six recorded predictions in the changed room become correct, while all six in the unchanged room become incorrect. With local corrections, one prediction in the changed room is correct and all six in the unchanged room remain correct.

This deliberately small test demonstrates a failure of the current sharing rule. Future work should learn when a correction applies using repeated observations across contexts and compare against both controls. This experiment measures transition predictions, rather than task completion.

## Sharing corrections by observed context

The optional `TransitionPolicy(..., scoped=True)` got 6/6 in each room on the single-observation test. It initially shares across values of the affected field while requiring every other field to match. Two distinct examples of the same reversal allow combinations of the values seen in those examples. A different direction replaces that evidence. See the [illustrated explanation](how-kev-learns.md) for the assumptions.

The [paired experiment](../examples/challenge_scope.py) trained one planner per seed (30–39) for 1,000 original episodes. Each condition received an independent copy, 40 learning episodes and 40 fresh frozen probes per seed. In the conditional room one visible word reverses movement and the other preserves it. The evaluator sets this rule privately. The combined room widens the corridor, swaps marks and reverses all movement. All arms use the same episode seeds and 32-action limit. The [per-seed data](../experiments/integrated-challenge/scope.json) records successes and attempts in that order.

| Room and measure | Global | Scoped | Local |
|---|---:|---:|---:|
| Conditional during learning | 400/400 | 352/400 | 226/400 |
| Conditional frozen, reversed | 42/207 | 178/207 | 45/207 |
| Conditional frozen, unchanged | 155/193 | 193/193 | 193/193 |
| Combined during learning | 274/400 | 194/400 | 0/400 |
| Combined frozen | 392/400 | 384/400 | 0/400 |

Global sharing can repair a mistake during an episode and still fail to retain both rules. Scoped sharing improved conditional retention but slowed adaptation. Global remains the default. This test uses familiar words and layouts. A harder case would require a conjunction of cues or information remembered across observations.

Reproduce inside the restricted container with `python -m examples.context_conflict` and `python -m examples.challenge_scope`.

## Choosing how far to share a correction

The [adaptive trial](../examples/challenge_adaptive.py) gives KEV three copies of one trained map. Each predicts the result of the action KEV actually took. Before updating any copy, the selector scores an exact prediction as zero loss, an unknown as half and a mistake as one. It keeps the latest 32 observations where losses differ. The lowest total wins, with the current map retained on ties and global sharing used initially. Every copy then learns from that same action. Only the selected map plans. No room label, control setting or future reward enters the selector.

The [raw results](../experiments/integrated-challenge/adaptive.json) cover seeds 40–59, each with 1,000 source episodes. The combined test starts from an independent source copy. The following three blocks share one continuous policy per arm and seed. Each cell shows successes during 800 learning trials followed by successes on 800 new frozen probes. The 32-action limit stays fixed. Each arm gets the same starts but chooses its own actions.

| Room | Global | Scoped | Local | Adaptive |
|---|---:|---:|---:|---:|
| Wider, swapped, reversed | 525 / 767 | 400 / 697 | 0 / 0 | 525 / 767 |
| Cue determines controls | 800 / 392 | 709 / 752 | 408 / 454 | 800 / 800 |
| All controls reversed | 800 / 800 | 734 / 765 | 99 / 154 | 783 / 800 |
| Cue determines controls again | 800 / 386 | 744 / 738 | 284 / 373 | 800 / 756 |

The selector ended the first conditional block on scoped sharing in all 20 runs, switched to global in all 20 by the next checkpoint and returned to scoped in 19. All 44 final frozen failures came from three seeds. Seed 55 stayed global at every episode start in the last block and completed 19/40 probes. Seeds 52 and 53 finished on scoped sharing but still missed 11 and 12 probes. Choosing a strategy alone cannot guarantee an accurate map.

The selector uses up to three times the transition storage and updates three maps. It scores only actions actually taken, so bad predictions on unexplored paths can go undetected. The window, scoring, starting preference and three options are programmed. These trials show adaptation within one room family. The default and live worker remain unchanged. Run `python -m examples.challenge_adaptive` in the restricted container to reproduce.

## Discovering which observations distinguish conflicting rules

The experimental `LearnedScope` uses one transition map. When two actions appear to exchange effects, it records the surrounding observations and the direction of the exchange. For each action pair, state length and affected field, it retains the last exchange in each of up to 32 distinct contexts. It compares examples with opposing directions. A usable set of clues must distinguish every conflicting pair. The learner tries zero, one and two fields in order. With no conflicts it shares globally. With several equally good candidates it takes the first in field order. The original fallback requires every surrounding field to match.

The extension (`extend=True`) replaces that fallback. It repeatedly chooses the field separating the most unresolved conflicts until all are covered. This avoids exhaustively searching larger combinations. It can select redundant or coincidental clues. It uses exchange events only, so evidence can become stale and the affected field itself cannot serve as a clue.

Each seed gets 1,000 source episodes, followed by 40 learning and 40 frozen episodes per block. Scores below are learning and frozen successes respectively. Each arm starts with the same source map. The previous adaptive planner maintains three maps. The evaluator determines movement direction from the parity of the named binary signals. No parity operation or clue indices are supplied to the policy.

| Test | Previous adaptive | Learned fields | Extended search |
|---|---:|---:|---:|
| Word and mark order, 800 trials per phase | 797 / 568 | 800 / 800 | — |
| Wider room with global reversal and swapped marks, 800 | 528 / 763 | 528 / 763 | — |
| Word alone, 800 | 800 / 800 | 800 / 800 | — |
| Then global reversal, 800 | 779 / 800 | 800 / 800 | — |
| Then word and mark order, 800 | 798 / 415 | 800 / 800 | — |
| Word and independent signal, 400 | 400 / 267 | 400 / 400 | — |
| Word, mark order and independent signal, 400 | 400 / 286 | 339 / 367 | 400 / 400 |

The [first cohort](../experiments/integrated-challenge/fields.json) used seeds 60–79. Its final three blocks share one policy per arm and seed. The word and mark order also determine the target side. To separate those factors the [second cohort](../experiments/integrated-challenge/fields-check.json) used seeds 80–89 and an extra visible bit randomized separately from target and layout. The learned indices changed from 0 and 2 (visual and text IDs) to 2 and 10 (text and extra bit) in every run. The [three-clue development cohort](../experiments/integrated-challenge/fields-three.json) used seeds 90–99. After seeing the two-field fallback fail, we developed the extension on those seeds.

A [fresh replication](../experiments/integrated-challenge/fields-replication.json) on seeds 100–109 yielded 396 / 274 for the previous adaptive planner, 337 / 349 for the two-field search and 400 / 400 for the extension. The extension selected indices 0, 2 and 10 on all ten seeds. These are familiar binary combinations in the same deterministic simulator. The tests measure retention on new starts. They leave unseen combinations, noisy observations, larger worlds and transfer to different tasks open. The live worker and default planner are unchanged.

Reproduce in the offline sandbox with the following commands.

~~~sh
python -m examples.challenge_fields
python -m examples.challenge_fields_check
python -m examples.challenge_fields_check --triple
python -c 'from examples.challenge_fields_check import run, json
print(json.dumps([run(seed, triple=True) for seed in range(100,110)], indent=2))'
~~~

## Growing and reusing a context model

The three-map selector remains a comparison. The experimental agent accepts `representation='dynamic'` for a single LearnedScope map. Its default search can add fields until the observed conflicts are covered. A conflict differing on just one field forces that field into the solution. When more than two fields are forced, skip the small subset search and cover remaining conflicts greedily. New evidence can also shrink a rule. Historical comparisons explicitly retain the earlier settings.

Each rule can now retain as many distinct witnesses as the map's configured entry limit (default 2,048). The number of rules is separately bounded by that limit. These are storage limits, and comparing witness pairs can become expensive. The search only considers supplied fields and recognized exchanges of two action effects. It does not invent new learning algorithms.

The [transfer experiment](../examples/context_transfer.py) supplies a simple controlled test. A button reverses in the all-zero case. Changing any one relevant bit restores the original effect. An additional observation changes all irrelevant bits together without restoring the original effect. The learner gets no list of relevant fields. The exact contrasts make this an especially favorable test. An exported model selects the learned fields from a state of the same layout. It is a snapshot and does not include the action map.

A separate naming task assigns shuffled labels to the zero and single-bit patterns and teaches each once. It then changes all distractors and tries to retrieve each label using the exported representation. The learner has seen each relevant pattern before. The evaluator intentionally makes the same fields useful in both tasks. This measures reuse under nuisance changes, with no claim of autonomous task selection, unseen combinations or language acquisition.

Across seeds 110–119 and 1, 4, 8, 16, 40 and 64 relevant fields, the learner recovered the exact subset in 60/60 runs. [Label retrieval](../experiments/integrated-challenge/context-transfer.json) scored 1,390/1,390. Random same-size projections scored 6/1,390. Full observations and all varying source fields both scored zero because exact keys changed. A [room regression](../experiments/integrated-challenge/dynamic-room.json) on replication seeds 100–109 retained 400/400 learning and 400/400 frozen successes.

Run in the offline restricted container.

~~~sh
python -m examples.context_transfer
python -c 'from examples.challenge_fields_check import run,json
print(json.dumps([run(i,True,True) for i in range(100,110)],indent=2))'
~~~

## Choosing and combining models without task boundaries

The [online selector](../pattern_lab/model_reuse.py) keeps 48 labeled experiences. On each new observation it predicts before feedback. It finds pairs of recent examples with different labels and scores each available projection by how many distinct patterns of disagreement it separates. Squared coverage divided by field count favors useful combinations while charging for width. It selects parts until no remaining part helps, then runs those parts to construct a lookup key. Latest feedback wins for repeated keys. Unselected parts remain available. The selector receives no task ID or change signal.

The [experiment](../examples/model_reuse.py) trains five two-field projections through the earlier control exercise, using 12 transition observations per projection. It shuffles the models and gives the selector access to individual fields too. Ten seeds (120–129) each see four consecutive blocks of 96 labeled examples and 64 frozen probes. The same 12 random bits and a constant position field are available throughout. Each block assigns a new random permutation of labels to combinations of target bits, including the return to the first pair. Thus the return tests reuse of a representation and requires learning the current names. Every learner receives the same stream. The fresh arm starts without source models and continues across all four blocks.

| Frozen correct out of 640 | Models plus individual fields | Individual fields only | Models only |
|---|---:|---:|---:|
| One familiar pair | 640 | 640 | 640 |
| Two familiar pairs together | 605 | 605 | 605 |
| Two fields outside the source models | 640 | 640 | 11 |
| First pair with new names | 640 | 640 | 640 |

The mixed selector finished with exactly the relevant fields in all 40 blocks. In eight of ten combination runs it selected both earlier models. Twice it used one model and two individual fields. All ten unfamiliar blocks ended with individual fields alone. All ten returns selected the original pair again.

The [raw results](../experiments/integrated-challenge/reuse.json) list correct predictions during the first 32, next 64 and final 64 frozen examples in order. Adaptation was slow. In the first 32 examples after switching to two pairs the mixed selector got only 13/320 correct versus 14/320 for individual fields. Old labels stay in the window and unseen projected keys have no prediction. These trials demonstrate switching and composition but show no frozen accuracy advantage over learning from individual fields. They use direct labels and a shared input layout. The selector is offline, and computing pairwise differences grows quadratically with memory length.

Run `python -m examples.model_reuse` in the restricted container to reproduce.

## Detecting changes and recalling earlier mappings

The [adaptive memory](../pattern_lab/model_reuse.py) starts with the same 48-example learner. After at least 14 correct predictions in the last 16 it trusts the current model combination and label table. It can fill unseen keys up to the window size. For known keys it waits for more evidence before changing a label. Three contradictions within a five-observation check archive the mapping and restart learning from the pending observations. An isolated disagreement is discarded when the check expires. Three consistent disagreements for the same key without intervening correct feedback can also revise that key locally if the third arrives outside a pending check.

The archive holds up to eight mappings in memory. During relearning, after five or more examples, exactly one archived mapping must explain every current example to qualify for recall. Recall copies the mapping so further changes cannot edit the stored version. The learner never receives a task boundary, task name or feedback on frozen trials. These thresholds are engineering choices. This experiment does not persist memory across process restarts or run idle consolidation.

The [paired experiment](../examples/memory_transfer.py) repeats the earlier four blocks, brings the exact original labels back in block five, and corrupts every eleventh training label starting at the first in block six. The evaluator always scores against clean labels before providing feedback. Each block has 96 labeled and 64 frozen observations per seed. Seeds 120–129 repeat the original streams and 130–139 extend them. Each arm gets identical data. The no-archive arm retains the same change detector and noise handling. In one seed block four already used the original mapping by chance.

| First 32 predictions per seed, 640 total | Fixed window | Change detection without archive | With archive |
|---|---:|---:|---:|
| First pair | 532 | 532 | 532 |
| Two pairs together | 31 | 317 | 317 |
| Unfamiliar fields | 49 | 509 | 509 |
| Familiar fields with shuffled names | 106 | 524 | 527 |
| Original names restored | 151 | 539 | 564 |
| Isolated incorrect feedback | 456 | 640 | 640 |

The [full results](../experiments/integrated-challenge/memory-transfer.json) include the next 64 predictions and 64 frozen probes separately. After the two-pair block, frozen performance was 1,211/1,280 fixed versus 1,276/1,280 in both adaptive arms. After isolated noise it was 619/1,280 versus 1,280/1,280. Each other frozen block reached 1,280/1,280 in every arm.

Change handling accounts for most of the improvement. The archive added 25 correct early predictions when original names returned. These are short deterministic tasks with direct feedback and deliberate spacing between corrupted labels. Bursts of noise could trigger false changes. A trusted table at capacity cannot add new keys, and a new task producing only unseen keys may escape contradiction detection. The thresholds and the archive's value under longer, noisier streams remain open questions.

Run `python -m examples.memory_transfer` in the restricted container to reproduce.

## Estimating how long to tolerate contradictory feedback

The optional CalibratedMemory keeps a copy of a trusted mapping when a known prediction first fails. It continues checking the old mapping against incoming feedback even if the main learner has started over. Two consecutive matches end the check. The learner records how many misses preceded that recovery, including unknown keys. At 16 misses it records zero instead, treating the discrepancy as persistent. It requires one more contradiction than the largest recovered count in its last 16 checks, with a floor of three. The pending observation window allows two additional steps. This changes the threshold for restarting the whole mapping. The separate rule for revising a single key stays fixed.

The [benchmark](../examples/memory_calibration.py) uses seeds 140–159. Two of four bits determine a label whose meaning rotates every block. Six blocks each contain 112 labeled observations and 32 frozen probes. The learner receives no change signal. During noisy runs three bursts per block shift feedback by one label, exactly mimicking the next convention. Scoring always uses clean labels before learning. The first 16 observations of each block are free of corruption. After inspecting the initial results we added a fixed seven-contradiction comparison and a longer burst condition. Seven exceeds every short burst by design.

| Feedback | Threshold | During learning / 13,440 | First 16 after changes / 1,600 | Frozen / 3,840 | Restarts |
|---|---|---:|---:|---:|---:|
| Clean | 3 | 12932 | 1173 | 3840 | 100 |
| Clean | 7 | 12627 | 868 | 3840 | 100 |
| Clean | Adaptive | 12932 | 1173 | 3840 | 100 |
| 3–6 wrong | 3 | 9451 | 796 | 3302 | 234 |
| 3–6 wrong | 7 | 12627 | 868 | 3840 | 100 |
| 3–6 wrong | Adaptive | 11398 | 739 | 3655 | 128 |
| 7–10 wrong | 3 | 8499 | 741 | 3067 | 132 |
| 7–10 wrong | 7 | 8745 | 704 | 3060 | 116 |
| 7–10 wrong | Adaptive | 9652 | 570 | 3232 | 78 |

The first-16 column is included in the learning total and excludes initial training. The adaptive version matched the faster fixed rule on clean inputs and led on longer bursts overall. It lost to seven on short bursts and reacted slowest immediately after real changes in both noisy conditions. There were 100 true changes across seeds. The 78 restarts with longer bursts illustrate why fewer restarts alone cannot establish improvement. We did not classify individual restarts as true or false. The maximum recovered count can make one unusual incident influential for many subsequent checks.

Run `python -m examples.memory_calibration` in the offline restricted container. [Per-block scores and peak thresholds](../experiments/integrated-challenge/calibration.json)

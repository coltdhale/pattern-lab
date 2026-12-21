# Integrated room challenge

The room gives KEV a word cue, two visual marks and its own position. To complete the task it must activate the switch at one end, open the door at the other, select the cued mark, and return to the switch. It can move left or right, interact, or wait. Selection uses left and right after the door requests a choice. Each action has a small cost and episodes end after 32 actions. The room owns the target identity and returns only observations and reward.

The experimental adapter supplies the center patches of two known visual regions, the cue's learned text activations, the position and observable switch, door and carrying states. It also supplies the most recent feedback message. The existing action-value learner chooses actions and updates from the consequences. Sensory encodings for repeated visual-cue pairs are cached. The same sensory prototypes and learned policy are copied into the prior and frozen learners at the source checkpoint.

The second room widens the corridor, reverses movement and swaps mark positions while preserving the cue meanings. The relevant-history learner continues learning. A frozen copy, a fresh learner and a learner trained for the same number of episodes with a different vocabulary receive the same 40 target episode seeds. These comparisons use each policy's own exploration and action history. The unrelated learner's source room is structurally similar. Results combine changes to corridor width, controls and arrangement, so they do not isolate any individual cause.

## Pilot result

Five seeds received 1,000 source training episodes each. Frozen evaluation in the original room succeeded on 104/200 episodes. All four target arms succeeded on 0/200 episodes each. The fresh arm opened the door on 4/200 and acquired an object on 2/200. The unrelated arm opened the door on 1/200. The prior and frozen arms opened no doors in their 200 target episodes.

These observations show a failure to transfer in this combined change, not a conclusion that any single capability cannot transfer. Original-room evaluation was uneven, ranging from 1/40 to 29/40 successes. Every target action sequence is capped at 32 steps. The saved first-episode traces contain each observation, selected action, action values, consequence and reward. The experiment does not yet include a live participant, free-form communication or learned planning. The panel's existing room remains the earlier, smaller experiment.

Run in an offline restricted container with `python -m examples.integrated_challenge --episodes 1000 --seeds 5`. The [pilot data](../experiments/integrated-challenge/pilot.json) includes all seed scores and traces. A scripted environment test verifies that a successful path exists under the room rules.

## Isolating the failure

Five seeds were trained for 1,000 source episodes. Copies of each checkpoint then received 40 learning episodes under each change independently. The joint model completed 114/200 unchanged trials, 0/200 with reversed controls, 0/200 in a wider room, 5/200 with swapped marks, and 0/200 with all three changes. Door openings were 152, 15, 7, 49 and 1 respectively. Controls were cloned before each condition. Traces are in [diagnosis.json](../experiments/integrated-challenge/diagnosis.json).

A candidate fix lets action values share individual observed features and pairs of features. It uses the same update rule and reward. This factorized policy completed 0/200 even in the unchanged room, and 0/200 in each changed condition. The existing independent-feature policy also scored 0/200 in all conditions. These are failed attempts to improve the benchmark. They are available as explicit experimental representations. The default policy remains joint. The feature model cannot yet be treated as a solution.

During this investigation, the experiment's sensory cache was corrected to separate learning from frozen observations. This prevents an observation first encoded without learning from suppressing a later learning update. The reported comparisons were rerun after that change. The core obstacle remains: sparse terminal feedback must assign credit to several action decisions, and the joint state policy does not reliably reuse action effects in new states. These data motivate testing a learned transition model and action planning, evaluated against the same traces and action budgets.

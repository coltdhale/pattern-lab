# Continuous workshop

Each seed begins with an empty in-memory sensory database, an empty transition map and an empty arithmetic graph. The same agent handles six unannounced task changes in order. A new episode resets the objects and step counter. The learner keeps its state. On every step it sees an image and cue, issues an action and a numeric forecast (or abstention), receives the consequences, and updates before choosing again. No phase turns learning off. The evaluator counts early exploration, wrong choices, timeouts and abstentions. The length of each condition is an experiment budget. The policy receives no episode index, task name, hidden target or operation name.

## Starting equipment

The room gives two fixed glyph regions, four possible actions, the observation format, and positive or negative outcomes. Its planner knows how to explore and search observed transitions for a route to a successful terminal outcome. The sensory code knows how to convert text into UTF-8 bytes and image patches into vectors, match prototypes, and propose recurring byte pairs. It starts with no stored words or meanings. The cue field is explicitly marked as text. The adapter sorts its distinct text activations into a state tuple; the policy has no explicit word-order parser and receives no previous cue in that tuple. A byte chunk can preserve local order. This run sends every observation, including repeats, through sensory learning. Earlier room benchmarks cached encodings for identical scenes.

The arithmetic controller gets two named numeric ports, an operator library, bounded candidate search and rules for scoring and confirmation. It selects its operands and operators from outcome feedback. Arithmetic and navigation share a clock but have separate inputs, outputs and feedback. Answering the meter does not steer the agent or improve its reward. These outputs are actions and numbers. They are not generated sentences. The live web engine has a separate integration test that submits a new visual label, observes an output learned from earlier observations, and verifies that the new pairing was also stored on that same observation ID.

## Tasks and scoring

- **Ground an instruction in consequences.** A two-word instruction combines a noun for a glyph and a verb for choosing that glyph or its opposite. The learner initially encounters only three of the four combinations. The simulator shuffles object positions and uses different invented cue assignments per seed.
- **Use a previously withheld combination.** The fourth combination appears among the original three with continuing feedback. Its first occurrence measures immediate transfer; later scores include learning directly from it.
- **Seek information.** The two objects start covered. The agent can inspect with the interact action, then use the revealed image and cue to choose. Guessing immediately can also succeed.
- **Remember an instruction.** Inspection now removes the cue just as it reveals the objects. The same visible post-inspection state can require opposite answers depending on the earlier cue.
- **Revise a successful action.** Objects become visible again but left and right selection effects reverse. A wrong choice ends the episode. Then the familiar controls return. The system gets the same regular feedback throughout.
- **Track a changing physical relationship alongside every decision.** The meter changes from product to difference to quotient, then back to product. Both output choices precede feedback. Every meter error and abstention counts. The random-action control gets the same hidden goal and object layout per episode, with independent action draws and the same four-step deadline.

## Evidence

12 fresh seeds, 64 episodes per condition. Early and late columns pool the first and last 16 per condition per seed.

| Condition | Successful choices | Random successes | Early | Late | Correct meter readings / actions |
|---|---:|---:|---:|---:|---:|
| three combinations | 562/768 | 362 | 93 | 179 | 907/1003 |
| fourth combination added | 733/768 | 368 | 170 | 191 | 827/827 |
| covered objects | 567/768 | 361 | 137 | 138 | 1026/1134 |
| cue disappears on inspection | 400/768 | 353 | 101 | 103 | 938/938 |
| reversed controls | 15/768 | 372 | 0 | 2 | 639/768 |
| original conditions return | 751/768 | 372 | 184 | 188 | 756/768 |

4 fresh seeds, 256 episodes per condition. Early and late columns pool the first and last 16 per condition per seed.

| Condition | Successful choices | Random successes | Early | Late | Correct meter readings / actions |
|---|---:|---:|---:|---:|---:|
| three combinations | 960/1024 | 471 | 33 | 64 | 1076/1108 |
| fourth combination added | 1008/1024 | 470 | 54 | 64 | 1045/1045 |
| covered objects | 781/1024 | 477 | 49 | 52 | 1566/1602 |
| cue disappears on inspection | 532/1024 | 475 | 35 | 42 | 1359/1359 |
| reversed controls | 0/1024 | 470 | 0 | 0 | 981/1024 |
| original conditions return | 1024/1024 | 492 | 64 | 64 | 1020/1024 |

On first exposure to the withheld combination, the short cohort succeeded on 8/12 seeds. Subsequent high scores include direct reinforcement and cannot establish compositional language understanding. The disappearing cue gives the decision policy a partially observed problem. Active sensory learning alone does not give that policy a usable memory of the earlier instruction.

The planner's update skips all nonpositive terminal transitions because the original navigation task used timeouts that censored the successor. In this task an explicit wrong selection also terminates. Consequently the planner can retain a previously successful edge after direct contradictory feedback and keep executing it. Returning to the original controls restores high performance. A discriminating follow-up would pass explicit failure and timeout as separate outcomes and measure recovery as well as retention of the original mapping. The longer cohort used fresh seeds, so changes in aggregate rates across cohorts do not isolate exposure length.

Run the two commands below in the project's restricted container. The JSON lines contain per-seed counts, first-use and inspection counts, sensor and graph sizes, and sample action/forecast/consequence traces for seed 500.

```sh
python -m examples.continuous_workshop
python -m examples.continuous_workshop --first 520 --seeds 4 --episodes-per-task 256
```

[Main series](results.jsonl) and [long exposure series](longer.jsonl).

# Arithmetic in the switch-and-object room

48 independent learner starts, 59,520 bounded episodes, 4,800 additional numerical probes. Seeds 420–443 request the full calculation every time. Seeds 444–467 mix three calculations. Each learner receives 1,000 navigation training episodes in a five-position room. Six subsequent blocks of 40 cover familiar evaluation, transfer before learning, adaptation, transfer after learning and two dependency controls. The three final arms replay the same episode seeds against the same frozen navigation policy. Source and transfer blocks reuse a small vocabulary and two glyphs. These are repeated trials in one family of worlds.

## What gets learned

The evaluator assigns six anonymous numeric ports and generates signed nonzero inputs. It exposes one output channel at a time in dependency order during calibration. It never passes an expression or operand indices to the learner. On each channel, KEV predicts readings with absolute value, addition, subtraction, multiplication and division over raw ports and previously confirmed definitions. It selects a unique lowest-error expression after at least eight observations, then checks it on 32 later readings. Its operands can themselves be learned nodes. Search is budgeted. Product and quotient support dimensionless arithmetic, scaling, and same-unit cancellation for division; unsupported compound dimensions and denominators spanning zero produce abstentions. The room uses dimensionless values and exact numeric feedback.

For seed 420 the graph found a product on k and m, a quotient on k and f, their sum, an offset by e, and two successive scale operations on a and g. On a held-out room panel those six steps evaluated to −420, 6, −414, −435, −6,525 and −450,225. The evaluator's target was −450,225. New probes sample magnitudes up to 90 following calibration at up to 12.

In the mixed-request series, each learner sees three arbitrary cue IDs interleaved across 128 labeled calibration examples. For each cue, each stored calculator earns one point per correct outcome and loses one per miss. A unique positive leader supplies the next answer; ties and unfamiliar cues abstain. The evaluator requests a quotient, an offset subtotal or the final value. The mapping from cue to graph node is learned. The experiment supplies the request event, output port, cue boundaries, stage order and available operations. Neither the operator library nor the decision to consult the graph at this point emerges from navigation. The graphs stay frozen during the room series. The final-only control uses the same one-step search for up to 96 examples with no intermediate channels. It has a smaller total calibration allowance, and its candidate family cannot express this target directly.

## What a room episode does

1. A Python simulator draws the target glyph, left/right arrangement and starting square. The agent sees a tiny character image, an invented word, position, switch/door/carry indicators and textual feedback. A supplied sensor adapter reads learned activation IDs at two known glyph centers. The navigation policy sees the resulting state tuple. The evaluator alone knows the target and reward rule.
2. The agent picks left, right, interact or wait. During training it records state/action/successor transitions. Its planner searches the learned map for a route to a previously successful terminal transition, otherwise exploring unknown transitions. This is a finite simulator with a 32-action cutoff. The goal, actions, map search and termination conditions are supplied.
3. The agent must activate the switch at one end, open the door at the other, select the indicated glyph and return the object. At selection the adapter passes numeric readings to the arithmetic graph. A wrong number or abstention ends the episode. A correct number allows normal glyph selection. The graph cannot steer the agent to the door. Navigation receives transition feedback including a positive terminal reward on completion.
4. The transfer room widens from five to seven squares, reverses horizontal movement and swaps glyph positions together. Only the adaptation block updates the navigation policy. Sensor outputs are cached by image, cue and learning flag. The panel and lock request are supplied as structured data, not extracted from the glyph image. This runner operates in a network-isolated container and does not update the live web panel.

## Outcomes

| Whole-room completions | Full-expression lock | Mixed-request lock |
|---|---:|---:|
| Familiar frozen room | 960/960 | 960/960 |
| Changed room before adaptation | 0/960 | 0/960 |
| During 40 adaptation episodes per seed | 628/960 | 620/960 |
| Changed room after adaptation | 942/960 | 916/960 |
| Same evaluation with learned product disabled | 0/960 | 310/960 |
| Same evaluation calibrated on final reading alone | 0/960 | 0/960 |

All 4,800 independent numeric probes were correct with the full graphs. Disabling the product left 762/2,400 mixed probes correct because the quotient pathway still worked. It left zero full-expression probes correct. In the room the intact graph had zero numeric rejections in either cohort. Differences between cohort totals cannot isolate the effect of routing because they use different seeds.

## Problem log and follow-up experiments

- **No transfer on first exposure.** Across 1,920 pre-adaptation episodes the agent never opened the door. Arithmetic was never called. Test width, movement reversal and glyph relocation separately on identical snapshots. Record the first transition where predicted and observed effects disagree.
- **Recovery is uneven.** After adaptation the mixed cohort opened 941 doors, acquired 929 objects and finished 916 episodes. Its weakest seed finished 24/40. Replay those failures with individual stage traces and test whether remembering alternative action effects improves recovery.
- **Hidden intermediate steps remain a barrier.** No final-only run learned a definition. Test a bounded search over latent subexpressions, with equal compute budgets and held-out outcomes, against the current staged curriculum. Track candidates retained and computation per confirmed node.
- **Timing and context are supplied.** Routing learned the requested expression when an explicit cue and request were available. Test optional calculator invocation with an observationally identical no-lock control, a cost for needless invocation, and unreliable cues. Measure unnecessary calls, missed calls and successful completions together.
- **Numerical robustness remains open.** Calibration has exact outcomes, fixed semantics and nonzero divisors. Test noisy measurements, near-zero divisors, unrelated distractor channels and request remapping before enabling this on a live stream.

## Reproduction and evidence

Run `python -m examples.arithmetic_room` and `python -m examples.arithmetic_room --first 444 --routed` in the project's restricted container. Each emits one JSON record per seed with graph definitions, independent probe counts and episode stage totals. The original fixed-request file also includes seed 420 action-by-action examples. [Fixed-request records](series.jsonl) and [mixed-request records](routed.jsonl).

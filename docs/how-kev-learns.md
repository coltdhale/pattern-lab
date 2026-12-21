# How KEV learns

Imagine borrowing two bicycles. One has a gear lever that shifts up when you push it. On the other bike the same push shifts down. After one surprising ride, what should you remember? The answer depends on whether the difference comes from the bike, the gear you were in, or something else. That question connects KEV's original pattern experiments to its current planner.

## From a dot to a useful pattern

Think of a doorbell wired to a lamp. When the detector recognizes something, the lamp lights up. KEV can record the lamp's ID. A stream like `7, 12, 7, 12` could mean two detectors fired in that order twice. The numbers are names. Detector 12 needn't be stronger than detector 7.

The original digit experiments looked for recurring pieces of a stream. Imagine a typist adding a shortcut for a phrase they keep typing. A shortcut can itself become part of a longer phrase. Timing matters here. The learner scores what it already recognizes before adding a shortcut, much like taking a quiz before reading the answer key.

A separate [hierarchy experiment](../pattern_lab/hierarchy.py) asks which detectors are active together. Imagine recognizing a bicycle from wheels and handlebars. A wheel alone fits a shopping cart too. Combining signals helps when the combination predicts something useful on later examples. This experiment treats the inputs as an unordered set. It cannot tell whether the handlebars appeared first.

The learner has limited space for proposals. Think of indexing a library. Filing the same three books under every possible grouping eats space quickly. KEV uses the underlying detector IDs to identify duplicate combinations, keeps the actual parts for execution, and checks whether a candidate continues to improve predictions on later observations. This addresses redundancy while assuming that different groupings of the same parts are equivalent for this task.

## What the room actually uses

The room experiment uses the [sensory adapter](../examples/integrated_challenge.py) and [transition planner](../pattern_lab/transition_policy.py). The earlier experiments explain the design ideas. They do not all run in sequence inside the planner.

Picture a dashboard with two little camera windows, a word display, a position indicator and lights for the switch, door and carried object. The adapter supplies the locations of the visual patches, uses sensory model IDs for the marks and text, and includes the latest feedback. The text IDs are sorted and deduplicated, so different words can lose distinctions such as letter order. KEV gets considerable help from the dashboard. It has yet to discover those instruments from raw video.

## From rating a move to finding a route

The earlier action learner was like a driver keeping ratings for each turn at each intersection. A reward several intersections later can adjust those ratings. Moving a road can leave many ratings out of date.

The experimental planner also has a way to remember where a turn leads. Imagine drawing a map one trip at a time. Each entry connects a before picture, an action and an after picture. A positive terminal reward marks a successful finish. Running out of time leaves the final destination unknown.

At each step KEV searches its map in widening circles. If it finds a known finish, it takes the first action on a shortest known route. Otherwise it heads toward a nearby untried action. On the next observation it plans again. The output here is one action such as moving or interacting. The planner has no written sequence for solving the room.

## How one surprise can change many predictions

Suppose button A used to move a dial from 4 to 5 and B moved it from 4 to 3. Today A moves it to 3. That matches B's old prediction. KEV considers whether the buttons exchanged effects. It requires a unique alternative, one differing field and two effects that both change that field. A dial stuck at its end stop gives weaker evidence, so that case does not trigger an exchange.

For numbers KEV compares the size and direction of the change. For categories it compares the old and new values. This helps it leave already corrected predictions alone. The exchange is still a guess. A broken button could produce exactly the same first observation.

## Learning where to apply a correction

Return to the bicycles. The original global rule was like rewriting the instructions for every bike after riding one. The local rule changes just one entry, as if the lesson applied only in third gear at this exact spot.

The optional scoped rule starts by keeping the surrounding observations fixed. If the affected field is gear, it can update matching shifts across gears on the same bike under the same observed conditions. It has no built-in concept of a bike.

Imagine two examples of the same reversal on the blue bike, one on a dry morning and another on a rainy evening. KEV can now extend the correction to a rainy morning on the blue bike. Red never appeared in that evidence, so the red bike keeps its old predictions.

This is a small form of recombination. The program chooses the rule for combining evidence. Experience supplies the values. It keeps the latest two distinct contexts per action pair, field and state length, replacing them when the inferred direction changes. That small memory can miss a real dependency between rain and time of day. It also assumes the changed field itself does not determine where the rule applies.

## Why we test with learning switched off

Imagine passing a driving test because you can correct every wrong turn immediately. A second test asks you to navigate using only the map you took home. In the [conditional room](integrated-challenge.md), global sharing completed all 400 learning trials but only 197 of 400 follow-up trials with the map fixed. Scoped sharing completed 352 during learning and 371 afterward. When the controls changed everywhere, global sharing learned faster.

We also fixed a testing error. Two learners used to share some action weights, like two students writing on the same answer sheet. Independent copies changed the interpretation of the swapped-mark experiment. The report preserves the correction.

## What remains open

The map holds up to 2,048 transitions and keeps the latest outcome for each situation and action. A traffic light that changes unpredictably would need a richer memory. A hidden rule may require remembering an earlier event. The planner has no general mechanism for choosing between local, scoped and global sharing, and these offline results say little about conversation. A useful next test is whether KEV can learn which sharing strategy to trust from its own prediction errors.

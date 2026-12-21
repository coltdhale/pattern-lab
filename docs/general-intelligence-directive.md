# KEV directive for general intelligence research

Build toward a learner that can enter an unfamiliar environment, discover useful structure, pursue a goal, and use the experience to learn a different skill. Judge progress by what KEV learns per unit of experience and compute across distinct tasks. Treat general intelligence as the research goal. Every release should state the narrower claim its evidence supports.

## Preserve the original idea

Keep tiny models, sparse firings, local updates, persistent memory and consequences for actions. A promoted pattern must run through the same interface as a primitive and be available to later models. Expose time, position, channel and provenance. Let experience determine which combinations, words and strategies acquire value. Document every operation and every piece of task information supplied by the designer.

Start each experiment with counts, conditional frequencies, bounded queues and simple weighted sums. Compare against lookup, pair counts and the current learner. Add one mechanism at a time. Prefer simple arithmetic when it supports continued adaptation. Retain a mechanism that matches a simpler predictor on a stationary task if it demonstrably helps after a change, supports another task, or preserves an earlier skill. Count all pretraining and idle replay in the cost.

## Improve the network using local coordination

Borrow one idea from swarm models: many units can coordinate through limited interactions with nearby units. In KEV, neighbors are models that share a recent observation, a dependency or a prediction target. All experiments take place inside the existing isolated software simulator.

1. Give each active unit a bounded list of neighbors. Each tick, let it pass a scalar vote and the IDs of its original observations one hop. Combine votes by a weighted average. Clip weights, decay old votes, and count each original observation once. Cap messages per tick. Cycles of agreement must never manufacture evidence.
2. Reward a connection when its vote improves a prediction committed before the outcome. Track a prediction with the neighbor masked on the same opportunities. Reduce weight when that neighbor repeatedly adds error. Reserve a small fraction of work for rarely sampled partners. Measure cost and missed discoveries as the neighbor cap grows.
3. Give intermediate patterns a temporary chance to have useful children. Reserve an initial 10% of candidate slots for recurring, diverse pairs with little immediate reward. Let each support one further composition during a fixed probation window. Credit the intermediate only if its child improves future prediction against simpler alternatives. Expire unsuccessful branches and protect dependencies of successful ones. Sweep the reserve on validation, including zero.
4. Keep multiple explanations alive under ambiguity. Test whether local voting improves accuracy, calibration or recovery after a sensor drops out. Include correlated distractors and duplicate messages. Compare independent units, local voting, and a single pooled predictor under matched update budgets. Disable local voting by default if its cost buys no repeatable benefit.

**First implementation target.** Extend the existing hierarchy's proposal and retirement code behind an experiment switch. Repeat the two-, three- and four-input parity trials with probation alone, voting alone and both together. Compare a second curriculum that rewards intermediate skills explicitly. Include a full table, random features and shuffled outcomes. Record when a useful child first appears, its parents, held-out loss, memory and work. Mask and restore the claimed parent. Perfect recall on the full truth table is a mechanism check. For transfer, withhold whole combinations of familiar parts in a separate world with a learnable compositional rule.

## Make adaptability the primary outcome

A fixed policy continues to act on its old assumptions. A deterministic learning rule can change its policy after each observation or consequence while still allowing exact replay. Randomness can help exploration. Score the improvement attributable to experience.

Run matched histories from the same checkpoint. Give one copy feedback after an unannounced change and freeze updates in the other. Reverse a cue meaning, alter an action consequence, or change which sensor is reliable, one condition at a time. Keep the evaluator's change flag private. Track reward lost immediately after the switch, interactions to recover, performance on unaffected skills and false changes in a stationary control. Repeat the switch at a different time and revisit a previous regime. Trace a decision on identical input before and after learning and identify the update responsible. A reversible change in behavior with preserved unrelated abilities is a stronger result than a growing count of definitions.

## Test the general intelligence hypothesis

The central hypothesis is that acquiring one capability makes *different* capabilities cheaper to learn and leaves earlier skills usable. Build an evaluator that owns the hidden state, vocabulary, rewards and split. The learner receives only permitted observations, actions and feedback. Use the same learner revision, update rule and persistent graph across the following sequence.

| Capability | Teaching experience | Unfamiliar test |
| --- | --- | --- |
| Relational abstraction | Learn same/different and before/after from varied visual or temporal examples | Apply the relation to unseen items and then to a sensor stream. Randomize symbol identities. |
| Planning | Discover action effects by interacting with rooms containing switches and doors | Reach a new goal requiring several actions in a changed layout. Supply the goal and score completed actions. Compare with reactive choice. |
| Grounded communication | Associate arbitrary words with objects, relations and observed actions | Follow unseen combinations, request missing information or wait, then use the same relation to guide another participant. Score the participant's success. |
| Continual adaptation | Alternate tasks, reverse a convention and introduce a distracting channel | Revisit the original skills after a delay and restart. Measure recovery, inappropriate reuse and forgetting. |

Cross training histories in both directions. For example, teach a temporal relation through environmental consequences, then test whether it reduces the examples needed to follow a written instruction about event order. Reverse the curriculum in an independent run. Include a conflicting history to measure negative transfer. Changing only names or renderings counts as variation within one task family.

Give each learner a fresh goal and a fixed exploration budget. Score its first attempt, then its learning curve under feedback. During primary comparisons use matched experience where possible. When policies encounter different states through their own actions, report that divergence. Run frozen probes in isolated copies. A new sensor may have a documented adapter. Keep any mapping from its signals to task meanings inside the evaluator until experience reveals it.

## Decision rules and deliverables

Before final testing, lock the task families, budgets, chance rates, success thresholds and exclusions. Begin with twenty paired seeds per condition. Report individual runs, paired uncertainty intervals and every failure to reach criterion. Hold out complete environments, instructions and object combinations from development and replay. Reserve a separately designed task family for a final replication after freezing the architecture.

Compare fresh, relevant-history, unrelated-history and pathway-masked learners with the strongest simple baseline and a size-matched random graph. Compare memory consolidation enabled and disabled. Report first-attempt success, interactions to criterion, reward over the full budget, retained performance, false actions, latency and peak memory. Evaluate the cost of source training separately and compute the number of later tasks needed to recover that investment.

Use an initial engineering gate of at least 25% fewer target interactions to reach a predeclared task-specific success threshold on three transfers spanning at least three families. Measure the 25% reduction against a fresh copy of the same learner. Require paired evidence of a benefit from relevant experience, replication on the reserved family, and no more than five percentage points of loss on unaffected skills. Report simple baselines for context. Matching a baseline is compatible with passing this adaptation gate. Treat unreached runs as censored and report their count. When medians are undefined, compare reward over the full budget. Passing this gate supports a claim of broader transfer within the tested environments. Continue expanding independent tests before drawing conclusions about general intelligence.

For each milestone, publish the sandbox invocation, revision, seeds, raw scores, costs and at least one successful and one failed trace when available. Show the input, contributing models, action, consequence and resulting change. If a criterion fails, keep the baseline, record the failure and proceed with independent experiments. Scale experience, network capacity and task diversity separately so the source of any gain can be identified.

Build in this order: repair and test intermediate credit, evaluate local coordination, connect learned relations to planning and communication, then run crossed curricula and independent replication. Use the [scaling assessment](scaling-assessment.md) and [reward transfer results](reward-transfer.md) as the starting measurements.

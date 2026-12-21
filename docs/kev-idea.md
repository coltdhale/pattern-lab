# KEV, from a stream of digits to a network that grows through experience

*The original idea, its evolution, and the evidence through the December 2026 context experiments.*

**What if every useful pattern a system discovered could become a little model in its own right, available to help it discover the next one?**

Imagine starting with a machine that can barely tell that a dot is present. Give it a way to notice which of its tiny detectors fire together, in what order, where, and under what circumstances. Let it build a detector for a useful combination. Tomorrow that new detector can participate in another discovery on the same terms as the original dot detector.

Now give the machine a way to act. Let it observe what happens afterward. Give it time to remember, reconsider, and occasionally retire what it learned. Keep doing that while the world around it changes.

That's the idea behind KEV. The long-term ambition is **general intelligence through continuous development**. The research question is how far a small starting system can grow when experience changes both what it knows and which computational parts it has available to think with.

## 1. The idea began with something you could take apart

The earliest experiment was a stream of digits. If `1`, `3`, and `7` keep appearing together, give `137` a name. If `5824` keeps appearing too, give that a name of its own. Then watch what happens between the two names.

| Discovery | What the learner could use next |
|---|---|
| P1 recognizes 137 | One event standing for three observations |
| P2 recognizes 5824 | Another reusable event |
| P3 recognizes P1 followed by P2 within ten steps | A relationship that can survive a gap |
| P4 recognizes P3 in a particular situation | A more specific interpretation of the same event |

The first two rows illustrate the digit lab. The last two describe the extension you wanted. One version of the lab scored batches before learning new replacement rules. The other learned after each digit, including overlapping matches. Counting the lengths of overlapping matches can produce a score above one. That score tells us how much familiar material fired at each step. It says little about understanding or compression.

The unusual question you asked early was **what happens if we take a tool away?** Imagine a carpenter losing a jig used to build three different kinds of chair. The missing jig matters even on days the carpenter never makes a jig for its own sake.

The lab distinguished three experiments.

- **Restore** a disabled tool and its dependents from retained definitions. This tests recovery from temporary loss.
- **Rebuild** dependent definitions from their retained raw digits. This tests how much a backup representation can rescue.
- **Forget** the affected definitions and clear candidate history. This asks what can be acquired again through exposure.

That distinction still matters. If a network claims it learned to use a new part, remove the part and measure what stops working.

## 2. The digits became the names of models

The central shift was realizing that a digit could stand for **which model just fired**. The stream could describe the activity inside the machine itself.

Picture a wall of indicator lights. A tiny model watching a patch of an image lights up when it sees a dot. Others respond to an edge, a sound, a piece of text, or a sensor reading. A second system watches the lights. It notices that some groups keep firing in arrangements that matter.

Your analogy was a neural network in which each neuron could itself be a tiny neural network. The broader idea allows any small model that can report what it detected. Early detectors can be simple programmed tests. Other units can learn prototypes, combine earlier signals, or eventually run small trained networks. The original dot and line tests were hand-written. A whole collection of individually trained neural networks remains part of the vision.

There is a crucial difference between a detector and an occurrence. Think of a rubber stamp and its impressions. One dot detector can leave ten impressions at different locations. If the system records only that the stamp was used, it loses the arrangement that could distinguish a line from a circle.

The proposed common record therefore carries the model and version, time, position or span, channel, strength, source, and links to the observations behind it. A model can then learn about relationships between occurrences while preserving the evidence for each one.

## 3. A learned pattern should become a working part

Consider a possible developmental path.

```text
local changes in brightness
    → dots and short edges
        → lines and corners
            → a particular arrangement of strokes
                → a recognizable letter
                    → a word seen on a sign
                        → a useful clue about where to go
```

This is an illustration of the intended growth process. KEV has demonstrated pieces of it in small visual tasks. It has yet to acquire this entire sequence autonomously.

A child who has learned to read a clock can use “quarter past three” while planning a trip. They can still look back at the hands if something seems wrong. Likewise, a promoted KEV model should be cheap to reuse, able to fire on new input, and traceable back to its ingredients.

A useful pattern can have many parents and many uses. A line can help form a letter, an arrow, and the edge of a doorway. That makes the structure more like a railway network than a single branching tree. Several routes share track. Closing a busy section can interrupt journeys that otherwise have little in common.

KEV's hierarchy experiment turns pairs of active inputs into candidate detectors. It tracks how much they help with an outcome, checks them on later observations, and allows promoted detectors to participate in further combinations. For unordered combinations, it can recognize that grouping the same ingredients in different ways often duplicates work. For a sequence, order must survive. “Dog bites man” and “man bites dog” are a good reason to keep both kinds of pattern.

The early allowance of 128 candidates filled quickly. That exposed a fundamental scaling problem. Trying every possible group of lights becomes overwhelming long before the lights themselves become expensive. The design now emphasizes bounded proposals, duplicate detection, later confirmation, retiring stale candidates, and testing whether a combination adds anything beyond its parts. Fast searches through recorded events help find known patterns. Deciding which patterns deserve to exist is the harder problem.

## 4. Association, resemblance, and completion

A definition tells you how to recognize something. An association tells you what tends to happen around it. A kettle can be recognized by its shape. Hearing it whistle may suggest that someone is about to make tea. Tea is no part of the definition of a kettle.

This is where your interest in Hebbian learning fits. When two models repeatedly activate together, a connection between them can grow stronger. When one reliably follows another, the connection can carry direction and timing. If the second event happens constantly anyway, the first may offer little information. The image–word prototype discounts very common signals by comparing their joint frequency with how often each appears separately.

You also wanted imperfect evidence to remain useful. Suppose `138` resembles `137` in two of three places, and the next component matches exactly. Averaging those two scores gives about 0.83. A proposed parent detector might accept that combination if both required pieces clear their own minimums. The score is a design choice. It would take separate testing to interpret it as a probability.

A larger pattern can be waiting, complete, or expired. A conductor hearing the opening bars of a tune might wait for the next phrase before naming it. Several tunes can share those bars. Several patterns can also complete at once. A word can finish at precisely the moment a sentence and a request finish. “Complete” describes this occurrence. Tomorrow the same request might become one step in a longer routine.

These are design principles for richer recognition. The current experiments use different subsets of them.

## 5. One stream that includes the learner's own actions

You wanted KEV to live in a continuous stream. A person can keep talking while something moves on screen. KEV might wait, look again, make a sound, send text, move, or decide that an earlier response needs correcting. An HTTP request ending should have no special meaning for when the learner speaks.

The intended cycle is ongoing.

1. Receive an observation and activate relevant small models.
2. Bring recent events and useful older memories into the decision.
3. Recognize combinations, maintain unfinished patterns, and estimate what available actions might do.
4. Choose an action, including waiting. Record what KEV expected before the outcome arrives.
5. Observe the consequence and assign credit to the pathways that helped.
6. Adjust connections and propose, promote, revise, or retire models. Feed the resulting experience into the next cycle.

Think of a conversation across a noisy dinner table. Hearing your name matters. Seeing someone look at you matters. Hearing a question while they look at you matters more. Knowing when they have finished may determine whether your reply helps or interrupts. The timing of a response is itself a skill to learn.

Text, vision, sound, physical sensors, simulated environments, and feedback should eventually share this process. Each channel can have its own front end. Their common ground is the event history and what happens when the system acts. The word “open,” a picture of a door, an attempted movement, and the sight of the doorway becoming passable can all contribute to one learned relationship.

The language goal is to acquire words, meanings, useful combinations, and reasons to communicate through experience. Predicting a continuation is one possible exercise. The broader test is whether a listener can use a message to accomplish something. A small external language model was considered as a source of practice interactions. Any ability it supplies must be accounted for separately when evaluating KEV.

## 6. Memory should change behavior

**Short-term storage** is the workbench. It holds the cue you just heard, the object that disappeared, a developing pattern, and the action awaiting feedback. **Long-term storage** is the workshop's collection of tools, plans, and records of previous jobs. A tool belongs there because retaining it helps with future work. A rarely used tool may still support dozens of other tools.

Your proposed **DREAM cycle** gives the system useful work during quiet periods. Replay recent experiences alongside older ones. Look for repeated structure, contradictions, and underused pathways. Try an adjustment on a copy. Check whether it fixes a recent error and preserves old skills. Discard stale proposals if live experience has already changed the learner. Keep replay distinguishable from new evidence, just as rereading a diary entry ten times still describes one event.

A limited form exists. In a 416-event naming experiment, ordinary accumulated counts kept choosing an old name. Replay and an alternative update of recent label weights recovered the new name while preserving seven other identities. The idle worker can test changes on a private snapshot. The larger idea of reorganizing an entire network during sleep remains open.

## 7. What a drone swarm contributed to the idea

A flock can turn together even though each bird sees only a few neighbors. You wanted to borrow that economy. In KEV, two units can be neighbors because they shared an observation, depend on each other, or contribute to the same decision.

The proposed experiment lets units exchange small weighted votes, reward helpful connections, weaken repeatedly misleading ones, and occasionally try unfamiliar partners. A critical safeguard is tracking where evidence came from. Ten friends repeating one eyewitness account still give you one eyewitness. A loop of models agreeing with one another should never manufacture ten independent observations.

This is why simple math matters to the project. Counts, differences, averages, local weights, and small searches are easy to inspect and cheap to repeat. The test of a mechanism is whether it helps KEV keep adapting at a reasonable cost. A deterministic update rule can still yield changing behavior as experience changes. Randomness alone provides no guarantee of learning.

## 8. How the idea became a working laboratory

The project grew a FastAPI backend, SQLite storage, a web panel, controls for starting and stopping work, and a console. REST and WebSocket inputs let people and programs contribute observations. A separate output stream and persistent event history let a viewer follow decisions and reconnect. The design calls for isolated execution, bounded resources, and a record of what the learner saw and did.

Several experimental paths coexist. The early live worker can associate visual features with words and retrieve previously observed text continuations. It uses programmed thresholds and a cooldown and waits for incoming events. Grounded experiments learn visual parts, make choices, and use feedback about when to speak. The newest planner runs in offline simulated rooms. **These components have yet to become one continuously self-developing live agent.**

A useful way to read the results is to ask what was supplied, what was learned, and what happened when a learned part was removed.

| Experiment | What happened | What that establishes |
|---|---|---|
| Visual parts and new glyphs | Learned row combinations scored 40/40 on new glyphs. Masking them reduced the score to 20/40. | The learned parts affected decisions under the supplied positional encoding. A simple pair table could also solve this task. |
| Speaking and waiting | Across 10,000 simulated events in two sessions there were two premature messages and no omissions. Restarting halfway reproduced the decisions. | Feedback can teach timing in a small, structured interaction. |
| Reusing earlier rewards | In a follow-up, useful prior knowledge supported a median of two target interactions to criterion. When the relationship changed, choosing predictors by past errors helped recover. | Prior experience can help or interfere. Source training cost 512 interactions per experienced run. |
| Creating glyphs | A generator recombined familiar rows and a private evaluator checked whether outputs were unseen and correct. | The system explored constrained creation in a space of sixteen legal images per seed. |
| Changing a name | Idle replay recovered a new convention and retained seven other identities. | Selective memory updates can repair one small kind of interference. |

See the [development experiments](execution.md) and [reward transfer and generation trials](reward-transfer.md) for protocols, limitations, and raw results.

## 9. Giving KEV a whole problem

You wanted a few challenging experiences that demand several skills at once. Think of handing someone a shopping list and asking them to come back with the right groceries. You learn a lot from the complete trip. If they return empty-handed, you can then investigate reading, navigation, memory, or choosing the correct item.

In the integrated room, KEV receives a word and sees two marks. It must operate a switch, reach a door, open it, select the right object, and return. It has 32 actions. The simulator provides the possible actions, known visual regions, position, visible status indicators, feedback, and reward. The experimenter knows the answer. The learner experiences the consequences of its choices.

The early policy kept ratings for actions in familiar situations. With a wider corridor, reversed movement, and swapped marks, it completed zero of 800 trials in the later paired comparison. A separate investigation found that copies of earlier policies had accidentally shared some weights. Once isolated, swapping the marks alone caused little difficulty. This corrected an earlier diagnosis.

The new planner makes something like a map. It stores what followed an action in a particular situation. It searches learned connections for a short path to a previously successful finish. If it knows no route, it can explore a nearby unknown action. A surprise can change the map before the next move.

Suppose one button used to increase a reading and another decreased it. When the first produces exactly what the second used to produce, KEV can consider whether their effects have exchanged. The programmer supplied the test for an exchange. Experience supplies the buttons, the affected observation, and the consequences. There is no stored instruction to visit the switch first.

Across twenty training seeds, the planner completed **525 of 800** trials while adapting to the combined changes. On new starts with learning disabled afterward, it completed **774 of 800**. In a separate repeated-reversal experiment, the same learners kept their experience across four blocks and completed 268, 395, 397, and 396 of 400 trials respectively. These are new episodes in a familiar family of rooms.

## 10. The latest discovery was about the limits of a lesson

Imagine borrowing two bicycles with opposite gear levers. You learn the second bike, get back on the first, and discover that you have mentally reversed its controls too. You learned something true and applied it too widely.

The initial planner made exactly that mistake. One changed observation corrected six predictions in one simulated room and damaged all six in another. Updating only the exact observation protected the other room but fixed just one prediction in the changed room.

The new optional rule starts by keeping the surrounding observations fixed while sharing across values of the affected field. Two distinct examples pointing in the same direction let it try combinations of the surrounding values seen in those examples. This got all twelve predictions right in the small test. The method can still fail when two surrounding clues matter only in a particular combination.

The harder test made movement depend on which visible word appeared. Here is where the project learned something particularly useful.

| How far a correction spreads | Completed while learning | Completed afterward with learning disabled |
|---|---:|---:|
| Everywhere with matching effects | 400/400 | 197/400 |
| Within observed contexts | 352/400 | 371/400 |
| Only at the exact observation | 226/400 | 238/400 |

**Perfect performance while learning hid a failure to remember.** The broad strategy could repair a mistake during a trip, then carry the wrong rule into the next trip. The contextual strategy retained both conventions more reliably. When the controls changed everywhere, broad sharing adapted faster, winning 274 to 194 during 400 learning trials. It remains the default. The [challenge report](integrated-challenge.md) gives the full comparisons.

The next question follows directly. Can KEV use its own record of prediction errors to decide how far to trust each lesson? A related experiment already selected between two reward predictors using their past errors. Applying that principle to the scope of a change is still ahead.

## 11. What makes the idea special

The strongest claim for KEV is about how the pieces are meant to work together. The experiments do not establish that any individual technique is unprecedented.

**Learning can change the building materials of future learning.** A discovered relationship should earn a place among the models that detect the next relationship. The learner is intended to build up its own vocabulary of usable operations.

**The machine's internal activity is itself something it can study.** A recurring sequence of vision, memory, movement, and feedback can become an object of discovery just as a recurring sequence of digits once was. That is the bridge between the first experiment and the ambition for a general learner.

**One experience can connect several kinds of knowledge.** A word can draw attention to a shape, the shape can guide an action, and the outcome can change how the word is used later. A successful message can be evaluated by what it helps someone else do.

**The cost of a lesson includes what it breaks.** Removing a tool, changing a convention, and switching between conflicting worlds all ask how knowledge is organized. A learner that can add skills while protecting old ones is more useful over a lifetime than its best score on one afternoon suggests.

**You want to be able to follow the reasoning back to experience.** Ideally, a person could inspect an action, find the models that contributed, examine the examples that shaped them, and remove a pathway to see whether it mattered. That is a concrete engineering target for accountability.

## 12. What would make the case for general intelligence stronger?

Imagine KEV learning to sort objects by touch, then using part of that experience to understand a written request, then teaching another agent how to find an unfamiliar object. Change the controls halfway through. Change one word's meaning in one location. Return to the original task a week later. Which parts transferred? Which had to be relearned? What survived?

That is the direction of the project. More computers could support more experiences, larger memories, and more candidate models. They could also let a weak design memorize far more examples. To tell the difference, measure how much prior learning helps in genuinely different environments, include the cost of that learning, and test old skills again.

The [general intelligence research directive](general-intelligence-directive.md) proposes an initial milestone of at least 25% fewer target interactions across three transfers spanning three task families, independent replication, and no more than five percentage points of loss on unaffected skills. That milestone remains open. Even passing it would establish a specific degree of transfer within the tested tasks.

Your original question was whether a machine could start with very little and **grow its own means of understanding and acting**. The strongest version of that idea is a learner that can discover a useful part, combine it with others, recognize when it applies, communicate or act through it, and revise it without losing everything built around it. The dot detector, the conversation, the sleeping memory system, and the changing room are different ways of asking how such a learner could develop.

## Follow-up — choosing among learning strategies

KEV now has an experimental version of the strategy choice proposed above. Imagine three navigators who disagree about how many roads a new traffic rule affects. All see the same journey. KEV lets the navigator with the best recent predictions plan the next move. On the first cue-dependent test it retained 800 of 800 successful trips with learning switched off. After the controls changed twice, it retained 756 of 800. The [experiment and costs](integrated-challenge.md#choosing-how-far-to-share-a-correction) show both the value of keeping alternatives and the remaining risk of trusting one too long.

## Follow-up — discovering which clues matter

Imagine comparing two journeys where the same button did opposite things. What differed between them? Make a list. Compare another conflicting pair and make another list. KEV can now look for a small group of clues that explains a difference on every list. It uses those clues to decide where a correction should spread.

In a [three-clue room](integrated-challenge.md#discovering-which-observations-distinguish-conflicting-rules), the learner picked a visual signal, a text signal and a separate indicator. It retained 400 of 400 trips on a fresh set of ten seeds. This brings the project back to the original idea of combining model firings. Here the combination controls which parts of a learned map are revised. Turning that combination into a reusable detector for another task remains open.

# KEV · What should a specialist learn?

28 December 2026 · Assessment of `a87f164` and the [specialist directive](motivated-learning-directive.md). The initial review used isolated copies. See [what changed](#three-kevs-one-action) for the subsequent implementation.

**Keep the idea that a useful pattern becomes a working part of the network. Give central KEV the ability to discover what to predict and which smaller models to combine. Require separate evidence before those predictions control behavior.** The most important result is that better forecasts coincided with worse decisions.

## A result that changed the recommendation

I forked the same saved main KEV into pairs. Each pair started with the same memory, task schedule and random generator state. Both kept learning. In **active** mode specialists could influence decisions, planning and subsequent pathway inputs. In **shadow** mode their forecasts were recorded while the ordinary planner acted. The ordinary planner already had substantial engineered support.

| Matched test | Active | Shadow |
| --- | ---: | ---: |
| First step reduced distance on a familiar cross-room request | 21/50 | 45/50 |
| Reached the item | 26/50 | 50/50 |
| Acquired the item | 26/50 | 50/50 |
| Returned to the requester with the item | 6/50 | 45/50 |
| Delivered the correct item across rooms | **6/50** | **45/50** |
| Delivered a nearby item | 9/10 | 10/10 |
| Delivered an item with an unfamiliar name | 0/10 | 0/10 |

The [probe generator](../pattern_lab/return_probe.py) varies the start, time and doors, verifies a legal solution in a separate copy, then gives KEV up to 48 moves. Each schedule contains five distant requests, one nearby control and one renamed item. The same starting learner was restored for each schedule. The test scene reset between cases while learning continued. No answer trace entered the worker.

| Schedule seed | 28 | 29 | 30 | 31 | 32 | 33 | 34 | 35 | 36 | 37 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Active distant wins out of five | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 2 | 1 | 1 |
| Shadow distant wins out of five | 4 | 4 | 5 | 5 | 4 | 5 | 4 | 5 | 4 | 5 |

The gap was 78 percentage points. Active spent 1,946 moves on these 50 requests and shadow spent 1,022. Active lost on 39 matched distant cases that shadow solved. The reverse happened zero times. These schedules probe **one developmental history**, with familiar objects and a known map. The comparison changes multiple aspects of routing together. It cannot isolate every effect or establish that another KEV would show the same gap. The renamed-item controls also remove the direct location cue. They test recovery under uncertainty as well as label transfer.

**How the network can look better while doing worse.** On active copies, the mean squared error of the signed completion prediction fell from 1.388 to 0.846 when specialist forecasts were blended. Those scores cover 2,486 ratings on the decisions active KEV actually made, including other exercises. They compare two forecasts of the *same* observed outcome. They cannot tell us what would have happened following an alternative action. Long failed requests also dominate the evidence. The earlier live main run recorded 1,441 decisions during 44 failed requests and just 384 during 50 successful ones.

**One decision in detail.** On the first case of seed 28, the route model favored moving south. Specialist S4872 had one trigger, a negative recent score for simulation. Its three post-creation delivery ratings were negative. It received a 69.6% forecast share, moving the shadow copy's signed south forecast from +0.964 to −0.342. The active copy chose to talk. Shadow moved south and delivered in 17 moves. Active eventually delivered in 33. Unplugging only S4872 in another active copy restored the first move and that copy failed to finish in 48 moves. This isolates an effect on the first decision. Removing individual specialists by hand would miss the larger problem.

## What is growing

I checked the private journals against the saved world positions, item locations, step totals and decision counts. The figures below are from the **paused pair**, after the specialist upgrade, before the fresh starts. The two worlds had different histories and opportunities.

| Measurement | Main | Farm |
| --- | ---: | ---: |
| Decisions since the upgrade | 7,056 | 7,799 |
| Distinct belief states | 6,996 | 7,694 |
| Belief states seen once | 6,957 | 7,660 |
| Specialists stored / rated / ever weighted on a rating | 7,645 / 3,345 / 548 | 7,523 / 3,478 / 574 |
| Specialists with one trigger term | 6,340 | 6,329 |
| Nested specialists stored / ever weighted | 1,057 / 57 | 999 / 53 |
| Fourth-level specialists stored / ever weighted | 7 / 0 | 4 / 0 |
| Deliveries since upgrade | 50/94 | 0/41 |
| Exact chat answers since upgrade | 140/140 | 98/162 |

A single trigger may itself be a complex pattern. A weight can be tiny. The global network size counts definitions represented in the graph, including text models and action chains. Neither depth nor weight establishes usefulness. Both specialist libraries reached four levels. None of the eleven fourth-level definitions received positive weight on a graded prediction. Both created **zero inquiry specialists**. The worker issued just nine graded inquiry forecasts on main and 29 on farm.

Main completed 11/11 requests with the item underfoot, 34/48 elsewhere in the room and 5/34 across rooms. Its best 25-request block shown by consecutive groups scored 20/25 and included zero cross-room cases. Its last 25 scored 10/25 with 13 cross-room cases. Farm's 40 fully observed requests were all cross-room. It entered the target room ten times and reached the item zero times. Each resident also finished one inherited request unsuccessfully. The task mix makes a raw comparison misleading.

Farm encountered 40 decisions with a ripe crop and harvest available. All 11 actual harvests occurred at other stages. These opportunities can repeat on a single crop. Main's 140 correct chat answers used the learned sequence rule strategy, with two question forms differing only by name and ten name–item combinations. Main scored 2/17 on the broader lessons. This supports narrow pattern reuse. It is insufficient evidence of open conversation.

## Where the code makes decisions for KEV

I scanned the imports, strings and structure of all 186 tracked Python files, then traced the active resident from the supervisor through perception, specialist discovery, choice, feedback and memory. This is a targeted review of those execution paths. The API, arena, older experiments, optional body and live residents have different entry points. The [original idea](kev-idea.md), [general intelligence directive](general-intelligence-directive.md) and [consequence-only body proposal](body-and-recall-directive.md) are the reference points.

| Area | What the current implementation supplies | Recommendation |
| --- | --- | --- |
| [World observations](../pattern_lab/playground.py#L105) | KEV gets a local image, normalized position, legal actions and named fields including `wanted`, `recipient`, `hand`, `here` and `goal=delivery`. It does not get a hidden destination or correct route. | Keep the local image and real constraints. Measure how far KEV gets with opaque channel IDs, then with requests expressed only through ordinary observations. A consistent ID still conveys structure. |
| [Feedback](../pattern_lab/resident_worker.py#L330) and [farm](../pattern_lab/farm.py#L78) | Tasks receive −0.01 per unfinished step and ±1 at completion. Free play uses inverse frequency minus 0.1. Normal farm feedback includes site and signed yield in a separate delayed channel. The [body](../pattern_lab/body.py) exists in other experiments. Neither live resident had it enabled. | Keep the current run as a baseline. In a separate copy, send only observable changes. Keep task scores in the evaluator. Use the existing observation-only farm as a starting point. Check for indirect grading through resets, menus, clocks and stream names. |
| [Skills](../pattern_lab/live_credit.py#L93) and [route proposals](../pattern_lab/prerequisites.py#L203) | A positive ending creates a stored action chain. Failures can weaken known chains. The relational planner searches successful endings for equal fields, then looks for observed actions that copy values and paths through the first two sensor coordinates. | Let changes in any observable signal seed a candidate. Preserve searches over learned transitions, then measure the added benefit of the hand-designed spatial and equality assumptions. Farm had no successful delivery and produced zero such route forecasts. |
| [Planning](../pattern_lab/live_world.py#L97) | When completion evidence exists the chooser uses completion plus a quarter of the hyperbolic tangent of estimated return, with additional exploration and skill terms. The switch, priority and coefficient are designed. | Measure choices with and without each influence on copies. Keep choice, confidence and prediction as separate quantities. |
| [Specialists](../pattern_lab/expert_library.py#L10) and [discovery](../pattern_lab/expert_discovery.py#L114) | Four forecast targets are fixed. Discovery compares subsets of up to 128 recent cases for the same scope, target and action. The [model](../pattern_lab/expert_learning.py#L20) blends fast and slow averages. A recurring internal flag can qualify alone. | Make the target, context and time span learnable from event patterns. Keep the existing heads as diagnostic comparisons. |
| [Composition](../pattern_lab/experts.py#L31) and [pathways](../pattern_lab/live_pathways.py#L81) | Weighted specialist IDs can re-enter the next frame. Earlier consultations also supply `prior/` cues. Some nested definitions flatten parent conditions into shared terms. A parent link alone does not establish that its computed output was used. | Distinguish consulted, fired, used and necessary. Record the parent output, the child input and the result of masking that output. |
| [Language](../pattern_lab/resident.py#L434) | The teacher supplies templates, correct examples and exact-string grading. [Sequence rules](../pattern_lab/sequence_rules.py) learn substitutions. The [byte models](../pattern_lab/text_stream.py) track text patterns separately. When the environment offers actions the [chooser](../pattern_lab/live_decisions.py#L142) takes the action path. Speech competes with silence on separate text turns. | Give learned utterances and physical proposals the same opportunity to be considered when permitted. Score factual grounding externally after changes, delays and paraphrases. |
| [Sensing](../pattern_lab/observations.py) and [math](../pattern_lab/live_arithmetic.py) | Patch geometry, bytes, normalized sensors, arithmetic operations and search limits are supplied. Prototype centers, combinations, temporal patterns and expression rankings can change. The [tiny neural autoencoder](../pattern_lab/micro_models.py) is a separate experiment. | Keep simple primitives. Make their useful predictions available for composition across channels. Avoid assuming that every displayed node is a neural network. |
| [State](../pattern_lab/beliefs.py#L97) and [memory](../pattern_lab/live_context.py#L28) | Exact state identity includes changing selected features, working cues and menu. Approximate retrieval exists, but transitions and outcomes accumulate against exact IDs. A goal or action/stream change can reset short-term context. | Preserve exact episodes for inspection. Learn shared, action-conditioned predictions across episodes and retain relevant context through stream changes. |

The [sandbox](../pattern_lab/isolation.py), supervisor, legal-action checks, resource ceilings, private journal and stop controls should stay external. Making a detector learnable does not require letting a model edit source code, open sockets or increase its own permissions.

## Three KEVs, one action

The current experiment runs three roles in each resident. They share a database and one action channel. The roles are different algorithms inside one learner. Only the central planner can return an action to the supervisor. The web observatory stays separate and read-only.

- **Central KEV** calculates the usual ranking once. It then considers a ranking with advice from the same observations, actions, exploration and memories. The two choices go into the log before feedback. The text stream makes the corresponding comparison between speaking and waiting. An existing exploration probe keeps its choice.
- **[Observer](../pattern_lab/decision_observer.py)** randomizes access to advice when choices differ. It scores a linked trial once when the outcome arrives. A one-step decision uses its ordinary feedback. An episode uses its existing terminal outcome. It records the probability of trying the proposal and uses inverse-probability weights to estimate both groups' means. It discounts sparse local evidence toward the broader source average. The trial measures the whole proposal. A named specialist identifies a large contribution and cannot establish causality on its own.
- **[Challenger](../pattern_lab/signal_questions.py)** proposes questions from changes in observed firings and sensor deltas during idle work. It selects a cue, an action, a target and a lag from real transitions. Its tiny regularized predictor competes against a smoothed frequency of that target on the same opportunities. Each forecast is stored before the answer arrives. The model accumulates log likelihood gain in bits. Once cumulative gain exceeds $\log_2(1+n)$ and recent gain is positive, a higher-than-baseline prediction can trigger another specialist. A child can also use the actual numeric prediction, including values below baseline. The learner can withdraw that eligibility as the evidence changes. Replaying a discovery example contributes zero prospective evidence.

The three roles still use engineered choices. The trial probability starts at one third and declines with evidence unless the estimated benefit clears an uncertainty threshold. The threshold is a heuristic. The challenger samples delays within current working memory and searches recent examples with the same action and delay. Its signal models are local. The current version does not establish transfer, learn a goal from scratch, or demonstrate that deeper models outperform their inputs. No reward for a particular activity was introduced.

### First comparison after the change

The [same seven cases on seed 28](../experiments/specialist-roles-seed28.csv) used the same parent and schedule digests as the earlier study. The updated learner completed four of five distant requests in a total of 141 moves across all seven cases. The earlier active learner completed one of five in 230 moves across all cases. The earlier shadow learner also completed four of five and took 138 moves. All three failed the renamed-item case.

Observer settled seven comparisons and followed advice in one. Challenger proposed 43 models, scored 39 and had zero eligible for reuse by the end of this short run. The result is consistent with avoiding damaging advice. It provides no evidence yet that a new specialist learned a useful deeper computation. This schedule informed the changes, so it cannot serve as a fresh generalization test.

### Longer-term design

| Role | Its input stream | What it can change | What would justify keeping it |
| --- | --- | --- | --- |
| **Central KEV** | Current sensory firings, request context, available actions, remembered effects, specialist predictions and uncertainty | Invent prediction targets, give new specialist IDs, combine smaller predictors, recall dormant ones and choose a legal move, utterance or silence | Better decisions on unfamiliar combinations at equal experience and compute |
| **Observer KEV** | What fired, what surprised central KEV, what it tried, which forecasts moved and which real consequences followed | Predict when a specialist is useful, how fast evidence should update, which missing information could change the choice and where the next unit of work should go | More useful routing than central KEV alone, calibrated on later events and transferable across contexts |
| **Challenger KEV** | Compressed episodes, persistent errors, disagreements, counterexamples and old knowledge | Use spare computation to propose smaller or competing specialists, different horizons, compositions, and observations that would distinguish explanations | Future real evidence favors some proposals over equally costly alternatives. Repeated replay adds zero confirmations. |

Central KEV owns the library and the only action decision. Observer sends evidence with uncertainty. Challenger sends testable alternatives. Either can be ignored. Both must predict something before the next observation, so central KEV can learn when either is worth listening to. If the observer and challenger agree because they used the same episode, count the episode once.

### What a specialist should become

**An example from the original idea.** A tiny detector fires when a location becomes dark. A second detector learns that adjacent firings often form a short line. A third learns which combinations of those lines predict another mark after movement. A fourth discovers that a recurring sound or text fragment predicts those combinations in another setting. At each stage KEV can try the new model as an input to another one. Nobody needs to supply the names “line”, “letter” or “word”. Whether this works depends on enough varied experience to rule out simpler coincidences.

1. **Invent a question.** Watch which future firings the existing network repeatedly gets wrong. Given current pattern $z_t$ and candidate action $a$, let the new specialist predict $p_i=P(x^j_{t+h}=1\mid z_t,a)$. The target $j$, context and delay $h$ come from observed repetitions. A channel change, a learned pattern, a text fragment or a later specialist response can be a target. Keep the four current forecast heads as comparison instruments. This extends the idea of [discovering useful predictive questions](https://proceedings.neurips.cc/paper_files/paper/2019/file/10ff0b5e85e5b85cc3095d431d8c08b4-Paper.pdf) with simple counts and residuals.
2. **Make it pay for its complexity.** Score only events that follow creation, always before learning the answer. Compare against the best smaller predictor on identical opportunities. For observed binary events $y$, count $G_i=\sum_t\log_2[P_i(y_t)/P_{\rm small}(y_t)]-B_i$. Use smoothed probabilities and charge $B_i$ bits for encoding the extra target, horizon, parameters and dependencies. A positive total means the explanation saved more bits than it cost. Compare against a version that ignores the action. A predictable clock can be useful context without implying that KEV controls time.
3. **Share evidence where it transfers.** Retain exact episodes. Pool estimates across contexts only when the same actions predict similar later effects. Start with $p=(n p_{\rm local}+\kappa p_{\rm shared})/(n+\kappa)$. Learn the amount of sharing $\kappa$ from future errors. Track both rare exceptions and common effects. Measure how often a previously useful prediction can be made after irrelevant details change.
4. **Connect outputs.** Pass a parent's numeric prediction, uncertainty, timestamp and observed versus imagined source to a child. A current child may read an already computed parent. Feedback enters on a later tick. Store a separate edge type for shared triggers, prior consultation, live numeric input and delayed feedback. Compare each child with a copy receiving only the raw triggers and another with one parent output masked. Retain a deeper computation when it buys something the shallow one cannot.
5. **Let skills develop.** Recurrent changes following an action sequence can suggest a reusable option with a learned start and stopping condition. Let central KEV interrupt it at every observation. Evaluate the effect on a changed setting. Offload its parameters when idle, retaining an indexed trigger, dependencies, evidence and counterexamples so the model can return. [Option-Critic](https://arxiv.org/abs/1609.05140) is a useful reference for learning when to continue a behavior.

### Give a prediction the right kind of influence

A weather forecast can be right about rain without knowing which road is passable. S4872 might have learned “we are struggling”. That could justify recalling another example. To justify preferring one action, it needs evidence that distinguishes the alternatives.

Keep three records per context and specialist.

- **Forecast gain** measures how much the specialist improved the estimate for the action actually taken. The existing leave-one-out forecast is useful here.
- **Choice influence** compares proposed actions with and without the specialist from the same state, before the world advances. Mask its feedback paths too when measuring total influence. Hold other randomness fixed. This tells us whether the specialist changed the choice. It says nothing by itself about which choice was better.
- **Decision benefit** measures the effect of allowing that influence. On matched disposable copies compare existing outcomes per independent opportunity, counting an episode once. On safe live experiments, randomize advisory access before a decision block, log the assignment probability and allow both branches to learn. A missing alternative remains unknown. Replaying the observed trajectory cannot recover it.

For a first reversible gate, use the paired episode difference $d_k=Y_{k,\rm enabled}-Y_{k,\rm masked}$. Estimate local advantage by shrinking the mean toward zero, $\hat D=\bar d\,n_{\rm eff}/(n_{\rm eff}+\kappa)$. Group evidence by independent episode and training history. With unequal weights $w$ over independent groups, $n_{\rm eff}=(\sum w)^2/\sum w^2$. One long failure should never count as 48 independent votes. Learn shrinkage and routing on previous blocks and measure their effects on later ones. Start unfamiliar experts as additional evidence for prediction and investigation. Allocate occasional bounded trials so they can earn decision influence. Keep forecast gain, time spent and actual task performance separately visible.

Use the existing outcome scale for that comparison. In the separate consequence-only study, keep grader results entirely outside the agent. Predict changes to observable channels and which future actions remain possible. An instruction or demonstration can supply a goal through the ordinary stream. Accurate prediction on its own cannot specify which of two equally predictable futures KEV should prefer. That unresolved question merits an explicit experiment. Do not quietly add a reward for eating, harvesting or following a route.

### What to borrow from the brain

Keep the distinction between biological evidence, a computational hypothesis and a proposed change to KEV. No chemical simulator is needed. The useful design question is which connections change, when they change and how much independent evidence they have.

| Research | Proposed experiment in KEV | How it could fail |
| --- | --- | --- |
| [Gerstner and colleagues on three-factor learning](https://www.frontiersin.org/journals/neural-circuits/articles/10.3389/fncir.2018.00053/full) review how activity leaves a temporary trace that later modulation can act on. [Schultz, Dayan and Montague](https://www.gatsby.ucl.ac.uk/~dayan/papers/sdm97.pdf) relate dopamine activity to reward prediction error. | Let co-activation mark a connection as eligible. Use later surprise about a **specific predicted effect** to update it. Keep the existing task signal separate. | A late event credits unrelated specialists simply because they were recently active. Shuffle the delay as a control. |
| [Yu and Dayan](https://www.gatsby.ucl.ac.uk/~dayan/papers/yud2005.pdf) propose distinguishing expected noise from unexpected changes of context. | Have Observer learn the normal error range for each predictor. Compare fast and slow errors. A persistent shift can trigger a search for a different explanation. | KEV chases an unpredictable flicker. Compare a noisy channel with another that silently reverses its rule. |
| [Turrigiano on homeostatic scaling](https://doi.org/10.1016/j.cell.2008.10.008) describes a mechanism for stabilizing neural activity. | Limit duplicate influence by measuring shared evidence. Give related specialists a joint budget and let genuinely independent predictors earn more influence. | Uniform usage can suppress a good generalist. Duplicate one specialist many times and check whether a decision changes. |
| [McClelland, McNaughton and O’Reilly](https://stanford.edu/~jlmcc/papers/McCMcNaughtonOReilly95.pdf) distinguish rapid episode storage from slower learning of shared structure. [Mattar and Daw](https://www.nature.com/articles/s41593-018-0232-z) model replay priority in terms of gain and future need. | Keep fast traces in short-term memory. DREAM mixes recent surprises with older counterexamples. Give replay priority proportional to expected future use times expected improvement per millisecond. | Replay may promote an attractive explanation without further observations. Confirm all gains on real subsequent events. |
| [Predictive representations of state](https://proceedings.neurips.cc/paper/2001/hash/1e4d36177d71bbb3558e43af9577d70e-Abstract.html) describe state through predictions of future observations under action sequences. | Let recurring predictions identify related situations even if two inputs look different. A word, an image and a movement may predict the same later change. | False associations can persist when words and objects move together. Swap one while holding the other fixed. |

For a first trace rule, let $x_i$ be an input firing and $x_j$ a downstream activation. Store $e_{ij,t}=\lambda e_{ij,t-1}+x_{i,t}x_{j,t}$. When the forecast settles, try $\Delta w_{ij}=\eta e_{ij,t}\delta_t$, where $\delta_t$ is the signed error of the particular forecast associated with the trace. Keep separate traces by target and decision, distribute one delayed observation across its eligible steps, and let alternative trace lengths compete. A useful association can exist without any evidence it should control a decision. This is an engineering hypothesis, with no claim that the model reproduces brain chemistry.

### What the globe can tell us today

Use **Trace inputs** during a decision. Pin one of the specialists and inspect its triggers. Compare the group's before and after forecast with that specialist's actual share. Select a specialist depth to see which deeper definitions exist and which received any weight over the displayed window. **Follow KEV** restores the whole graph. The shells are views of the existing network. A definition's network depth is one plus the deepest parent, with external inputs at zero. Specialist depth uses only the specialist hierarchy. Parents can include inputs from several families. Angular clustering is a drawing aid.

The [Agents view](observatory.md#reading-a-decision) shows the original and proposed actions, the route taken, trial counts and current prospective forecasts. A child inspector can show the numeric prediction consumed from a parent. A changed choice shows influence. Only one outcome occurs in the live world. Comparing alternatives still needs repeated trials.

### Order of work and a decisive test

1. **Start with trust.** On copies of the same resident, independently switch direct blending, feedback of specialist IDs and imagined rollouts on and off. Log the first changed choice and the comparable opportunities after it. This separates effects that active versus shadow combines. Check whether a specialist improves action ranking or just predicts poor circumstances. Keep the active residents intact as references.
2. **Introduce one open-ended model type.** Add arbitrary signal and delay prediction alongside today's four heads. Central KEV can create these specialists before it ever finishes a task. Reuse their outputs, and let Observer and Challenger compete for the same spare budget. Compare against simple co-occurrence, the current four heads and each new role masked separately. Match elapsed compute as well as world steps.
3. **Run a continuous transfer challenge.** Give independent learners the same amount of experience in different worlds. In one long session vary names, locations, availability of controls and the delay between an action and its effects. Mix familiar and new combinations. Use a separate renamed-only control that preserves location evidence. Reverse a previously reliable association and later restore it. Ask for a new combination that requires a remembered request, perception, motion, waiting and a response. Keep scoring before each update, with uninterrupted learning.
4. **Decide based on reuse.** Count how many independent episodes, steps and milliseconds it takes to adapt and recover. Report completion by difficulty, prediction error, changes caused by disabling a parent, new versus reused models, successful old behavior retained, working memory and checkpoint size. Report variation across independently raised KEVs. Keep the three-role system only if it improves transfer or recovery for comparable cost. If all the apparent gains survive masking the specialist outputs, the claim of useful composition has failed.

The old 512 MiB database cap stopped both live learners. [Cross-channel links](../pattern_lab/expert_associations.py) now use integer IDs for repeated names. The database limit is 5 GiB for each resident. The [graph projection](../pattern_lab/network_view.py) packs the same specialist definitions into shorter records before applying the 8 MiB message boundary. Growth still pauses at 75% of either boundary. The graph can therefore fill before the database. See [storage and supervision](observatory.md#containment-and-limits) for operational limits.

### Reproducing the matched test

The operator needs the private paused checkpoint and its journal. The [summary CSV](../experiments/specialist-routing.csv) contains per-case observations from the evaluator, with no checkpoint, teaching examples or private journal content. The two commands below run one paired schedule on disposable copies. Use seeds 28 through 37 for the recorded series. The original resident image ID begins with `a56a431c37c2`.

```sh
python3 -B ops/lineage.py trial paused-specialists-kev-zero \
  --variant relational --mixture active --probes 5 --seed 28 --sampled --image kev-agents-resident
python3 -B ops/lineage.py trial paused-specialists-kev-zero \
  --variant relational --mixture shadow --probes 5 --seed 28 --sampled --image kev-agents-resident
```

Compare schedule digests and parent identities before comparing outcomes. The [accelerated supervisor](../ops/trial.py) advances a simulated clock. Its waits skip the extra consolidation call used during real-time waits in the [live supervisor](../pattern_lab/resident.py). Online feedback continues in both modes. This limits the conclusions about the timing of a long live run. The study does not establish general intelligence.

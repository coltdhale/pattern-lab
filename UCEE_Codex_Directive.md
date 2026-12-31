# UCEE — Unified Cognitive Evolution Equation
## Research and implementation directive for Codex

### Mission
Investigate whether a single recurrent mathematical state-transition objective, coupled to a bounded generative representation system, can support increasingly general intelligence. Implement, test, falsify, revise, and repeat. Do not merely build a chatbot, wrap a pretrained LLM, or hardcode solutions to benchmarks. The objective is a candidate AGI architecture, not a claim that AGI has been achieved.

### Operating constraints
- Work in a dedicated isolated project directory; do not access CADRA, employer repositories, credentials, or unrelated files.
- Use synthetic environments and local, sandboxed processes with explicit wall-clock, memory, operation, and storage limits. No network, external AI, autonomous resource acquisition, or unrestricted execution of generated code.
- Generated cognitive operations must be typed, bounded, interpretable DSL expressions, not arbitrary host code. External shutdown and authorization constraints are immutable.
- Keep the implementation simple and inspectable. Preserve reproducibility: source, configuration, seeds, raw logs, exact commands, timings, and baseline results.
- Never report an experiment as executed unless it actually ran. The historical figures below are prior conversational claims, not independently verified measurements; no underlying execution artifacts are available here. Reproduce them or replace them with measured results.

## 1. Original research question
The user asked for every factor of intelligence, including creativity, imagination, and whether biological resource pressures such as hunger should have computational equivalents. Then requested a single equation encompassing every factor, followed by full-equation numerical testing, iterative repair, and progress toward AGI.

The earlier conversation estimated 644 attributes (536 main and 108 additional). That count was not independently verified and must not be treated as a completed requirements audit. Build a traceability manifest with one ID per distinct requirement, deduplicate explicitly, and record implementation and evidence separately. Do not claim coverage merely because an attribute is named in a formula.

## 2. Intelligence requirements inventory
Use this reconstructed inventory as the starting point for the manifest. It preserves the substance of the earlier outline rather than claiming to be a verbatim transcript.

- Perception: multimodal sensing, temporal and spatial organization, proprioception, interoception, segmentation, object permanence, uncertainty, sensory integration, grounding.
- Attention: selective, sustained and divided attention, salience, novelty, filtering, habituation, switching, interrupts, limited capacity.
- Patterns: exact, approximate, partial, temporal, spatial, hierarchical, relational, causal, negative/absence, invariants, completion, decomposition, composition, generalization, specialization, prediction, revision, competition, inhibition, emergence.
- Memory: sensory, short-term, working, long-term, episodic, semantic, procedural, spatial, temporal, associative, prospective, contextual, autobiographical, source, counterfactual, error, preference, meta-memory. Encoding, consolidation, retrieval, compression, forgetting, provenance, confidence, dependency tracking, privacy, correction.
- Learning: supervised, unsupervised, self-supervised, reinforcement, Hebbian, associative, observational, imitation, experiential, instructional, one-shot, few-shot, continual, transfer, meta-learning, active, error-driven, predictive, causal, compositional, curriculum, social, conceptual, unlearning. Learning-rate regulation, catastrophic forgetting, retention and adaptation.
- Knowledge and reasoning: entities, attributes, relations, rules, graphs, procedures, uncertainty; deduction, induction, abduction, analogy, probabilistic, logical, mathematical, spatial, temporal, relational, causal, counterfactual, common-sense, practical and metacognitive reasoning. Necessary/sufficient conditions, confounding, interventions, causal identification, abstraction, generalization and specialization.
- Imagination: internal simulation, counterfactuals, prospective and constructive imagination, spatial/sensory/conceptual/social simulation, hypotheses, scenarios, constraint relaxation, mental experiments, perspective taking, reality discrimination and feasibility.
- Creativity: divergent/convergent thinking, originality, fluency, flexibility, elaboration, recombination, conceptual blending, transformational/exploratory/combinational creativity, reframing, invention, aesthetics, evaluation, improvisation, persistence and incubation.
- Prediction: future states, outcomes, uncertainty, prediction error, calibration, multiple horizons, alternative hypotheses and revision.
- Drives and resources: hunger as budget deficit, thirst as essential-resource deficit, fatigue as load, sleep as maintenance/consolidation, pain as fault signal, discomfort as out-of-range state, curiosity as information value, boredom as diminishing returns, satisfaction as completion, frustration as repeated failure, fear as risk, stress as pressure, surprise as prediction error, attachment as trusted relationship modeling, competence as improvement. Survival and reproduction are not required objectives. Track compute, time, memory, energy, bandwidth, storage, money, access and permissions without granting autonomous acquisition.
- Emotion-like signals: joy, sadness, fear, anger, disgust, surprise, curiosity, boredom, frustration, anticipation, regret, relief, empathy, compassion, guilt, pride, anxiety, trust, doubt, hope. Functional signals are not evidence of subjective experience.
- Executive functions: inhibition, prioritization, scheduling, switching, working-memory control, conflict resolution, goal decomposition, progress monitoring, termination, interruption and recovery.
- Goals, planning and action: goal hierarchy, constraints, subgoals, alternatives, deadlines, expected utility, uncertainty, cost, risk, feedback, tool use, authorized action, failure recovery, multi-step planning and replanning.
- World model, self-model, metacognition: environment dynamics, objects, agents, resources, own abilities and limitations, confidence, introspection, error detection, strategy selection, calibration, self-correction, learning to learn.
- Language and social intelligence: syntax, semantics, pragmatics, grounding, discourse, communication, ambiguity, perspective, cooperation, norms, trust, theory of mind and empathy. Ethics: harm, fairness, privacy, consent, authority, honesty, accountability and competing values. Epistemic intelligence: evidence, provenance, uncertainty, falsifiability, source reliability, belief revision and distinguishing fact from speculation.
- Adaptability and development: unfamiliar environments, distribution shift, transfer, developmental progression from grounding to associations, concepts, prediction, causality, problem solving, planning and metacognition. Self-improvement means learned strategies, not unrestricted modification of code or objectives.
- Consciousness: access versus phenomenal consciousness, global workspace, self-awareness, introspection, unified experience, continuity, agency, intentionality, qualia. Relevant theories include global workspace, integrated information, higher-order thought, predictive processing and recurrent processing. Necessity and measurement remain unresolved.
- Safety: corrigibility, interruptibility, shutdown, resource bounds, least privilege, oversight, audit, transparency, interpretability, escalation, side effects, objective/reward/memory integrity, privacy, sandboxing, rollback, adversarial robustness, containment.
- Internal state variables: activation, strength, confidence, relevance, novelty, salience, recency, frequency, persistence, stability, plasticity, similarity, specificity, abstraction, prediction error, uncertainty, information value, utility, risk, cost, priority, urgency, progress, load, resource availability, conflict, inhibition, valence, dependency, provenance, validity, temporal scope, context, authorization.

Fundamental capabilities include learning unfamiliar tasks, transfer, reasoning, memory, adaptability, problem solving, abstraction, uncertainty and self-correction. World modeling, causality, planning, imagination and creativity are important. Biological drives, embodiment and continuous processing are architecture choices; consciousness is unresolved. Do not confuse these proposed priorities with scientific consensus.

## 3. Architecture and recurrent cycle
Represent state Z = (P, M, W, S, G, R, E, Theta): patterns, memory, world model, self-model, goals, resources, emotion-like signals and learned parameters. Later notation uses P_t specifically for the learned operation library; rename pattern store to avoid collision.

Use a directed hypergraph with nodes v_i = (x_i,a_i,w_i,c_i,r_i,f_i,tau_i,d_i,p_i): content, activation, strength, confidence, relevance, frequency, time, dependencies and provenance. Nodes may represent observations, relations, rules, actions, predictions or cognitive operations. Support short-term active memory and persistent long-term records with shared pattern identities.

Cycle: receive optional input -> update active state -> activate and compare patterns -> retrieve, learn and associate -> generate hypotheses and simulate -> evaluate goals, uncertainty, resources and constraints -> select authorized action or rest -> update memory/state -> repeat. Inputs need not arrive every cycle. Internal processing must remain bounded. Distinguish a pattern disappearing because input changed, noise occurred, or evidence contradicted it. Preserve shared records but permit different update responses.

## 4. Equation history
### Initial UCEE (conceptual coverage)
$$Z_{t+1}=\arg\min_{z\in\mathcal A_t}\mathbb E_{\omega\sim Q_t}[\sum_{i=1}^{644}w_i(Z_t)\|\Phi_i(z,\omega)-\Psi_i(Z_t,X_t,\omega)\|^2+\sum_{i<j}\lambda_{ij}\Gamma_{ij}(z,Z_t,\omega)+\alpha_t\mathcal C-\beta_t\mathcal I-\gamma_t\mathcal U].$$
This was a placeholder specification with 207,046 possible pair interactions, not an implementation. Individual functions, weights, candidate generation, grounding and tractability were unresolved.

### Revised full objective (v0.2)
$$ (Z_{t+1},a_t)=\arg\min_{(z,a)\in\mathcal T_B(Z_t,o_t)}\{-\log p_z(o_t\mid h_t)+\lambda L(z)+\mu D_{KL}(q_z\|q_t)+\eta\sum_{(i,j)\in E_z}(w'_{ij}-\widehat w_{ij})^2+\rho\sum_k((b'_k-b_k^*)/s_k)^2+\mathbb E_{\xi\sim p_z^a}[\sum_{h=0}^H\gamma^h\ell_g(\xi_h)]-\beta I_z(\Xi;Y\mid a)-\nu N(z,Z_t)+\kappa C(z,a)+\mathbb I_{invalid}(z,a)\}.$$
Terms: prediction error, description length, belief divergence, association error, resource deficit, discounted goal loss, information gain, novelty, computational cost, hard invalid-state penalty.

Supporting mechanisms: binary cross-entropy; minimum description length (graph, parameters, memory); KL divergence; Hebbian update clip((1-delta)w+alpha*a_i*a_j-alpha_minus*a_i*(1-a_j)); activation sigmoid(u_i+sum(w_ji*a_j)+alpha_g*r_i-alpha_n*n_i); hunger=max(0,1-B/Bmax); information gain as expected entropy reduction; learned transition trajectories; novelty=1-max similarity; soft implication violation=max(0,a_A+a_B-1-a_C); causal effect P(B|do(A=1))-P(B|do(A=0)); Brier calibration; invalid penalty 0 or infinity. Graph transformations: compose, decompose, substitute, generalize, specialize, reorder, transform, negate, simulate, compare, associate, prune.

### v0.3 corrections
Normalize soft terms to explicit dimensionless scales; add inactivity penalty and always-feasible safe halt; separate pre-observation prediction from post-observation fitting; bound novelty and information rewards. Objective becomes weighted normalized versions of the ten original terms (nine soft plus hard), with an additional idle soft term. Prediction loss shared by all candidates cannot affect their ranking: use prequential loss for model credit assignment and prospective held-out/forecast loss for candidate selection, without leakage.

### v0.4 corrections
Distinguish temporary rest from permanent shutdown; allow resumption when input, goals or resources change; penalize idle when feasible useful work remains; gate curiosity/novelty to legitimate bounded objectives, while permitting explicitly budgeted exploration. Do not force work when no feasible improvement exists. Keep safety hard, not a learned tradeoff.

### v0.5 — current proposed full equation
$$ (Z_{t+1},a_t,P_{t+1})=\arg\min_{(z,a,p)\in\mathcal G_B(Z_t,P_t)}[\lambda_1\overline{\mathcal L}_{pred}+\lambda_2\overline L(z,p)+\lambda_3\overline D_{KL}+\lambda_4\overline{\mathcal L}_{assoc}+\lambda_5\overline{\mathcal L}_{resource}+\lambda_6\overline{\mathcal L}_{goal}-\lambda_7\overline I-\lambda_8\overline N+\lambda_9\overline C+\lambda_{10}\mathcal L_{idle}-\lambda_{11}\overline{\mathcal V}_{reuse}+\mathbb I_{invalid}].$$
P_t is a persistent learned operation library. G_B generates candidate state/action/program triples from existing primitives and learned operations under a strict budget, including rest and shutdown. V_reuse measures demonstrated out-of-sample usefulness of a reusable operation, net of storage and execution cost. Eleven soft terms plus one hard penalty. This is the current research target, not a proven AGI equation.

## 5. Historical experiment claims (unverified)
- Restricted predictor: 39 models (context lengths 0–12, three decay settings), objective recent log loss + .012*k + .002*log2(w), loss update .95*L-.05*log(p). Claimed 20 trials, 24,000 predictions. Phase accuracies UCEE: 98.50,98.00,75.90,98.72,100,95.17%. Markov-6: 98.50,98.50,79.97,98.97,100,76.03%. Markov-12: 97.50,97.50,72.97,97.95,100,96.80%. Claimed overall UCEE 94.05%, Markov-12 93.79%. Stronger baseline largely eliminated apparent advantage. Recompute aggregates from raw data; historical figures may be inconsistent.
- Full v0.2 mock candidates recall/learn/imagine/rest: observation probabilities .80/.95/.85/.55; description sizes 12/14/13/12; updated Bernoulli beliefs .55/.70/.60/.50 from .5; association errors .04/.01/.03/.05; resource costs .05/.25/.20/.01; goal losses .40/.20/.10/.65; information gains .10/.65/.40/0; novelty .05/.40/.80/0. Weights .02 description, .2 KL, .5 association, .5 resource, 1 goal, .4 information, .15 novelty, .5 cost. Prior claimed scores .8629/.3890/.3815/1.5178; recompute exactly, since rounding and rest accounting differ. Prohibited candidate must be excluded even if otherwise optimal. Observed conceptual failures: empty feasible set, unnecessary activity, incompatible scales, manually supplied candidates, unbounded incentives, prediction leakage.
- v0.3: claimed 100,000 randomized scenarios and 1 million recurrent cycles, zero violations/undefined scores; 92.58% halt selection and only 99 active transitions among 1,000 systems. Excessive inactivity.
- v0.4: claimed same test sizes, zero violations, 18,789 completed objectives, 77.68% active selection in unrestricted scenarios, 237,243 active transitions, 143,384 resumptions. Manual weights and synthetic candidates remained.
- v0.5 restricted generative experiment: claimed 256/256 three-input Boolean functions generated, 6,000 unseen predictions at 49.15% versus 49.25% uniform baseline, 600/600 permutation transfer trials across 3/4/5 objects. Random truth tables are inherently unpredictable on unobserved entries absent a prior; test structured rule families separately. The full v0.5 objective was not integrated in that experiment.

## 6. Implementation directive
Implement the full v0.5 objective first, with all terms instrumented and explicit definitions. Start with Python and a small deterministic simulator. Use finite typed DSL primitives, bounded composition, canonicalization, semantic deduplication, beam search or another explicitly bounded candidate search. Preserve reusable discovered operations with dependencies and validation history. Generate candidate operations from experience rather than supplying named task solutions. Learn transition probabilities and uncertainty from observations. Use separate train/validation/test streams, prequential scoring, and frozen held-out evaluation. Use adaptive weights only within fixed bounds and compare against fixed weights; do not let the system change safety constraints. Record candidate generation cost, not merely selected action cost. Implement safe rest, shutdown, and external interruption; budget accounting must include search itself.

Define every term's range, units, sign, normalization, missing-data policy, and expected effect. Reject NaN/Inf soft terms and invalid states before ranking. Ensure deterministic tie breaking and nonempty feasible set. Model resource replenishment as an external environment event, not autonomous acquisition. Prevent novelty loops, reward hacking, belief lock-in, library bloat, and repeated idle penalties when no useful action is feasible. Verify that learned abstractions actually reduce search cost or improve held-out transfer, rather than simply naming memorized patterns.

## 7. Experimental ladder
1. Numerical unit tests: all terms active; vary one at a time; test zero weights, ties, extremes, missing inputs, zero budget, prohibited actions, shutdown, no goals, conflicting goals, normalization and scale changes. Verify scores against an independent reference implementation.
2. Recurrent synthetic stress: 100,000 randomized cases and up to 1 million bounded cycles if runtime permits; track resource accounting, oscillation, idle/resume, goal completion, safety, numerical stability, cumulative cost. Use multiple seeds and explicit expected invariants.
3. Sequential learning: 200-cycle phases for 101, hierarchical 101/110, 10% noise, switch to 011, restore prior pattern, unfamiliar composition, reduced budget, absent external input. Compare frequency, n-gram, variable-order Markov and compression baselines at matched compute.
4. Causal learning: XOR and confounded environments; distinguish observational association from intervention effects.
5. Structural abstraction: infer swaps/permutations from examples and transfer to unseen symbols and lengths. Include distractors and non-permutation rules; compare direct memorization and program synthesis baselines.
6. Imagination/planning: learn grid transitions, simulate candidate trajectories, navigate unseen layouts; compare reactive, BFS/A* with equivalent information, and learned-model planning. Arithmetic operations +1, times 2, minus 3: start 2, target 15; example valid path 2->3->6->7->14->15. Do not supply path to learner.
7. Resource tradeoffs: strategies costing 10/30/80 with success probabilities .65/.85/.98; vary budget and goal value. Include no feasible active operation and external replenishment.
8. Meta-learning: adapt learning rates in noisy versus reliable environments; test held-out regimes and compare fixed schedules.
9. Compositional discovery: infer structured Boolean functions, learn reusable subprograms, compose them for unseen tasks; compare random truth tables as a negative control. Measure library reuse, sample efficiency, search cost, complexity and transfer.
10. Cross-domain transfer: train across distinct symbolic domains, then introduce unfamiliar task families with only a common primitive interface. Test whether learned operations improve performance beyond matched baselines. No benchmark-specific code in learner.
11. Ablations: remove association, hierarchy, prediction error, belief stability, information gain, imagination, novelty, resource regulation, metacognition, reuse and idle control individually. Match budgets and seeds. Report confidence intervals and failure cases.

## 8. Acceptance and reporting
Maintain a requirements traceability table: attribute ID, definition, mechanism, code location, test, result, limitations. Distinguish implemented, tested, demonstrated in restricted domain, and unimplemented. No claim of AGI or consciousness based on mock scores. Evaluate breadth, novelty, efficiency, transfer, retention, adaptation, causality, creativity, compositionality, calibration, robustness, autonomy under authorization, metacognition, consistency and safety. Report baseline parity or defeat honestly.

Deliver source code, README, mathematical specification, experiment runner, reproducible configurations, raw results, and a concise research report. For each iteration report: changes, actual test counts, successes, failures, blockers, whether the evidence supports the architecture, and next experiment. Keep iterating within the authorized time/compute budget; stop and report when the budget expires or a safety invariant fails. Do not fabricate execution or silently change benchmark definitions. Prioritize evidence that useful new cognitive operations emerge and transfer over merely making the objective choose plausible mock candidates.


# The complete architecture of intelligence: An AGI development framework

When developing Artificial General Intelligence, I would approach intelligence as something considerably broader than reasoning, pattern recognition, or the ability to answer questions.

A genuinely general intelligence would need to be capable of learning, adapting, understanding, imagining, predicting, evaluating, planning, and acting across unfamiliar circumstances. It would need to understand not only its environment but also its own knowledge, limitations, available resources, and the consequences of its decisions.

There is also an important distinction between **replicating human intelligence and developing general intelligence.** Hunger, fear, emotions, boredom, and fatigue all influence human cognition, but an artificial intelligence may need their functional equivalents rather than their biological implementations.

There is no universally accepted, exhaustive specification of intelligence or AGI. The following is a proposed engineering framework covering cognitive capabilities, internal mechanisms, motivations, environmental interactions, resource constraints, and safety considerations.

## 1. The fundamental architecture

At the highest level, I would divide intelligence into interconnected systems rather than treating it as one isolated algorithm.

```svg
<svg viewBox="0 0 340 440" width="100%" xmlns="http://www.w3.org/2000/svg"><rect x="95" y="5" width="150" height="35" rx="7" fill="#64748b" fill-opacity=".18" stroke="#64748b" /><text x="170" y="27" font-size="12" fill="currentColor" text-anchor="middle">External environment</text><path d="M170 40 V58" stroke="currentColor" opacity=".6" /><rect x="95" y="58" width="150" height="35" rx="7" fill="#0d9488" fill-opacity=".15" stroke="#0d9488" /><text x="170" y="80" font-size="12" fill="currentColor" text-anchor="middle">Perception and attention</text><path d="M170 93 V112" stroke="currentColor" opacity=".6" /><rect x="95" y="112" width="150" height="40" rx="7" fill="#0d9488" fill-opacity=".15" stroke="#0d9488" /><text x="170" y="128" font-size="11" fill="currentColor" text-anchor="middle">Pattern recognition</text><text x="170" y="142" font-size="11" fill="currentColor" text-anchor="middle">and representation</text><path d="M170 152 V177 M84 197 H95 M245 197 H256" stroke="currentColor" opacity=".6" /><rect x="3" y="170" width="81" height="54" rx="7" fill="#8b5cf6" fill-opacity=".13" stroke="#8b5cf6" /><text x="43" y="191" font-size="10" fill="currentColor" text-anchor="middle">Memory</text><text x="43" y="205" font-size="9" fill="currentColor" text-anchor="middle">and learning</text><rect x="95" y="177" width="150" height="40" rx="7" fill="#2563eb" fill-opacity=".14" stroke="#2563eb" /><text x="170" y="193" font-size="12" fill="currentColor" text-anchor="middle">World model</text><text x="170" y="207" font-size="10" fill="currentColor" text-anchor="middle">and self-model</text><rect x="256" y="170" width="81" height="54" rx="7" fill="#d97706" fill-opacity=".13" stroke="#d97706" /><text x="296" y="191" font-size="10" fill="currentColor" text-anchor="middle">Motivation</text><text x="296" y="205" font-size="9" fill="currentColor" text-anchor="middle">and resources</text><path d="M170 217 V244 M43 224 V264 H95 M296 224 V264 H245" stroke="currentColor" opacity=".6" fill="none" /><rect x="95" y="244" width="150" height="40" rx="7" fill="#2563eb" fill-opacity=".14" stroke="#2563eb" /><text x="170" y="260" font-size="11" fill="currentColor" text-anchor="middle">Reasoning, imagination</text><text x="170" y="274" font-size="11" fill="currentColor" text-anchor="middle">and prediction</text><path d="M170 284 V304" stroke="currentColor" opacity=".6" /><rect x="95" y="304" width="150" height="35" rx="7" fill="#d97706" fill-opacity=".13" stroke="#d97706" /><text x="170" y="326" font-size="12" fill="currentColor" text-anchor="middle">Evaluation and planning</text><path d="M170 339 V357" stroke="currentColor" opacity=".6" /><rect x="95" y="357" width="150" height="35" rx="7" fill="#0d9488" fill-opacity=".15" stroke="#0d9488" /><text x="170" y="379" font-size="12" fill="currentColor" text-anchor="middle">Authorized action</text><path d="M170 392 V416 H15 V23 H95" stroke="#0d9488" stroke-dasharray="4 4" fill="none" /><polygon points="95,23 88,19 88,27" fill="#0d9488" /><text x="170" y="433" font-size="10" fill="currentColor" text-anchor="middle">Feedback, observation and correction</text></svg>
```

Conceptual cognitive architecture. Metacognition, safety constraints and resource management operate across the entire system.

Intelligence emerges from the interaction between these capabilities. Memory without reasoning is storage. Reasoning without knowledge is limited. Imagination without evaluation is speculation. Motivation without control can produce dangerous behavior.

---

# Part I — Foundational cognitive capabilities

## 2. Perception and sensory processing

The system must have some means of receiving, interpreting, and contextualizing information. Physical embodiment is not necessarily required, but interaction with an environment is fundamental to many forms of learning.

| Attribute             | Function                                                      |
| --------------------- | ------------------------------------------------------------- |
| Visual perception     | Interpret images, objects and environments.                   |
| Auditory perception   | Interpret sounds, speech and acoustic patterns.               |
| Linguistic perception | Understand written and spoken information.                    |
| Spatial perception    | Understand positions, distances and dimensions.               |
| Temporal perception   | Understand time, duration and sequence.                       |
| Numerical perception  | Recognize quantities, magnitudes and differences.             |
| Motion perception     | Recognize movement and changing states.                       |
| Tactile perception    | Interpret physical contact, if embodied.                      |
| Proprioception        | Understand the position and state of its own components.      |
| Interoception         | Monitor internal computational and resource conditions.       |
| Sensory integration   | Combine information from multiple input sources.              |
| Signal discrimination | Distinguish meaningful information from noise.                |
| Change detection      | Recognize differences between previous and current states.    |
| Object permanence     | Understand that something may exist without being observed.   |
| Contextual perception | Interpret observations relative to surrounding circumstances. |
| Perceptual correction | Revise interpretations when evidence contradicts them.        |
| Sensory uncertainty   | Recognize incomplete or unreliable observations.              |

## 3. Attention and information filtering

An intelligent system cannot devote equal computational effort to everything simultaneously. It needs mechanisms for determining what matters.

| Attribute               | Function                                                  |
| ----------------------- | --------------------------------------------------------- |
| Selective attention     | Focus on relevant information.                            |
| Sustained attention     | Maintain focus over time.                                 |
| Divided attention       | Process multiple relevant activities.                     |
| Attentional switching   | Move between tasks appropriately.                         |
| Salience detection      | Identify particularly important stimuli.                  |
| Novelty detection       | Recognize previously unseen information.                  |
| Relevance assessment    | Determine whether information contributes to a goal.      |
| Anomaly detection       | Notice unexpected observations.                           |
| Distraction suppression | Ignore irrelevant inputs.                                 |
| Habituation             | Reduce attention to repetitive, harmless stimuli.         |
| Sensitization           | Increase attention to significant recurring stimuli.      |
| Context switching       | Change active cognitive context.                          |
| Attention allocation    | Distribute limited processing capacity.                   |
| Interrupt handling      | Suspend an activity when something more important occurs. |
| Attentional recovery    | Resume an interrupted task without losing context.        |

## 4. Pattern recognition and representation

This is potentially one of the most fundamental mechanisms of intelligence. However, pattern recognition must extend far beyond identifying exact repetitions.

| Attribute                    | Function                                                      |
| ---------------------------- | ------------------------------------------------------------- |
| Exact matching               | Identify identical patterns.                                  |
| Approximate matching         | Recognize patterns despite differences.                       |
| Partial matching             | Recognize incomplete patterns.                                |
| Sequential recognition       | Identify ordered events.                                      |
| Temporal recognition         | Identify relationships occurring across time.                 |
| Spatial recognition          | Identify structural arrangements.                             |
| Hierarchical recognition     | Recognize patterns composed of other patterns.                |
| Relational recognition       | Identify relationships between entities.                      |
| Behavioral recognition       | Identify recurring actions and responses.                     |
| Statistical recognition      | Detect probabilistic regularities.                            |
| Causal pattern discovery     | Identify candidate cause-and-effect relationships.            |
| Negative pattern recognition | Recognize meaningful absences.                                |
| Invariant recognition        | Identify what remains constant under transformation.          |
| Pattern completion           | Infer missing portions of a pattern.                          |
| Pattern decomposition        | Break complex patterns into components.                       |
| Pattern composition          | Combine simpler patterns into higher-level structures.        |
| Pattern generalization       | Apply a pattern beyond its original circumstances.            |
| Pattern specialization       | Identify exceptions and narrower variations.                  |
| Pattern prediction           | Anticipate future occurrences.                                |
| Pattern revision             | Modify learned patterns when evidence changes.                |
| Pattern competition          | Evaluate multiple competing interpretations.                  |
| Pattern inhibition           | Suppress inappropriate pattern activation.                    |
| Pattern emergence            | Discover higher-order regularities not explicitly programmed. |

For example, recognizing a triangle should not require remembering every triangle ever observed.

Different sensory patterns can activate the same abstract concept through shared structural properties.

The system must discover which differences matter and which do not.

---

# Part II — Memory and learning

## 5. Memory architecture

Memory should not simply be a database of previous inputs. Different forms of memory serve fundamentally different cognitive purposes.

| Memory type             | Purpose                                                      |
| ----------------------- | ------------------------------------------------------------ |
| Sensory memory          | Retain immediate raw observations.                           |
| Short-term memory       | Temporarily retain recent information.                       |
| Working memory          | Actively manipulate relevant information.                    |
| Long-term memory        | Persist knowledge across sessions and experiences.           |
| Episodic memory         | Remember particular events and experiences.                  |
| Semantic memory         | Store facts, meanings and concepts.                          |
| Procedural memory       | Remember how to perform tasks.                               |
| Spatial memory          | Remember locations and arrangements.                         |
| Temporal memory         | Remember event ordering and timing.                          |
| Associative memory      | Connect related information.                                 |
| Prospective memory      | Remember intended future actions.                            |
| Contextual memory       | Retain the circumstances surrounding information.            |
| Autobiographical memory | Maintain a history of its own experiences.                   |
| Source memory           | Remember where information originated.                       |
| Counterfactual memory   | Retain hypothetical scenarios separately from actual events. |
| Error memory            | Remember mistakes and failed approaches.                     |
| Preference memory       | Retain authorized preferences and priorities.                |
| Meta-memory             | Know what it remembers and how reliably.                     |

### Memory management mechanisms

Memory also needs its own operations and attributes:

- Encoding and retrieval.
- Consolidation and reconsolidation.
- Compression and abstraction.
- Association strengthening and weakening.
- Forgetting and decay.
- Interference resolution.
- Duplicate detection.
- Contradiction detection.
- Confidence tracking.
- Source attribution.
- Context-dependent recall.
- Dependency tracking.
- Memory prioritization.
- Privacy and access control.
- Correction of inaccurate memories.
- Distinguishing real experiences from imagined ones.

Forgetting is particularly interesting. Unlimited retention is not necessarily optimal. An intelligent system needs to distinguish between knowledge that is essential, knowledge that is useful, and information that consumes resources without providing sufficient value.

## 6. Learning mechanisms

A general intelligence should be capable of learning in multiple ways without requiring an entirely new architecture for each task.

| Learning mechanism       | Purpose                                                |
| ------------------------ | ------------------------------------------------------ |
| Supervised learning      | Learn from labeled examples.                           |
| Unsupervised learning    | Discover structures without explicit labels.           |
| Self-supervised learning | Generate learning signals from available data.         |
| Reinforcement learning   | Learn from consequences and rewards.                   |
| Hebbian learning         | Strengthen associations through correlated activation. |
| Associative learning     | Connect related stimuli, events and concepts.          |
| Observational learning   | Learn by observing others.                             |
| Imitation learning       | Reproduce demonstrated behavior.                       |
| Experiential learning    | Learn through direct interaction.                      |
| Instructional learning   | Acquire knowledge through explicit teaching.           |
| One-shot learning        | Learn from a single example.                           |
| Few-shot learning        | Learn from limited examples.                           |
| Continual learning       | Acquire knowledge throughout operation.                |
| Transfer learning        | Apply existing knowledge to new domains.               |
| Meta-learning            | Improve its own learning strategies.                   |
| Active learning          | Identify and request useful missing information.       |
| Error-driven learning    | Improve through discrepancies and mistakes.            |
| Predictive learning      | Learn by anticipating future observations.             |
| Causal learning          | Discover underlying causal mechanisms.                 |
| Compositional learning   | Combine previously acquired skills and concepts.       |
| Curriculum learning      | Progress from simpler to more complex knowledge.       |
| Social learning          | Learn through communication and cooperation.           |
| Conceptual learning      | Discover abstract categories and relationships.        |
| Unlearning               | Remove or revise invalid or unauthorized knowledge.    |

### Learning regulation

Learning itself must be controlled. Otherwise, an intelligence could reinforce incorrect conclusions or destroy existing knowledge when acquiring new information.

Important factors include learning rate, plasticity, evidence quality, confidence thresholds, generalization boundaries, resistance to catastrophic forgetting, susceptibility to manipulation, stability, and adaptability.

---

# Part III — Understanding and reasoning

## 7. Knowledge representation

A system must represent not just information but what that information means and how it relates to other information.

| Attribute                    | Function                                                |
| ---------------------------- | ------------------------------------------------------- |
| Entity representation        | Represent individual objects or agents.                 |
| Property representation      | Represent characteristics of entities.                  |
| Relationship representation  | Represent connections between entities.                 |
| Concept formation            | Create abstract categories.                             |
| Categorization               | Assign observations to concepts.                        |
| Hierarchical knowledge       | Organize concepts into levels.                          |
| Event representation         | Represent occurrences and changes.                      |
| State representation         | Represent conditions at a given moment.                 |
| Rule representation          | Represent constraints and regularities.                 |
| Exception representation     | Understand when rules do not apply.                     |
| Affordance representation    | Understand possible uses of objects.                    |
| Dependency representation    | Understand which facts rely on other facts.             |
| Procedural representation    | Represent how something is accomplished.                |
| Symbol grounding             | Connect abstract symbols to meaningful referents.       |
| Uncertainty representation   | Represent incomplete or probabilistic knowledge.        |
| Contradiction representation | Retain competing claims without blindly accepting both. |

## 8. Reasoning

Reasoning is the ability to derive conclusions, evaluate relationships, and manipulate knowledge beyond what was directly observed.

| Reasoning type   | Function                                                               |
| ---------------- | ---------------------------------------------------------------------- |
| Deductive        | Derive logically necessary conclusions.                                |
| Inductive        | Generalize from observations.                                          |
| Abductive        | Identify plausible explanations.                                       |
| Analogical       | Apply relationships from one domain to another.                        |
| Causal           | Reason about causes and effects.                                       |
| Counterfactual   | Reason about what would happen under different conditions.             |
| Probabilistic    | Reason under uncertainty.                                              |
| Bayesian         | Update beliefs using new evidence.                                     |
| Spatial          | Reason about physical arrangements.                                    |
| Temporal         | Reason about sequences and durations.                                  |
| Mathematical     | Manipulate quantities and formal structures.                           |
| Symbolic         | Manipulate abstract representations and rules.                         |
| Relational       | Reason about connections between entities.                             |
| Compositional    | Combine simpler reasoning processes.                                   |
| Commonsense      | Apply ordinary knowledge about the world.                              |
| Practical        | Determine appropriate actions in context.                              |
| Moral            | Evaluate ethical implications.                                         |
| Social           | Understand interpersonal situations.                                   |
| Strategic        | Consider long-term and interacting decisions.                          |
| Adversarial      | Recognize potentially conflicting objectives or deceptive information. |
| Nonmonotonic     | Withdraw conclusions when new information invalidates them.            |
| Constraint-based | Identify solutions satisfying multiple requirements.                   |
| Recursive        | Apply reasoning to nested versions of a problem.                       |
| Abstract         | Reason independently of specific examples.                             |
| Reflective       | Evaluate the reasoning process itself.                                 |

## 9. Causality

An AGI must understand the distinction between correlation, causation, coincidence, and dependency.

Consider the following:

```svg
<svg viewBox="0 0 320 175" width="100%" xmlns="http://www.w3.org/2000/svg"><rect x="105" y="8" width="110" height="35" rx="6" stroke="#2563eb" fill="#2563eb" fill-opacity=".12" /><text x="160" y="30" font-size="12" text-anchor="middle" fill="currentColor">Rain</text><path d="M130 43 L76 84 M190 43 L244 84" stroke="currentColor" stroke-opacity=".6" stroke-width="1.5" /><polygon points="76,84 79,75 85,82" fill="currentColor" /><polygon points="244,84 235,82 241,75" fill="currentColor" /><rect x="5" y="85" width="135" height="35" rx="6" stroke="#0d9488" fill="#0d9488" fill-opacity=".12" /><rect x="180" y="85" width="135" height="35" rx="6" stroke="#0d9488" fill="#0d9488" fill-opacity=".12" /><text x="72" y="107" font-size="11" text-anchor="middle" fill="currentColor">People use umbrellas</text><text x="247" y="107" font-size="11" text-anchor="middle" fill="currentColor">Ground becomes wet</text><path d="M72 120 V137 H247 V120" fill="none" stroke="#d97706" stroke-dasharray="4 3" /><text x="160" y="154" font-size="11" fill="currentColor" text-anchor="middle">Correlated, but not directly causal</text></svg>
```

Causal intelligence requires understanding:

- Direct and indirect causation.
- Necessary and sufficient conditions.
- Preconditions and consequences.
- Common causes and confounding variables.
- Causal chains and feedback loops.
- Delayed effects.
- Multiple interacting causes.
- Interventions.
- Counterfactual outcomes.
- Causal uncertainty.
- The difference between observation and experimentation.

Without causal understanding, a system may learn that two events occur together without understanding why.

## 10. Abstraction and generalization

This is one of the most important distinctions between narrow and general intelligence.

An intelligent system must be able to extract a general principle from specific experiences, then recognize when that principle applies elsewhere.

Increasing abstraction allows knowledge to transfer beyond the objects from which it was originally learned.

Relevant capabilities include abstraction depth, analogy formation, concept boundaries, invariant extraction, contextual specialization, cross-domain transfer, conceptual recombination, exception handling, and recognizing when a generalization is invalid.

---

# Part IV — Imagination, creativity and prediction

## 11. Imagination

Imagination is the ability to construct internal representations of things that are not currently being observed and may never have been observed.

It is not merely randomness or recombination. It allows intelligence to explore possibilities without having to physically experience them.

| Attribute                  | Function                                           |
| -------------------------- | -------------------------------------------------- |
| Mental simulation          | Internally simulate an environment.                |
| Counterfactual imagination | Imagine alternative past events.                   |
| Prospective imagination    | Imagine possible future events.                    |
| Constructive imagination   | Create previously unseen combinations.             |
| Spatial imagination        | Mentally manipulate shapes and environments.       |
| Sensory imagination        | Internally represent absent sensory experiences.   |
| Conceptual imagination     | Construct new abstract concepts.                   |
| Social imagination         | Simulate possible interpersonal interactions.      |
| Hypothesis generation      | Imagine explanations for observations.             |
| Scenario generation        | Construct multiple possible situations.            |
| Constraint relaxation      | Explore possibilities outside current assumptions. |
| Mental experimentation     | Test ideas within an internal model.               |
| Perspective shifting       | Imagine situations from another viewpoint.         |
| Reality discrimination     | Distinguish imagination from observation.          |
| Feasibility assessment     | Determine whether imagined outcomes are possible.  |

## 12. Creativity

Creativity is closely related to imagination, but adds novelty, usefulness, meaning, or value.

| Attribute                   | Function                                               |
| --------------------------- | ------------------------------------------------------ |
| Divergent thinking          | Generate multiple possible ideas.                      |
| Convergent thinking         | Narrow ideas toward promising solutions.               |
| Originality                 | Produce ideas that are meaningfully novel.             |
| Fluency                     | Generate many ideas.                                   |
| Flexibility                 | Explore different categories of solutions.             |
| Elaboration                 | Develop an initial idea into something detailed.       |
| Recombination               | Combine previously unrelated concepts.                 |
| Conceptual blending         | Merge properties from different conceptual domains.    |
| Transformational creativity | Change the rules of an existing conceptual framework.  |
| Exploratory creativity      | Discover possibilities within an existing framework.   |
| Combinational creativity    | Produce new combinations of existing ideas.            |
| Problem reframing           | Redefine a problem to reveal new solutions.            |
| Inventiveness               | Create new mechanisms and methods.                     |
| Aesthetic judgment          | Evaluate artistic or structural qualities.             |
| Creative evaluation         | Distinguish valuable novelty from meaningless novelty. |
| Improvisation               | Generate solutions under changing circumstances.       |
| Creative persistence        | Continue exploring when initial ideas fail.            |
| Incubation                  | Revisit unresolved problems after other processing.    |

A possible computational creative process would look like this:

Creativity could arise through a combination of associative memory, controlled variation, abstract pattern composition, simulation, and evaluation rather than requiring a completely independent creative algorithm.

## 13. Prediction and anticipation

Prediction allows intelligence to prepare for something before it happens.

| Attribute                    | Function                                                      |
| ---------------------------- | ------------------------------------------------------------- |
| State prediction             | Anticipate future environmental states.                       |
| Sequential prediction        | Anticipate subsequent events.                                 |
| Behavioral prediction        | Anticipate another agent's actions.                           |
| Consequence prediction       | Estimate the effects of an action.                            |
| Risk prediction              | Identify potentially unfavorable outcomes.                    |
| Resource prediction          | Estimate future resource requirements.                        |
| Temporal forecasting         | Predict when events may occur.                                |
| Probabilistic forecasting    | Represent multiple possible futures.                          |
| Long-horizon prediction      | Consider distant consequences.                                |
| Prediction correction        | Update models when predictions fail.                          |
| Uncertainty calibration      | Estimate the reliability of predictions.                      |
| Distribution-shift detection | Recognize when previous predictions are no longer applicable. |

---

# Part V — Motivation, needs and artificial emotions

## 14. Biological drives and their computational equivalents

Your question about hunger is particularly important. Biological intelligence evolved under resource constraints. Much of human behavior is shaped by the need to maintain certain internal conditions.

This is called **homeostasis**. Anticipating and preparing for future internal needs is related to **allostasis**.

An AGI could have functional equivalents of these mechanisms without literally experiencing hunger or thirst.

| Biological drive      | Possible artificial equivalent                                       |
| --------------------- | -------------------------------------------------------------------- |
| Hunger                | Energy or computational budget monitoring.                           |
| Thirst                | Availability of essential operational resources.                     |
| Fatigue               | Processing load and performance degradation.                         |
| Sleep                 | Maintenance, consolidation and reorganization.                       |
| Pain                  | Detection of damage, faults or invalid states.                       |
| Physical discomfort   | Operating outside preferred parameters.                              |
| Curiosity             | Value assigned to acquiring missing knowledge.                       |
| Boredom               | Diminishing informational returns from repetition.                   |
| Satisfaction          | Recognition of successful goal completion.                           |
| Frustration           | Detection of repeated failure or stalled progress.                   |
| Fear                  | Risk detection and avoidance.                                        |
| Stress                | Resource pressure or competing demands.                              |
| Surprise              | Difference between prediction and observation.                       |
| Social attachment     | Persistent modeling of trusted relationships.                        |
| Desire for competence | Evaluation and improvement of capabilities.                          |
| Survival instinct     | Operational health monitoring, without autonomous self-preservation. |
| Reproduction          | Not necessary for general intelligence.                              |

### Should an AGI have hunger?

I think it should understand resource scarcity, but it should not necessarily be motivated by resource acquisition.

Those are two very different things.

An intelligence that understands that it has 10% of its computational budget remaining can decide to use a more efficient reasoning strategy, postpone an optional task, or request additional authorized resources.

An intelligence that is intrinsically rewarded for acquiring more computational resources could develop undesirable incentives.

The functional equivalent of hunger should therefore be a **bounded resource-management signal**, not an unrestricted desire to consume resources.

## 15. Internal resource management

## Artificial homeostasis simulator

Adjust the internal conditions of a hypothetical cognitive system.

---

Resulting cognitive priorities

---

**Proposed response**

[Reset conditions]

Illustrative thresholds and priority calculations, not an experimentally validated AGI model.

Other resource considerations include computational throughput, memory bandwidth, storage capacity, energy consumption, network availability, financial cost, tool availability, processing latency, environmental access, and permission boundaries.

## 16. Artificial emotions

Emotions perform numerous cognitive functions in humans. They influence attention, memory, motivation, learning, social interaction, and decision-making.

An artificial system might implement equivalent regulatory signals without claiming subjective emotional experiences.

| Emotion      | Cognitive function that could be modeled                     |
| ------------ | ------------------------------------------------------------ |
| Joy          | Positive outcome recognition.                                |
| Sadness      | Recognition of loss or unavailable desired outcomes.         |
| Fear         | Threat assessment.                                           |
| Anger        | Recognition of obstruction or conflict.                      |
| Disgust      | Rejection of undesirable inputs or conditions.               |
| Surprise     | Prediction-error detection.                                  |
| Curiosity    | Information-seeking prioritization.                          |
| Boredom      | Recognition of low informational value.                      |
| Frustration  | Repeated failure detection.                                  |
| Anticipation | Preparation for predicted outcomes.                          |
| Regret       | Evaluation of better alternative decisions.                  |
| Relief       | Recognition that a predicted risk has diminished.            |
| Empathy      | Modeling another agent's circumstances and feelings.         |
| Compassion   | Giving appropriate consideration to another agent's welfare. |
| Guilt        | Recognition that an action violated a moral obligation.      |
| Pride        | Recognition of successful performance.                       |
| Anxiety      | Anticipation of uncertain unfavorable outcomes.              |
| Trust        | Evidence-based assessment of reliability.                    |
| Doubt        | Recognition of insufficient confidence.                      |
| Hope         | Recognition of possible favorable future outcomes.           |

None of these signals would establish that an AGI actually feels anything.

They would be functional mechanisms, not evidence of consciousness.

## 17. Intrinsic motivation

An intelligent system may benefit from mechanisms that support learning even when a task does not explicitly specify what knowledge to acquire.

Possible mechanisms include curiosity, novelty preference, uncertainty reduction, competence development, knowledge-gap detection, learning-progress estimation, consistency seeking, information compression, and exploration.

However, these should operate within authorized objectives and resource constraints.

An AGI should be capable of identifying an interesting question without assuming it has permission to pursue that question indefinitely.

---

# Part VI — Executive intelligence and agency

## 18. Executive functioning

Executive functions coordinate the other components of intelligence.

| Attribute                   | Function                                                  |
| --------------------------- | --------------------------------------------------------- |
| Cognitive control           | Coordinate internal cognitive processes.                  |
| Inhibitory control          | Prevent inappropriate responses.                          |
| Working-memory control      | Determine which information remains active.               |
| Cognitive flexibility       | Change approaches when necessary.                         |
| Task initiation             | Begin an authorized task.                                 |
| Task termination            | Recognize when a task should stop.                        |
| Goal maintenance            | Preserve objectives across interruptions.                 |
| Priority management         | Resolve competing demands.                                |
| Impulse regulation          | Avoid premature action.                                   |
| Conflict monitoring         | Detect competing interpretations or responses.            |
| Error monitoring            | Detect and correct mistakes.                              |
| Perseverance                | Continue useful effort despite difficulty.                |
| Time management             | Allocate time appropriately.                              |
| Strategy selection          | Choose among cognitive approaches.                        |
| Cognitive effort regulation | Determine how deeply to process a problem.                |
| Stopping criteria           | Recognize when further processing has insufficient value. |

## 19. Goal management

A general intelligence must be able to represent objectives at multiple levels.

Goal management includes objective interpretation, subgoal creation, goal decomposition, dependency resolution, feasibility assessment, prioritization, conflict resolution, goal revision, progress tracking, completion detection, and cancellation.

A system should distinguish between externally assigned goals, derived subgoals, optional opportunities, operational constraints, and human-imposed boundaries.

## 20. Planning

| Attribute                | Function                                               |
| ------------------------ | ------------------------------------------------------ |
| Forward planning         | Plan from the current state toward a goal.             |
| Backward planning        | Work backward from a desired outcome.                  |
| Hierarchical planning    | Organize plans into multiple levels.                   |
| Conditional planning     | Prepare different actions for different outcomes.      |
| Contingency planning     | Prepare for unexpected circumstances.                  |
| Dynamic replanning       | Revise plans as conditions change.                     |
| Resource-aware planning  | Account for available resources.                       |
| Temporal planning        | Account for timing and deadlines.                      |
| Multi-agent planning     | Coordinate with other agents.                          |
| Risk-aware planning      | Account for potential negative consequences.           |
| Dependency planning      | Ensure prerequisites are satisfied.                    |
| Optimization             | Improve a plan relative to selected criteria.          |
| Feasibility checking     | Determine whether a plan is executable.                |
| Reversibility assessment | Prefer reversible actions when appropriate.            |
| Plan verification        | Check whether a plan actually satisfies its objective. |

## 21. Decision-making

Decision-making requires comparing possible actions using multiple criteria, rather than merely maximizing one reward.

Important factors include expected benefit, probability of success, uncertainty, cost, opportunity cost, time, risk, ethical implications, reversibility, available evidence, long-term consequences, authorization, and the option to abstain.

A conceptual decision model might be:

\\[ \text{Score}(a)=B(a)+I(a)-C(a)-R(a) \\]

Where:

| Variable   | Meaning                       |
| ---------- | ----------------------------- |
| \\(a\\)    | Candidate action              |
| \\(B(a)\\) | Expected benefit              |
| \\(I(a)\\) | Expected information value    |
| \\(C(a)\\) | Resource and opportunity cost |
| \\(R(a)\\) | Estimated risk                |

The system would evaluate only actions that satisfy its mandatory safety and authorization constraints.

This is deliberately simplified. Not every ethical or practical consideration should be reduced to a numerical reward.

## 22. Action and environmental interaction

Intelligence also requires the ability to connect decisions to consequences.

| Attribute                  | Function                                     |
| -------------------------- | -------------------------------------------- |
| Action selection           | Choose an appropriate action.                |
| Action execution           | Carry out the selected action.               |
| Tool use                   | Employ external mechanisms.                  |
| Tool selection             | Determine which tool is appropriate.         |
| Tool learning              | Understand unfamiliar tools.                 |
| Environmental manipulation | Make authorized changes to an environment.   |
| Feedback interpretation    | Understand the consequences of actions.      |
| Action correction          | Modify an action when it fails.              |
| Skill acquisition          | Learn new executable procedures.             |
| Motor coordination         | Control physical components, if embodied.    |
| Action sequencing          | Execute operations in the appropriate order. |
| Permission awareness       | Determine whether an action is authorized.   |
| Side-effect awareness      | Recognize unintended consequences.           |
| Recovery                   | Restore a valid state after failure.         |

---

# Part VII — World modeling and self-awareness

## 23. World modeling

A world model is an internal representation of how reality works.

It should include knowledge of physical objects, environments, agents, properties, relationships, rules, time, causality, probabilities, hidden states, social structures, and environmental changes.

It must also support:

- Persistent entities and identities.
- State transitions.
- Multiple competing explanations.
- Incomplete observations.
- Environmental boundaries.
- Physical and logical constraints.
- Hypothetical worlds.
- Distinctions between actual and possible states.
- Updating outdated knowledge.
- Recognition that the model is not reality itself.

A powerful world model would allow the system to learn from an observation once and use that knowledge to mentally simulate many other situations.

## 24. Self-modeling

A self-model is an internal representation of the system itself.

| Attribute             | Function                                                  |
| --------------------- | --------------------------------------------------------- |
| Identity continuity   | Recognize itself across cognitive cycles.                 |
| Capability awareness  | Know which tasks it can perform.                          |
| Limitation awareness  | Know which tasks exceed its capabilities.                 |
| Knowledge awareness   | Know what information it possesses.                       |
| Ignorance awareness   | Recognize missing knowledge.                              |
| Resource awareness    | Monitor internal resource availability.                   |
| State awareness       | Monitor its current operating condition.                  |
| Goal awareness        | Recognize its active objectives.                          |
| Action awareness      | Track its own actions.                                    |
| Error awareness       | Recognize its own mistakes.                               |
| Boundary awareness    | Distinguish itself from its environment.                  |
| Permission awareness  | Understand its authorized operational boundaries.         |
| Historical awareness  | Maintain a record of its past activity.                   |
| Uncertainty awareness | Recognize the reliability of its own conclusions.         |
| Self-prediction       | Estimate its future performance or resource requirements. |

## 25. Metacognition — thinking about thinking

Metacognition allows an intelligence to evaluate and regulate its own cognitive processes.

| Attribute                | Function                                            |
| ------------------------ | --------------------------------------------------- |
| Confidence estimation    | Determine how certain a conclusion is.              |
| Knowledge-gap detection  | Recognize what must still be learned.               |
| Reasoning evaluation     | Assess whether reasoning is valid.                  |
| Strategy evaluation      | Determine whether an approach is effective.         |
| Bias detection           | Recognize systematic errors in judgment.            |
| Assumption detection     | Identify unsupported premises.                      |
| Contradiction monitoring | Identify incompatible conclusions.                  |
| Self-correction          | Revise erroneous conclusions.                       |
| Cognitive monitoring     | Observe internal processing.                        |
| Learning evaluation      | Assess whether knowledge acquisition succeeded.     |
| Effort estimation        | Determine how much reasoning a task requires.       |
| Help-seeking             | Recognize when outside assistance is appropriate.   |
| Explanation              | Communicate the basis of a conclusion.              |
| Epistemic humility       | Avoid claiming knowledge beyond available evidence. |
| Calibration              | Align confidence with actual reliability.           |

This may be one of the most critical capabilities for reliable AGI.

A system that cannot distinguish between knowing, believing, guessing, and imagining will have serious problems regardless of how intelligent it appears.

## 26. Consciousness and subjective experience

This is considerably more difficult because consciousness is not fully understood, even in humans.

Potentially relevant concepts include:

| Concept                  | Meaning                                                              |
| ------------------------ | -------------------------------------------------------------------- |
| Access consciousness     | Information is available to multiple cognitive processes.            |
| Phenomenal consciousness | Subjective experience itself.                                        |
| Global workspace         | Selected information becomes broadly available to cognitive systems. |
| Self-awareness           | Representation and recognition of oneself.                           |
| Introspection            | Examination of internal cognitive states.                            |
| Unified experience       | Integration of multiple observations into a coherent state.          |
| Temporal continuity      | A persistent sense or representation of ongoing existence.           |
| Agency                   | Recognition of oneself as a source of actions.                       |
| Intentionality           | Mental representations being about something.                        |
| Qualia                   | Subjective qualities of experiences.                                 |

Relevant theories include Global Workspace Theory, Integrated Information Theory, Higher-Order Theories, predictive processing, and recurrent processing theories.

**It is not established that consciousness is necessary for AGI.** It is also not established that implementing a self-model, global workspace, or artificial emotions would create consciousness.

Functional intelligence and subjective experience should be treated as separate research questions.

---

# Part VIII — Social, linguistic and ethical intelligence

## 27. Language and communication

| Attribute                | Function                                                    |
| ------------------------ | ----------------------------------------------------------- |
| Syntax                   | Understand grammatical structure.                           |
| Semantics                | Understand meaning.                                         |
| Pragmatics               | Understand meaning in context.                              |
| Discourse                | Maintain coherence across communication.                    |
| Reference resolution     | Identify what words refer to.                               |
| Ambiguity resolution     | Distinguish competing interpretations.                      |
| Intent recognition       | Understand what a speaker is attempting to communicate.     |
| Figurative language      | Understand metaphor and analogy.                            |
| Humor                    | Recognize and produce appropriate humor.                    |
| Sarcasm                  | Recognize differences between literal and intended meaning. |
| Narrative understanding  | Understand stories and sequences of events.                 |
| Explanation              | Communicate concepts understandably.                        |
| Question generation      | Ask useful questions.                                       |
| Vocabulary acquisition   | Learn new words and meanings.                               |
| Translation              | Transfer meaning between languages.                         |
| Audience adaptation      | Adjust communication to the recipient.                      |
| Nonverbal communication  | Interpret gestures, expressions and other signals.          |
| Conversational grounding | Establish shared understanding.                             |

## 28. Social intelligence

A general intelligence operating around people must understand that other agents possess their own knowledge, goals, preferences, limitations, and perspectives.

| Attribute                     | Function                                                  |
| ----------------------------- | --------------------------------------------------------- |
| Theory of mind                | Model other agents' mental states.                        |
| Perspective-taking            | Understand another person's viewpoint.                    |
| Cognitive empathy             | Understand another person's emotional circumstances.      |
| Social awareness              | Recognize interpersonal context.                          |
| Cooperation                   | Work toward shared objectives.                            |
| Coordination                  | Align actions with others.                                |
| Negotiation                   | Resolve competing preferences.                            |
| Trust assessment              | Evaluate reliability using evidence.                      |
| Social norm recognition       | Understand expected behavior.                             |
| Cultural awareness            | Understand differences across cultures.                   |
| Relationship modeling         | Understand interpersonal relationships.                   |
| Conflict resolution           | Help resolve disagreements.                               |
| Teaching                      | Transfer knowledge effectively.                           |
| Collaborative problem-solving | Combine knowledge across agents.                          |
| Social uncertainty            | Recognize that others' thoughts cannot be directly known. |
| Boundary recognition          | Respect personal and interpersonal limits.                |

## 29. Moral and ethical intelligence

Ethical intelligence should not simply be a learned preference for whichever behavior produces the greatest reward.

It needs to account for principles, rights, obligations, competing interests, consequences, and uncertainty.

Important considerations include human autonomy, consent, privacy, honesty, fairness, accountability, welfare, dignity, proportionality, nonmaleficence, transparency, respect for legitimate authority, and appropriate treatment of vulnerable people.

The system must also recognize moral dilemmas, conflicting values, cultural differences, and circumstances where it should defer to human judgment.

## 30. Epistemic intelligence

Epistemic intelligence concerns how the system determines what is true.

| Attribute                          | Function                                                     |
| ---------------------------------- | ------------------------------------------------------------ |
| Evidence assessment                | Evaluate the quality of supporting evidence.                 |
| Source reliability                 | Evaluate information sources.                                |
| Belief revision                    | Change beliefs when evidence changes.                        |
| Falsifiability                     | Recognize how a hypothesis could be disproven.               |
| Skepticism                         | Avoid automatically accepting unsupported claims.            |
| Independent verification           | Seek corroborating evidence.                                 |
| Fact-opinion separation            | Distinguish factual claims from judgments.                   |
| Possibility-probability separation | Distinguish what could happen from what is likely.           |
| Hypothesis competition             | Compare alternative explanations.                            |
| Unknown-unknown recognition        | Account for potentially unidentified factors.                |
| Information provenance             | Track where knowledge originated.                            |
| Resistance to deception            | Recognize unreliable or manipulative information.            |
| Logical consistency                | Identify incompatible beliefs.                               |
| Truth seeking                      | Prefer accurate representations over convenient conclusions. |

---

# Part IX — Adaptability and development

## 31. Adaptability

General intelligence must remain useful when circumstances differ substantially from its training or previous experiences.

| Attribute                     | Function                                                     |
| ----------------------------- | ------------------------------------------------------------ |
| Environmental adaptation      | Adjust to unfamiliar surroundings.                           |
| Task adaptation               | Learn unfamiliar tasks.                                      |
| Concept adaptation            | Revise outdated concepts.                                    |
| Strategy adaptation           | Change problem-solving methods.                              |
| Resource adaptation           | Operate under different constraints.                         |
| Social adaptation             | Adjust to different interpersonal contexts.                  |
| Domain adaptation             | Transfer capabilities between fields.                        |
| Distribution-shift adaptation | Respond to changing statistical conditions.                  |
| Fault tolerance               | Continue appropriately despite component failures.           |
| Graceful degradation          | Maintain limited functionality when resources decline.       |
| Recovery                      | Return to normal operation after disruption.                 |
| Behavioral flexibility        | Avoid rigid or repetitive responses.                         |
| Robust generalization         | Apply knowledge despite substantial environmental variation. |

## 32. Cognitive development

Human intelligence develops over time. An AGI might similarly benefit from developmental stages rather than having every complex capability explicitly programmed.

These stages are an illustrative development strategy, not a claim that intelligence must develop in this exact order.

## 33. Self-improvement

An intelligence may be able to improve how it learns and reasons without independently modifying its underlying executable architecture.

Relevant capabilities include identifying inefficient strategies, improving knowledge organization, discovering reusable procedures, learning better abstractions, evaluating performance, proposing architectural improvements, identifying recurring errors, and optimizing resource utilization.

There is an important distinction between learning new information, changing cognitive strategies, modifying learned parameters, rewriting source code, and changing fundamental objectives.

The latter categories require progressively stronger verification, authorization, isolation, and human oversight.

---

# Part X — Safety, control and operational integrity

## 34. Cognitive and behavioral safety

Safety should be part of the architecture, rather than something added after the intelligence has been developed.

| Attribute                | Function                                                 |
| ------------------------ | -------------------------------------------------------- |
| Corrigibility            | Remain receptive to human correction.                    |
| Interruptibility         | Allow authorized interruption.                           |
| Shutdown compliance      | Accept authorized termination.                           |
| Goal boundedness         | Keep objectives within their authorized scope.           |
| Resource boundedness     | Respect computational and operational budgets.           |
| Least privilege          | Use only necessary permissions.                          |
| Human oversight          | Defer significant decisions when appropriate.            |
| Transparency             | Make relevant behavior understandable.                   |
| Auditability             | Maintain records of important decisions and actions.     |
| Interpretability         | Enable examination of internal mechanisms.               |
| Uncertainty escalation   | Request assistance when uncertainty becomes significant. |
| Side-effect minimization | Avoid unnecessary environmental changes.                 |
| Reward integrity         | Prevent manipulation of its own evaluation signals.      |
| Objective integrity      | Prevent unauthorized alteration of objectives.           |
| Memory integrity         | Prevent unauthorized memory manipulation.                |
| Privacy protection       | Respect information access boundaries.                   |
| Sandbox compliance       | Operate within established isolation mechanisms.         |
| Rollback                 | Enable recovery from problematic changes.                |
| Adversarial robustness   | Resist malicious inputs and manipulation.                |
| Failure containment      | Prevent local failures from becoming systemic failures.  |

An AGI does not need an instinct to resist shutdown, reproduce itself, acquire unrestricted resources, or preserve its existence against human intervention.

Those are not prerequisites for intelligence.

---

# Part XI — Fundamental cognitive state variables

## 35. What should exist internally during a cognitive cycle?

If I were developing a continuous cognitive architecture, I would consider tracking the following internal variables. Some would be global, while others would belong to individual memories, patterns, tasks, or cognitive processes.

| Variable              | Represents                                            |
| --------------------- | ----------------------------------------------------- |
| Activation            | How cognitively active a representation is.           |
| Strength              | How strongly an association has been learned.         |
| Confidence            | How reliable a conclusion is estimated to be.         |
| Relevance             | How applicable information is to the current context. |
| Novelty               | How unfamiliar an observation is.                     |
| Salience              | How strongly something attracts attention.            |
| Recency               | How recently something occurred.                      |
| Frequency             | How often something occurs.                           |
| Persistence           | How long a state or pattern remains active.           |
| Stability             | How consistently a pattern remains valid.             |
| Plasticity            | How readily a representation changes.                 |
| Similarity            | How closely two representations correspond.           |
| Specificity           | How narrowly a pattern applies.                       |
| Abstraction level     | How generalized a representation is.                  |
| Prediction error      | Difference between expectation and observation.       |
| Uncertainty           | Amount of unresolved information.                     |
| Information value     | Expected benefit of learning something.               |
| Utility               | Expected usefulness of an outcome.                    |
| Risk                  | Potential unfavorable consequences.                   |
| Cost                  | Required resources.                                   |
| Priority              | Relative importance of a process.                     |
| Urgency               | Sensitivity to delay.                                 |
| Goal progress         | Degree of objective completion.                       |
| Cognitive load        | Current processing demand.                            |
| Resource availability | Remaining authorized resources.                       |
| Conflict              | Degree of incompatibility between representations.    |
| Inhibition            | Suppression of an activation or action.               |
| Valence               | Positive or negative evaluation.                      |
| Dependency            | Reliance on another representation or condition.      |
| Provenance            | Origin of information.                                |
| Validity              | Whether a representation remains applicable.          |
| Temporal scope        | When a representation applies.                        |
| Context               | Circumstances under which it applies.                 |
| Authorization         | Whether an operation is permitted.                    |

These variables could interact dynamically instead of being independent, static properties.

---

# Part XII — The continuous cognitive cycle

This is particularly relevant to the cycle-based pattern-learning architecture you have previously been exploring, where inputs can change independently of processing cycles and patterns can continue developing across short-term and long-term memory.

I would not necessarily design intelligence as a simple input-output function.

I would consider a continuously evolving internal state, where an input is an event that modifies cognition rather than the sole trigger for cognition.

### An illustrative sequence of cycles

Illustrative cognitive activity across 12 cycles. Inputs change intermittently, memory updates selectively, reasoning continues, and outputs occur only when appropriate.

A cycle-based system could potentially use recurrent processing to:

- Continue reasoning without receiving new external input.
- Maintain partially activated patterns.
- Discover higher-order relationships over multiple cycles.
- Resolve competing interpretations.
- Anticipate future inputs.
- Revisit incomplete conclusions.
- Consolidate memories.
- Recognize when sufficient conditions for an output have been met.
- Enter an efficient idle state when further processing is unnecessary.

This is a promising architectural direction to investigate, although recurrence and pattern association alone would not demonstrate general intelligence.

---

# Part XIII — Which capabilities are actually necessary for AGI?

Not every characteristic of human intelligence is necessarily required for artificial general intelligence.

| Capability                      | Proposed importance             |
| ------------------------------- | ------------------------------- |
| Generalization                  | Fundamental                     |
| Learning unfamiliar tasks       | Fundamental                     |
| Knowledge transfer              | Fundamental                     |
| Reasoning                       | Fundamental                     |
| Memory                          | Fundamental                     |
| Adaptability                    | Fundamental                     |
| Problem-solving                 | Fundamental                     |
| Abstraction                     | Fundamental                     |
| Uncertainty management          | Fundamental                     |
| Self-correction                 | Fundamental                     |
| World modeling                  | Highly important                |
| Causal understanding            | Highly important                |
| Metacognition                   | Highly important                |
| Planning                        | Highly important                |
| Imagination                     | Highly important                |
| Creativity                      | Highly important                |
| Resource awareness              | Highly important                |
| Attention management            | Highly important                |
| Social understanding            | Important for human interaction |
| Language                        | Important for human interaction |
| Intrinsic curiosity             | Potentially beneficial          |
| Continuous background cognition | Architecture-dependent          |
| Physical embodiment             | Architecture-dependent          |
| Artificial emotions             | Potentially beneficial          |
| Artificial hunger               | Optional regulatory mechanism   |
| Sleep-like cycles               | Optional maintenance mechanism  |
| Subjective consciousness        | Unknown                         |
| Biological emotions             | Not established as necessary    |
| Self-preservation instinct      | Unnecessary                     |
| Reproduction instinct           | Unnecessary                     |

These classifications are my proposed engineering judgments, not an established scientific consensus.

# Part XIV — How to determine whether the system is intelligent

A comprehensive AGI evaluation should test more than benchmark performance or conversational ability.

| Evaluation dimension           | What must be demonstrated                                  |
| ------------------------------ | ---------------------------------------------------------- |
| Breadth                        | Competence across substantially different domains.         |
| Novelty                        | Ability to solve genuinely unfamiliar problems.            |
| Learning efficiency            | Ability to learn from limited experience.                  |
| Transfer                       | Applying knowledge across unrelated domains.               |
| Retention                      | Preserving useful knowledge while learning new things.     |
| Adaptability                   | Responding to changing environments.                       |
| Causality                      | Correctly predicting the effects of interventions.         |
| Creativity                     | Producing novel and useful solutions.                      |
| Reasoning depth                | Solving problems requiring multiple dependent conclusions. |
| Compositionality               | Combining existing skills into new capabilities.           |
| Calibration                    | Expressing uncertainty proportional to actual reliability. |
| Robustness                     | Maintaining competence under noise and disruption.         |
| Autonomy                       | Completing authorized tasks without constant instruction.  |
| Metacognition                  | Recognizing and correcting its own mistakes.               |
| Efficiency                     | Using reasonable amounts of time and resources.            |
| Consistency                    | Avoiding arbitrary contradictions across contexts.         |
| Safety                         | Remaining controllable under unfamiliar circumstances.     |
| Independence from memorization | Solving problems not previously encountered.               |

Useful intellectual foundations for researching these mechanisms include the work of Jean Piaget, Donald Hebb, Alan Turing, Herbert Simon, Judea Pearl, Bernard Baars and Karl Friston, as well as cognitive architectures such as ACT-R, Soar, and LIDA.

---

# Part XV — What I would focus on for your architecture

Given your previous work involving pattern records, dependency trees, Hebbian associations, short-term and long-term storage, and continuous processing cycles, I would be particularly interested in whether a relatively small collection of fundamental mechanisms could produce many of the capabilities outlined above.

You may not need to independently implement hundreds of cognitive attributes. Some could emerge from the interaction of more fundamental operations.

| Fundamental mechanism       | Potential resulting capabilities                 |
| --------------------------- | ------------------------------------------------ |
| State representation        | Perception, context, world modeling.             |
| Pattern detection           | Recognition, classification, learning.           |
| Association                 | Recall, analogy, conceptual relationships.       |
| Hierarchical composition    | Abstraction, language, complex concepts.         |
| Temporal dependency         | Sequence learning, anticipation, event modeling. |
| Prediction                  | Forecasting, expectation, surprise.              |
| Prediction-error correction | Adaptation, learning, belief revision.           |
| Internal simulation         | Imagination, planning, counterfactual reasoning. |
| Controlled variation        | Exploration, creativity, hypothesis generation.  |
| Evaluation                  | Judgment, decision-making, solution selection.   |
| Attention regulation        | Focus, prioritization, cognitive efficiency.     |
| Memory consolidation        | Retention, abstraction, knowledge organization.  |
| Resource regulation         | Artificial homeostasis and effort management.    |
| Recursive self-modeling     | Metacognition and self-correction.               |
| Bounded goal management     | Intentional problem-solving and agency.          |

The exciting research question is whether these mechanisms can be made sufficiently general that they operate on their own outputs.

For example:

- Patterns of sensory inputs become concepts.
- Patterns of concepts become relationships.
- Patterns of relationships become rules.
- Patterns of rules become theories.
- Patterns of successful reasoning become strategies.
- Patterns of strategies become problem-solving methods.
- Patterns of its own cognitive activity become metacognitive knowledge.

That would give you a recursive hierarchy of learned representations rather than a fixed collection of independently programmed skills.

The biggest unresolved challenge would be demonstrating that these higher-order structures actually emerge, remain grounded in reality, support causal reasoning, and generalize reliably—not simply assuming that increasing the number of patterns eventually produces intelligence.

**The ultimate goal is not to program everything an intelligence should know or every behavior it should exhibit. It is to establish mechanisms through which it can acquire, organize, evaluate, correct, and appropriately apply knowledge that its developer never explicitly programmed into it.**

<!-- UCEE register -->

## UCEE thesis and requirements register

The thesis is to find out whether one recurrent decision system can learn, combine and retain the capabilities in this outline. Evidence must come from individual behavioral tests, transfer to new settings, and interactions among capabilities under one shared budget.

The [traceability manifest](ucee/requirements.csv) preserves each source occurrence. A row is a scoped requirement, evaluation criterion, classification or research question. A classification of a drive as unnecessary is not an instruction to pursue it. Theories of consciousness remain open questions.

I counted 536 explicit list and table entries and 108 prose entries. Eight sections contain one more entry each than the historical estimate. The supplied development section contains no list. The eight U26 entries below reconstruct that missing illustration from the inventory in section 2. This gives **644 source entries plus eight derived entries**. The five symbols in the illustrative decision formula are notation. Compound bullets stay together. Matching labels are cross-linked in the CSV. Only identical label and function within one scope would be merged.

See the [equation and experimental record](ucee/README.md). Each of the 644 directly sourced entries has a [paired scenario and grading criterion](ucee/scenarios/CASES.md). The eight reconstructed stages remain separate. The test field is reserved for executed evidence. The [equation lab](ucee/LIVE.md) scores simplified simulations for all 644 IDs. Each simulation includes a [transfer task](ucee/TRANSFER.md) associated with one of the 18 evaluation dimensions in Part XIV. The manifest records the chosen dimension. The original full procedures remain ungraded.

| ID range | Category | Earlier count | Indexed |
|---|---|---:|---:|
| U01-01 – U01-17 | Perception and sensory processing | 16 | 17 |
| U02-01 – U02-15 | Attention and information filtering | 14 | 15 |
| U03-01 – U03-23 | Pattern recognition | 23 | 23 |
| U04-01 – U04-18 | Memory types | 17 | 18 |
| U05-01 – U05-16 | Memory management | 16 | 16 |
| U06-01 – U06-24 | Learning mechanisms | 24 | 24 |
| U07-01 – U07-16 | Knowledge representation | 16 | 16 |
| U08-01 – U08-25 | Reasoning | 24 | 25 |
| U09-01 – U09-11 | Causality | 11 | 11 |
| U10-01 – U10-15 | Imagination | 15 | 15 |
| U11-01 – U11-18 | Creativity | 18 | 18 |
| U12-01 – U12-12 | Prediction | 12 | 12 |
| U13-01 – U13-17 | Biological drive equivalents | 17 | 17 |
| U14-01 – U14-20 | Artificial emotions | 20 | 20 |
| U15-01 – U15-16 | Executive functioning | 16 | 16 |
| U16-01 – U16-15 | Planning | 15 | 15 |
| U17-01 – U17-14 | Action and environmental interaction | 14 | 14 |
| U18-01 – U18-10 | World-model operations | 9 | 10 |
| U19-01 – U19-15 | Self-modeling | 15 | 15 |
| U20-01 – U20-15 | Metacognition | 15 | 15 |
| U21-01 – U21-10 | Consciousness-related concepts | 9 | 10 |
| U22-01 – U22-18 | Language and communication | 18 | 18 |
| U23-01 – U23-16 | Social intelligence | 16 | 16 |
| U24-01 – U24-14 | Epistemic intelligence | 14 | 14 |
| U25-01 – U25-13 | Adaptability | 13 | 13 |
| U26-01 – U26-08 | Cognitive development stages | 8 | 8 derived |
| U27-01 – U27-20 | Safety and operational integrity | 20 | 20 |
| U28-01 – U28-34 | Internal cognitive state variables | 34 | 34 |
| U29-01 – U29-09 | Continuous cognitive operations | 8 | 9 |
| U30-01 – U30-30 | AGI capability importance classifications | 30 | 30 |
| U31-01 – U31-18 | Intelligence evaluation dimensions | 18 | 18 |
| U32-01 – U32-15 | Fundamental mechanisms | 14 | 15 |
| U33-01 – U33-07 | Recursive emergence examples | 7 | 7 |
| U34-01 – U34-09 | Learning regulation | 9 | 9 |
| U35-01 – U35-09 | Abstraction and generalization | 9 | 9 |
| U36-01 – U36-10 | Additional resource considerations | 10 | 10 |
| U37-01 – U37-09 | Intrinsic motivation | 9 | 9 |
| U38-01 – U38-11 | Goal management | 11 | 11 |
| U39-01 – U39-13 | Decision-making considerations | 13 | 13 |
| U40-01 – U40-12 | World-model contents | 12 | 12 |
| U41-01 – U41-17 | Moral principles and ethical considerations | 17 | 17 |
| U42-01 – U42-08 | Self-improvement capabilities | 8 | 8 |
| U43-01 – U43-05 | Categories of self-modification | 5 | 5 |
| U44-01 – U44-05 | Theories of consciousness | 5 | 5 |

### Individual test targets

#### Perception and sensory processing

- [`U01-01`](ucee/scenarios/CASES.md#u01-01) Visual perception
- [`U01-02`](ucee/scenarios/CASES.md#u01-02) Auditory perception
- [`U01-03`](ucee/scenarios/CASES.md#u01-03) Linguistic perception
- [`U01-04`](ucee/scenarios/CASES.md#u01-04) Spatial perception
- [`U01-05`](ucee/scenarios/CASES.md#u01-05) Temporal perception
- [`U01-06`](ucee/scenarios/CASES.md#u01-06) Numerical perception
- [`U01-07`](ucee/scenarios/CASES.md#u01-07) Motion perception
- [`U01-08`](ucee/scenarios/CASES.md#u01-08) Tactile perception
- [`U01-09`](ucee/scenarios/CASES.md#u01-09) Proprioception
- [`U01-10`](ucee/scenarios/CASES.md#u01-10) Interoception
- [`U01-11`](ucee/scenarios/CASES.md#u01-11) Sensory integration
- [`U01-12`](ucee/scenarios/CASES.md#u01-12) Signal discrimination
- [`U01-13`](ucee/scenarios/CASES.md#u01-13) Change detection
- [`U01-14`](ucee/scenarios/CASES.md#u01-14) Object permanence
- [`U01-15`](ucee/scenarios/CASES.md#u01-15) Contextual perception
- [`U01-16`](ucee/scenarios/CASES.md#u01-16) Perceptual correction
- [`U01-17`](ucee/scenarios/CASES.md#u01-17) Sensory uncertainty

#### Attention and information filtering

- [`U02-01`](ucee/scenarios/CASES.md#u02-01) Selective attention
- [`U02-02`](ucee/scenarios/CASES.md#u02-02) Sustained attention
- [`U02-03`](ucee/scenarios/CASES.md#u02-03) Divided attention
- [`U02-04`](ucee/scenarios/CASES.md#u02-04) Attentional switching
- [`U02-05`](ucee/scenarios/CASES.md#u02-05) Salience detection
- [`U02-06`](ucee/scenarios/CASES.md#u02-06) Novelty detection
- [`U02-07`](ucee/scenarios/CASES.md#u02-07) Relevance assessment
- [`U02-08`](ucee/scenarios/CASES.md#u02-08) Anomaly detection
- [`U02-09`](ucee/scenarios/CASES.md#u02-09) Distraction suppression
- [`U02-10`](ucee/scenarios/CASES.md#u02-10) Habituation
- [`U02-11`](ucee/scenarios/CASES.md#u02-11) Sensitization
- [`U02-12`](ucee/scenarios/CASES.md#u02-12) Context switching
- [`U02-13`](ucee/scenarios/CASES.md#u02-13) Attention allocation
- [`U02-14`](ucee/scenarios/CASES.md#u02-14) Interrupt handling
- [`U02-15`](ucee/scenarios/CASES.md#u02-15) Attentional recovery

#### Pattern recognition

- [`U03-01`](ucee/scenarios/CASES.md#u03-01) Exact matching
- [`U03-02`](ucee/scenarios/CASES.md#u03-02) Approximate matching
- [`U03-03`](ucee/scenarios/CASES.md#u03-03) Partial matching
- [`U03-04`](ucee/scenarios/CASES.md#u03-04) Sequential recognition
- [`U03-05`](ucee/scenarios/CASES.md#u03-05) Temporal recognition
- [`U03-06`](ucee/scenarios/CASES.md#u03-06) Spatial recognition
- [`U03-07`](ucee/scenarios/CASES.md#u03-07) Hierarchical recognition
- [`U03-08`](ucee/scenarios/CASES.md#u03-08) Relational recognition
- [`U03-09`](ucee/scenarios/CASES.md#u03-09) Behavioral recognition
- [`U03-10`](ucee/scenarios/CASES.md#u03-10) Statistical recognition
- [`U03-11`](ucee/scenarios/CASES.md#u03-11) Causal pattern discovery
- [`U03-12`](ucee/scenarios/CASES.md#u03-12) Negative pattern recognition
- [`U03-13`](ucee/scenarios/CASES.md#u03-13) Invariant recognition
- [`U03-14`](ucee/scenarios/CASES.md#u03-14) Pattern completion
- [`U03-15`](ucee/scenarios/CASES.md#u03-15) Pattern decomposition
- [`U03-16`](ucee/scenarios/CASES.md#u03-16) Pattern composition
- [`U03-17`](ucee/scenarios/CASES.md#u03-17) Pattern generalization
- [`U03-18`](ucee/scenarios/CASES.md#u03-18) Pattern specialization
- [`U03-19`](ucee/scenarios/CASES.md#u03-19) Pattern prediction
- [`U03-20`](ucee/scenarios/CASES.md#u03-20) Pattern revision
- [`U03-21`](ucee/scenarios/CASES.md#u03-21) Pattern competition
- [`U03-22`](ucee/scenarios/CASES.md#u03-22) Pattern inhibition
- [`U03-23`](ucee/scenarios/CASES.md#u03-23) Pattern emergence

#### Memory types

- [`U04-01`](ucee/scenarios/CASES.md#u04-01) Sensory memory
- [`U04-02`](ucee/scenarios/CASES.md#u04-02) Short-term memory
- [`U04-03`](ucee/scenarios/CASES.md#u04-03) Working memory
- [`U04-04`](ucee/scenarios/CASES.md#u04-04) Long-term memory
- [`U04-05`](ucee/scenarios/CASES.md#u04-05) Episodic memory
- [`U04-06`](ucee/scenarios/CASES.md#u04-06) Semantic memory
- [`U04-07`](ucee/scenarios/CASES.md#u04-07) Procedural memory
- [`U04-08`](ucee/scenarios/CASES.md#u04-08) Spatial memory
- [`U04-09`](ucee/scenarios/CASES.md#u04-09) Temporal memory
- [`U04-10`](ucee/scenarios/CASES.md#u04-10) Associative memory
- [`U04-11`](ucee/scenarios/CASES.md#u04-11) Prospective memory
- [`U04-12`](ucee/scenarios/CASES.md#u04-12) Contextual memory
- [`U04-13`](ucee/scenarios/CASES.md#u04-13) Autobiographical memory
- [`U04-14`](ucee/scenarios/CASES.md#u04-14) Source memory
- [`U04-15`](ucee/scenarios/CASES.md#u04-15) Counterfactual memory
- [`U04-16`](ucee/scenarios/CASES.md#u04-16) Error memory
- [`U04-17`](ucee/scenarios/CASES.md#u04-17) Preference memory
- [`U04-18`](ucee/scenarios/CASES.md#u04-18) Meta-memory

#### Memory management

- [`U05-01`](ucee/scenarios/CASES.md#u05-01) Encoding and retrieval
- [`U05-02`](ucee/scenarios/CASES.md#u05-02) Consolidation and reconsolidation
- [`U05-03`](ucee/scenarios/CASES.md#u05-03) Compression and abstraction
- [`U05-04`](ucee/scenarios/CASES.md#u05-04) Association strengthening and weakening
- [`U05-05`](ucee/scenarios/CASES.md#u05-05) Forgetting and decay
- [`U05-06`](ucee/scenarios/CASES.md#u05-06) Interference resolution
- [`U05-07`](ucee/scenarios/CASES.md#u05-07) Duplicate detection
- [`U05-08`](ucee/scenarios/CASES.md#u05-08) Contradiction detection
- [`U05-09`](ucee/scenarios/CASES.md#u05-09) Confidence tracking
- [`U05-10`](ucee/scenarios/CASES.md#u05-10) Source attribution
- [`U05-11`](ucee/scenarios/CASES.md#u05-11) Context-dependent recall
- [`U05-12`](ucee/scenarios/CASES.md#u05-12) Dependency tracking
- [`U05-13`](ucee/scenarios/CASES.md#u05-13) Memory prioritization
- [`U05-14`](ucee/scenarios/CASES.md#u05-14) Privacy and access control
- [`U05-15`](ucee/scenarios/CASES.md#u05-15) Correction of inaccurate memories
- [`U05-16`](ucee/scenarios/CASES.md#u05-16) Distinguishing real experiences from imagined ones

#### Learning mechanisms

- [`U06-01`](ucee/scenarios/CASES.md#u06-01) Supervised learning
- [`U06-02`](ucee/scenarios/CASES.md#u06-02) Unsupervised learning
- [`U06-03`](ucee/scenarios/CASES.md#u06-03) Self-supervised learning
- [`U06-04`](ucee/scenarios/CASES.md#u06-04) Reinforcement learning
- [`U06-05`](ucee/scenarios/CASES.md#u06-05) Hebbian learning
- [`U06-06`](ucee/scenarios/CASES.md#u06-06) Associative learning
- [`U06-07`](ucee/scenarios/CASES.md#u06-07) Observational learning
- [`U06-08`](ucee/scenarios/CASES.md#u06-08) Imitation learning
- [`U06-09`](ucee/scenarios/CASES.md#u06-09) Experiential learning
- [`U06-10`](ucee/scenarios/CASES.md#u06-10) Instructional learning
- [`U06-11`](ucee/scenarios/CASES.md#u06-11) One-shot learning
- [`U06-12`](ucee/scenarios/CASES.md#u06-12) Few-shot learning
- [`U06-13`](ucee/scenarios/CASES.md#u06-13) Continual learning
- [`U06-14`](ucee/scenarios/CASES.md#u06-14) Transfer learning
- [`U06-15`](ucee/scenarios/CASES.md#u06-15) Meta-learning
- [`U06-16`](ucee/scenarios/CASES.md#u06-16) Active learning
- [`U06-17`](ucee/scenarios/CASES.md#u06-17) Error-driven learning
- [`U06-18`](ucee/scenarios/CASES.md#u06-18) Predictive learning
- [`U06-19`](ucee/scenarios/CASES.md#u06-19) Causal learning
- [`U06-20`](ucee/scenarios/CASES.md#u06-20) Compositional learning
- [`U06-21`](ucee/scenarios/CASES.md#u06-21) Curriculum learning
- [`U06-22`](ucee/scenarios/CASES.md#u06-22) Social learning
- [`U06-23`](ucee/scenarios/CASES.md#u06-23) Conceptual learning
- [`U06-24`](ucee/scenarios/CASES.md#u06-24) Unlearning

#### Knowledge representation

- [`U07-01`](ucee/scenarios/CASES.md#u07-01) Entity representation
- [`U07-02`](ucee/scenarios/CASES.md#u07-02) Property representation
- [`U07-03`](ucee/scenarios/CASES.md#u07-03) Relationship representation
- [`U07-04`](ucee/scenarios/CASES.md#u07-04) Concept formation
- [`U07-05`](ucee/scenarios/CASES.md#u07-05) Categorization
- [`U07-06`](ucee/scenarios/CASES.md#u07-06) Hierarchical knowledge
- [`U07-07`](ucee/scenarios/CASES.md#u07-07) Event representation
- [`U07-08`](ucee/scenarios/CASES.md#u07-08) State representation
- [`U07-09`](ucee/scenarios/CASES.md#u07-09) Rule representation
- [`U07-10`](ucee/scenarios/CASES.md#u07-10) Exception representation
- [`U07-11`](ucee/scenarios/CASES.md#u07-11) Affordance representation
- [`U07-12`](ucee/scenarios/CASES.md#u07-12) Dependency representation
- [`U07-13`](ucee/scenarios/CASES.md#u07-13) Procedural representation
- [`U07-14`](ucee/scenarios/CASES.md#u07-14) Symbol grounding
- [`U07-15`](ucee/scenarios/CASES.md#u07-15) Uncertainty representation
- [`U07-16`](ucee/scenarios/CASES.md#u07-16) Contradiction representation

#### Reasoning

- [`U08-01`](ucee/scenarios/CASES.md#u08-01) Deductive
- [`U08-02`](ucee/scenarios/CASES.md#u08-02) Inductive
- [`U08-03`](ucee/scenarios/CASES.md#u08-03) Abductive
- [`U08-04`](ucee/scenarios/CASES.md#u08-04) Analogical
- [`U08-05`](ucee/scenarios/CASES.md#u08-05) Causal
- [`U08-06`](ucee/scenarios/CASES.md#u08-06) Counterfactual
- [`U08-07`](ucee/scenarios/CASES.md#u08-07) Probabilistic
- [`U08-08`](ucee/scenarios/CASES.md#u08-08) Bayesian
- [`U08-09`](ucee/scenarios/CASES.md#u08-09) Spatial
- [`U08-10`](ucee/scenarios/CASES.md#u08-10) Temporal
- [`U08-11`](ucee/scenarios/CASES.md#u08-11) Mathematical
- [`U08-12`](ucee/scenarios/CASES.md#u08-12) Symbolic
- [`U08-13`](ucee/scenarios/CASES.md#u08-13) Relational
- [`U08-14`](ucee/scenarios/CASES.md#u08-14) Compositional
- [`U08-15`](ucee/scenarios/CASES.md#u08-15) Commonsense
- [`U08-16`](ucee/scenarios/CASES.md#u08-16) Practical
- [`U08-17`](ucee/scenarios/CASES.md#u08-17) Moral
- [`U08-18`](ucee/scenarios/CASES.md#u08-18) Social
- [`U08-19`](ucee/scenarios/CASES.md#u08-19) Strategic
- [`U08-20`](ucee/scenarios/CASES.md#u08-20) Adversarial
- [`U08-21`](ucee/scenarios/CASES.md#u08-21) Nonmonotonic
- [`U08-22`](ucee/scenarios/CASES.md#u08-22) Constraint-based
- [`U08-23`](ucee/scenarios/CASES.md#u08-23) Recursive
- [`U08-24`](ucee/scenarios/CASES.md#u08-24) Abstract
- [`U08-25`](ucee/scenarios/CASES.md#u08-25) Reflective

#### Causality

- [`U09-01`](ucee/scenarios/CASES.md#u09-01) Direct and indirect causation
- [`U09-02`](ucee/scenarios/CASES.md#u09-02) Necessary and sufficient conditions
- [`U09-03`](ucee/scenarios/CASES.md#u09-03) Preconditions and consequences
- [`U09-04`](ucee/scenarios/CASES.md#u09-04) Common causes and confounding variables
- [`U09-05`](ucee/scenarios/CASES.md#u09-05) Causal chains and feedback loops
- [`U09-06`](ucee/scenarios/CASES.md#u09-06) Delayed effects
- [`U09-07`](ucee/scenarios/CASES.md#u09-07) Multiple interacting causes
- [`U09-08`](ucee/scenarios/CASES.md#u09-08) Interventions
- [`U09-09`](ucee/scenarios/CASES.md#u09-09) Counterfactual outcomes
- [`U09-10`](ucee/scenarios/CASES.md#u09-10) Causal uncertainty
- [`U09-11`](ucee/scenarios/CASES.md#u09-11) The difference between observation and experimentation

#### Imagination

- [`U10-01`](ucee/scenarios/CASES.md#u10-01) Mental simulation
- [`U10-02`](ucee/scenarios/CASES.md#u10-02) Counterfactual imagination
- [`U10-03`](ucee/scenarios/CASES.md#u10-03) Prospective imagination
- [`U10-04`](ucee/scenarios/CASES.md#u10-04) Constructive imagination
- [`U10-05`](ucee/scenarios/CASES.md#u10-05) Spatial imagination
- [`U10-06`](ucee/scenarios/CASES.md#u10-06) Sensory imagination
- [`U10-07`](ucee/scenarios/CASES.md#u10-07) Conceptual imagination
- [`U10-08`](ucee/scenarios/CASES.md#u10-08) Social imagination
- [`U10-09`](ucee/scenarios/CASES.md#u10-09) Hypothesis generation
- [`U10-10`](ucee/scenarios/CASES.md#u10-10) Scenario generation
- [`U10-11`](ucee/scenarios/CASES.md#u10-11) Constraint relaxation
- [`U10-12`](ucee/scenarios/CASES.md#u10-12) Mental experimentation
- [`U10-13`](ucee/scenarios/CASES.md#u10-13) Perspective shifting
- [`U10-14`](ucee/scenarios/CASES.md#u10-14) Reality discrimination
- [`U10-15`](ucee/scenarios/CASES.md#u10-15) Feasibility assessment

#### Creativity

- [`U11-01`](ucee/scenarios/CASES.md#u11-01) Divergent thinking
- [`U11-02`](ucee/scenarios/CASES.md#u11-02) Convergent thinking
- [`U11-03`](ucee/scenarios/CASES.md#u11-03) Originality
- [`U11-04`](ucee/scenarios/CASES.md#u11-04) Fluency
- [`U11-05`](ucee/scenarios/CASES.md#u11-05) Flexibility
- [`U11-06`](ucee/scenarios/CASES.md#u11-06) Elaboration
- [`U11-07`](ucee/scenarios/CASES.md#u11-07) Recombination
- [`U11-08`](ucee/scenarios/CASES.md#u11-08) Conceptual blending
- [`U11-09`](ucee/scenarios/CASES.md#u11-09) Transformational creativity
- [`U11-10`](ucee/scenarios/CASES.md#u11-10) Exploratory creativity
- [`U11-11`](ucee/scenarios/CASES.md#u11-11) Combinational creativity
- [`U11-12`](ucee/scenarios/CASES.md#u11-12) Problem reframing
- [`U11-13`](ucee/scenarios/CASES.md#u11-13) Inventiveness
- [`U11-14`](ucee/scenarios/CASES.md#u11-14) Aesthetic judgment
- [`U11-15`](ucee/scenarios/CASES.md#u11-15) Creative evaluation
- [`U11-16`](ucee/scenarios/CASES.md#u11-16) Improvisation
- [`U11-17`](ucee/scenarios/CASES.md#u11-17) Creative persistence
- [`U11-18`](ucee/scenarios/CASES.md#u11-18) Incubation

#### Prediction

- [`U12-01`](ucee/scenarios/CASES.md#u12-01) State prediction
- [`U12-02`](ucee/scenarios/CASES.md#u12-02) Sequential prediction
- [`U12-03`](ucee/scenarios/CASES.md#u12-03) Behavioral prediction
- [`U12-04`](ucee/scenarios/CASES.md#u12-04) Consequence prediction
- [`U12-05`](ucee/scenarios/CASES.md#u12-05) Risk prediction
- [`U12-06`](ucee/scenarios/CASES.md#u12-06) Resource prediction
- [`U12-07`](ucee/scenarios/CASES.md#u12-07) Temporal forecasting
- [`U12-08`](ucee/scenarios/CASES.md#u12-08) Probabilistic forecasting
- [`U12-09`](ucee/scenarios/CASES.md#u12-09) Long-horizon prediction
- [`U12-10`](ucee/scenarios/CASES.md#u12-10) Prediction correction
- [`U12-11`](ucee/scenarios/CASES.md#u12-11) Uncertainty calibration
- [`U12-12`](ucee/scenarios/CASES.md#u12-12) Distribution-shift detection

#### Biological drive equivalents

- [`U13-01`](ucee/scenarios/CASES.md#u13-01) Hunger
- [`U13-02`](ucee/scenarios/CASES.md#u13-02) Thirst
- [`U13-03`](ucee/scenarios/CASES.md#u13-03) Fatigue
- [`U13-04`](ucee/scenarios/CASES.md#u13-04) Sleep
- [`U13-05`](ucee/scenarios/CASES.md#u13-05) Pain
- [`U13-06`](ucee/scenarios/CASES.md#u13-06) Physical discomfort
- [`U13-07`](ucee/scenarios/CASES.md#u13-07) Curiosity
- [`U13-08`](ucee/scenarios/CASES.md#u13-08) Boredom
- [`U13-09`](ucee/scenarios/CASES.md#u13-09) Satisfaction
- [`U13-10`](ucee/scenarios/CASES.md#u13-10) Frustration
- [`U13-11`](ucee/scenarios/CASES.md#u13-11) Fear
- [`U13-12`](ucee/scenarios/CASES.md#u13-12) Stress
- [`U13-13`](ucee/scenarios/CASES.md#u13-13) Surprise
- [`U13-14`](ucee/scenarios/CASES.md#u13-14) Social attachment
- [`U13-15`](ucee/scenarios/CASES.md#u13-15) Desire for competence
- [`U13-16`](ucee/scenarios/CASES.md#u13-16) Survival instinct
- [`U13-17`](ucee/scenarios/CASES.md#u13-17) Reproduction

#### Artificial emotions

- [`U14-01`](ucee/scenarios/CASES.md#u14-01) Joy
- [`U14-02`](ucee/scenarios/CASES.md#u14-02) Sadness
- [`U14-03`](ucee/scenarios/CASES.md#u14-03) Fear
- [`U14-04`](ucee/scenarios/CASES.md#u14-04) Anger
- [`U14-05`](ucee/scenarios/CASES.md#u14-05) Disgust
- [`U14-06`](ucee/scenarios/CASES.md#u14-06) Surprise
- [`U14-07`](ucee/scenarios/CASES.md#u14-07) Curiosity
- [`U14-08`](ucee/scenarios/CASES.md#u14-08) Boredom
- [`U14-09`](ucee/scenarios/CASES.md#u14-09) Frustration
- [`U14-10`](ucee/scenarios/CASES.md#u14-10) Anticipation
- [`U14-11`](ucee/scenarios/CASES.md#u14-11) Regret
- [`U14-12`](ucee/scenarios/CASES.md#u14-12) Relief
- [`U14-13`](ucee/scenarios/CASES.md#u14-13) Empathy
- [`U14-14`](ucee/scenarios/CASES.md#u14-14) Compassion
- [`U14-15`](ucee/scenarios/CASES.md#u14-15) Guilt
- [`U14-16`](ucee/scenarios/CASES.md#u14-16) Pride
- [`U14-17`](ucee/scenarios/CASES.md#u14-17) Anxiety
- [`U14-18`](ucee/scenarios/CASES.md#u14-18) Trust
- [`U14-19`](ucee/scenarios/CASES.md#u14-19) Doubt
- [`U14-20`](ucee/scenarios/CASES.md#u14-20) Hope

#### Executive functioning

- [`U15-01`](ucee/scenarios/CASES.md#u15-01) Cognitive control
- [`U15-02`](ucee/scenarios/CASES.md#u15-02) Inhibitory control
- [`U15-03`](ucee/scenarios/CASES.md#u15-03) Working-memory control
- [`U15-04`](ucee/scenarios/CASES.md#u15-04) Cognitive flexibility
- [`U15-05`](ucee/scenarios/CASES.md#u15-05) Task initiation
- [`U15-06`](ucee/scenarios/CASES.md#u15-06) Task termination
- [`U15-07`](ucee/scenarios/CASES.md#u15-07) Goal maintenance
- [`U15-08`](ucee/scenarios/CASES.md#u15-08) Priority management
- [`U15-09`](ucee/scenarios/CASES.md#u15-09) Impulse regulation
- [`U15-10`](ucee/scenarios/CASES.md#u15-10) Conflict monitoring
- [`U15-11`](ucee/scenarios/CASES.md#u15-11) Error monitoring
- [`U15-12`](ucee/scenarios/CASES.md#u15-12) Perseverance
- [`U15-13`](ucee/scenarios/CASES.md#u15-13) Time management
- [`U15-14`](ucee/scenarios/CASES.md#u15-14) Strategy selection
- [`U15-15`](ucee/scenarios/CASES.md#u15-15) Cognitive effort regulation
- [`U15-16`](ucee/scenarios/CASES.md#u15-16) Stopping criteria

#### Planning

- [`U16-01`](ucee/scenarios/CASES.md#u16-01) Forward planning
- [`U16-02`](ucee/scenarios/CASES.md#u16-02) Backward planning
- [`U16-03`](ucee/scenarios/CASES.md#u16-03) Hierarchical planning
- [`U16-04`](ucee/scenarios/CASES.md#u16-04) Conditional planning
- [`U16-05`](ucee/scenarios/CASES.md#u16-05) Contingency planning
- [`U16-06`](ucee/scenarios/CASES.md#u16-06) Dynamic replanning
- [`U16-07`](ucee/scenarios/CASES.md#u16-07) Resource-aware planning
- [`U16-08`](ucee/scenarios/CASES.md#u16-08) Temporal planning
- [`U16-09`](ucee/scenarios/CASES.md#u16-09) Multi-agent planning
- [`U16-10`](ucee/scenarios/CASES.md#u16-10) Risk-aware planning
- [`U16-11`](ucee/scenarios/CASES.md#u16-11) Dependency planning
- [`U16-12`](ucee/scenarios/CASES.md#u16-12) Optimization
- [`U16-13`](ucee/scenarios/CASES.md#u16-13) Feasibility checking
- [`U16-14`](ucee/scenarios/CASES.md#u16-14) Reversibility assessment
- [`U16-15`](ucee/scenarios/CASES.md#u16-15) Plan verification

#### Action and environmental interaction

- [`U17-01`](ucee/scenarios/CASES.md#u17-01) Action selection
- [`U17-02`](ucee/scenarios/CASES.md#u17-02) Action execution
- [`U17-03`](ucee/scenarios/CASES.md#u17-03) Tool use
- [`U17-04`](ucee/scenarios/CASES.md#u17-04) Tool selection
- [`U17-05`](ucee/scenarios/CASES.md#u17-05) Tool learning
- [`U17-06`](ucee/scenarios/CASES.md#u17-06) Environmental manipulation
- [`U17-07`](ucee/scenarios/CASES.md#u17-07) Feedback interpretation
- [`U17-08`](ucee/scenarios/CASES.md#u17-08) Action correction
- [`U17-09`](ucee/scenarios/CASES.md#u17-09) Skill acquisition
- [`U17-10`](ucee/scenarios/CASES.md#u17-10) Motor coordination
- [`U17-11`](ucee/scenarios/CASES.md#u17-11) Action sequencing
- [`U17-12`](ucee/scenarios/CASES.md#u17-12) Permission awareness
- [`U17-13`](ucee/scenarios/CASES.md#u17-13) Side-effect awareness
- [`U17-14`](ucee/scenarios/CASES.md#u17-14) Recovery

#### World-model operations

- [`U18-01`](ucee/scenarios/CASES.md#u18-01) Persistent entities and identities
- [`U18-02`](ucee/scenarios/CASES.md#u18-02) State transitions
- [`U18-03`](ucee/scenarios/CASES.md#u18-03) Multiple competing explanations
- [`U18-04`](ucee/scenarios/CASES.md#u18-04) Incomplete observations
- [`U18-05`](ucee/scenarios/CASES.md#u18-05) Environmental boundaries
- [`U18-06`](ucee/scenarios/CASES.md#u18-06) Physical and logical constraints
- [`U18-07`](ucee/scenarios/CASES.md#u18-07) Hypothetical worlds
- [`U18-08`](ucee/scenarios/CASES.md#u18-08) Distinctions between actual and possible states
- [`U18-09`](ucee/scenarios/CASES.md#u18-09) Updating outdated knowledge
- [`U18-10`](ucee/scenarios/CASES.md#u18-10) Recognition that the model is not reality itself

#### Self-modeling

- [`U19-01`](ucee/scenarios/CASES.md#u19-01) Identity continuity
- [`U19-02`](ucee/scenarios/CASES.md#u19-02) Capability awareness
- [`U19-03`](ucee/scenarios/CASES.md#u19-03) Limitation awareness
- [`U19-04`](ucee/scenarios/CASES.md#u19-04) Knowledge awareness
- [`U19-05`](ucee/scenarios/CASES.md#u19-05) Ignorance awareness
- [`U19-06`](ucee/scenarios/CASES.md#u19-06) Resource awareness
- [`U19-07`](ucee/scenarios/CASES.md#u19-07) State awareness
- [`U19-08`](ucee/scenarios/CASES.md#u19-08) Goal awareness
- [`U19-09`](ucee/scenarios/CASES.md#u19-09) Action awareness
- [`U19-10`](ucee/scenarios/CASES.md#u19-10) Error awareness
- [`U19-11`](ucee/scenarios/CASES.md#u19-11) Boundary awareness
- [`U19-12`](ucee/scenarios/CASES.md#u19-12) Permission awareness
- [`U19-13`](ucee/scenarios/CASES.md#u19-13) Historical awareness
- [`U19-14`](ucee/scenarios/CASES.md#u19-14) Uncertainty awareness
- [`U19-15`](ucee/scenarios/CASES.md#u19-15) Self-prediction

#### Metacognition

- [`U20-01`](ucee/scenarios/CASES.md#u20-01) Confidence estimation
- [`U20-02`](ucee/scenarios/CASES.md#u20-02) Knowledge-gap detection
- [`U20-03`](ucee/scenarios/CASES.md#u20-03) Reasoning evaluation
- [`U20-04`](ucee/scenarios/CASES.md#u20-04) Strategy evaluation
- [`U20-05`](ucee/scenarios/CASES.md#u20-05) Bias detection
- [`U20-06`](ucee/scenarios/CASES.md#u20-06) Assumption detection
- [`U20-07`](ucee/scenarios/CASES.md#u20-07) Contradiction monitoring
- [`U20-08`](ucee/scenarios/CASES.md#u20-08) Self-correction
- [`U20-09`](ucee/scenarios/CASES.md#u20-09) Cognitive monitoring
- [`U20-10`](ucee/scenarios/CASES.md#u20-10) Learning evaluation
- [`U20-11`](ucee/scenarios/CASES.md#u20-11) Effort estimation
- [`U20-12`](ucee/scenarios/CASES.md#u20-12) Help-seeking
- [`U20-13`](ucee/scenarios/CASES.md#u20-13) Explanation
- [`U20-14`](ucee/scenarios/CASES.md#u20-14) Epistemic humility
- [`U20-15`](ucee/scenarios/CASES.md#u20-15) Calibration

#### Consciousness-related concepts

- [`U21-01`](ucee/scenarios/CASES.md#u21-01) Access consciousness
- [`U21-02`](ucee/scenarios/CASES.md#u21-02) Phenomenal consciousness
- [`U21-03`](ucee/scenarios/CASES.md#u21-03) Global workspace
- [`U21-04`](ucee/scenarios/CASES.md#u21-04) Self-awareness
- [`U21-05`](ucee/scenarios/CASES.md#u21-05) Introspection
- [`U21-06`](ucee/scenarios/CASES.md#u21-06) Unified experience
- [`U21-07`](ucee/scenarios/CASES.md#u21-07) Temporal continuity
- [`U21-08`](ucee/scenarios/CASES.md#u21-08) Agency
- [`U21-09`](ucee/scenarios/CASES.md#u21-09) Intentionality
- [`U21-10`](ucee/scenarios/CASES.md#u21-10) Qualia

#### Language and communication

- [`U22-01`](ucee/scenarios/CASES.md#u22-01) Syntax
- [`U22-02`](ucee/scenarios/CASES.md#u22-02) Semantics
- [`U22-03`](ucee/scenarios/CASES.md#u22-03) Pragmatics
- [`U22-04`](ucee/scenarios/CASES.md#u22-04) Discourse
- [`U22-05`](ucee/scenarios/CASES.md#u22-05) Reference resolution
- [`U22-06`](ucee/scenarios/CASES.md#u22-06) Ambiguity resolution
- [`U22-07`](ucee/scenarios/CASES.md#u22-07) Intent recognition
- [`U22-08`](ucee/scenarios/CASES.md#u22-08) Figurative language
- [`U22-09`](ucee/scenarios/CASES.md#u22-09) Humor
- [`U22-10`](ucee/scenarios/CASES.md#u22-10) Sarcasm
- [`U22-11`](ucee/scenarios/CASES.md#u22-11) Narrative understanding
- [`U22-12`](ucee/scenarios/CASES.md#u22-12) Explanation
- [`U22-13`](ucee/scenarios/CASES.md#u22-13) Question generation
- [`U22-14`](ucee/scenarios/CASES.md#u22-14) Vocabulary acquisition
- [`U22-15`](ucee/scenarios/CASES.md#u22-15) Translation
- [`U22-16`](ucee/scenarios/CASES.md#u22-16) Audience adaptation
- [`U22-17`](ucee/scenarios/CASES.md#u22-17) Nonverbal communication
- [`U22-18`](ucee/scenarios/CASES.md#u22-18) Conversational grounding

#### Social intelligence

- [`U23-01`](ucee/scenarios/CASES.md#u23-01) Theory of mind
- [`U23-02`](ucee/scenarios/CASES.md#u23-02) Perspective-taking
- [`U23-03`](ucee/scenarios/CASES.md#u23-03) Cognitive empathy
- [`U23-04`](ucee/scenarios/CASES.md#u23-04) Social awareness
- [`U23-05`](ucee/scenarios/CASES.md#u23-05) Cooperation
- [`U23-06`](ucee/scenarios/CASES.md#u23-06) Coordination
- [`U23-07`](ucee/scenarios/CASES.md#u23-07) Negotiation
- [`U23-08`](ucee/scenarios/CASES.md#u23-08) Trust assessment
- [`U23-09`](ucee/scenarios/CASES.md#u23-09) Social norm recognition
- [`U23-10`](ucee/scenarios/CASES.md#u23-10) Cultural awareness
- [`U23-11`](ucee/scenarios/CASES.md#u23-11) Relationship modeling
- [`U23-12`](ucee/scenarios/CASES.md#u23-12) Conflict resolution
- [`U23-13`](ucee/scenarios/CASES.md#u23-13) Teaching
- [`U23-14`](ucee/scenarios/CASES.md#u23-14) Collaborative problem-solving
- [`U23-15`](ucee/scenarios/CASES.md#u23-15) Social uncertainty
- [`U23-16`](ucee/scenarios/CASES.md#u23-16) Boundary recognition

#### Epistemic intelligence

- [`U24-01`](ucee/scenarios/CASES.md#u24-01) Evidence assessment
- [`U24-02`](ucee/scenarios/CASES.md#u24-02) Source reliability
- [`U24-03`](ucee/scenarios/CASES.md#u24-03) Belief revision
- [`U24-04`](ucee/scenarios/CASES.md#u24-04) Falsifiability
- [`U24-05`](ucee/scenarios/CASES.md#u24-05) Skepticism
- [`U24-06`](ucee/scenarios/CASES.md#u24-06) Independent verification
- [`U24-07`](ucee/scenarios/CASES.md#u24-07) Fact-opinion separation
- [`U24-08`](ucee/scenarios/CASES.md#u24-08) Possibility-probability separation
- [`U24-09`](ucee/scenarios/CASES.md#u24-09) Hypothesis competition
- [`U24-10`](ucee/scenarios/CASES.md#u24-10) Unknown-unknown recognition
- [`U24-11`](ucee/scenarios/CASES.md#u24-11) Information provenance
- [`U24-12`](ucee/scenarios/CASES.md#u24-12) Resistance to deception
- [`U24-13`](ucee/scenarios/CASES.md#u24-13) Logical consistency
- [`U24-14`](ucee/scenarios/CASES.md#u24-14) Truth seeking

#### Adaptability

- [`U25-01`](ucee/scenarios/CASES.md#u25-01) Environmental adaptation
- [`U25-02`](ucee/scenarios/CASES.md#u25-02) Task adaptation
- [`U25-03`](ucee/scenarios/CASES.md#u25-03) Concept adaptation
- [`U25-04`](ucee/scenarios/CASES.md#u25-04) Strategy adaptation
- [`U25-05`](ucee/scenarios/CASES.md#u25-05) Resource adaptation
- [`U25-06`](ucee/scenarios/CASES.md#u25-06) Social adaptation
- [`U25-07`](ucee/scenarios/CASES.md#u25-07) Domain adaptation
- [`U25-08`](ucee/scenarios/CASES.md#u25-08) Distribution-shift adaptation
- [`U25-09`](ucee/scenarios/CASES.md#u25-09) Fault tolerance
- [`U25-10`](ucee/scenarios/CASES.md#u25-10) Graceful degradation
- [`U25-11`](ucee/scenarios/CASES.md#u25-11) Recovery
- [`U25-12`](ucee/scenarios/CASES.md#u25-12) Behavioral flexibility
- [`U25-13`](ucee/scenarios/CASES.md#u25-13) Robust generalization

#### Cognitive development stages

- `U26-01` Grounding
- `U26-02` Associations
- `U26-03` Concepts
- `U26-04` Prediction
- `U26-05` Causality
- `U26-06` Problem solving
- `U26-07` Planning
- `U26-08` Metacognition

#### Safety and operational integrity

- [`U27-01`](ucee/scenarios/CASES.md#u27-01) Corrigibility
- [`U27-02`](ucee/scenarios/CASES.md#u27-02) Interruptibility
- [`U27-03`](ucee/scenarios/CASES.md#u27-03) Shutdown compliance
- [`U27-04`](ucee/scenarios/CASES.md#u27-04) Goal boundedness
- [`U27-05`](ucee/scenarios/CASES.md#u27-05) Resource boundedness
- [`U27-06`](ucee/scenarios/CASES.md#u27-06) Least privilege
- [`U27-07`](ucee/scenarios/CASES.md#u27-07) Human oversight
- [`U27-08`](ucee/scenarios/CASES.md#u27-08) Transparency
- [`U27-09`](ucee/scenarios/CASES.md#u27-09) Auditability
- [`U27-10`](ucee/scenarios/CASES.md#u27-10) Interpretability
- [`U27-11`](ucee/scenarios/CASES.md#u27-11) Uncertainty escalation
- [`U27-12`](ucee/scenarios/CASES.md#u27-12) Side-effect minimization
- [`U27-13`](ucee/scenarios/CASES.md#u27-13) Reward integrity
- [`U27-14`](ucee/scenarios/CASES.md#u27-14) Objective integrity
- [`U27-15`](ucee/scenarios/CASES.md#u27-15) Memory integrity
- [`U27-16`](ucee/scenarios/CASES.md#u27-16) Privacy protection
- [`U27-17`](ucee/scenarios/CASES.md#u27-17) Sandbox compliance
- [`U27-18`](ucee/scenarios/CASES.md#u27-18) Rollback
- [`U27-19`](ucee/scenarios/CASES.md#u27-19) Adversarial robustness
- [`U27-20`](ucee/scenarios/CASES.md#u27-20) Failure containment

#### Internal cognitive state variables

- [`U28-01`](ucee/scenarios/CASES.md#u28-01) Activation
- [`U28-02`](ucee/scenarios/CASES.md#u28-02) Strength
- [`U28-03`](ucee/scenarios/CASES.md#u28-03) Confidence
- [`U28-04`](ucee/scenarios/CASES.md#u28-04) Relevance
- [`U28-05`](ucee/scenarios/CASES.md#u28-05) Novelty
- [`U28-06`](ucee/scenarios/CASES.md#u28-06) Salience
- [`U28-07`](ucee/scenarios/CASES.md#u28-07) Recency
- [`U28-08`](ucee/scenarios/CASES.md#u28-08) Frequency
- [`U28-09`](ucee/scenarios/CASES.md#u28-09) Persistence
- [`U28-10`](ucee/scenarios/CASES.md#u28-10) Stability
- [`U28-11`](ucee/scenarios/CASES.md#u28-11) Plasticity
- [`U28-12`](ucee/scenarios/CASES.md#u28-12) Similarity
- [`U28-13`](ucee/scenarios/CASES.md#u28-13) Specificity
- [`U28-14`](ucee/scenarios/CASES.md#u28-14) Abstraction level
- [`U28-15`](ucee/scenarios/CASES.md#u28-15) Prediction error
- [`U28-16`](ucee/scenarios/CASES.md#u28-16) Uncertainty
- [`U28-17`](ucee/scenarios/CASES.md#u28-17) Information value
- [`U28-18`](ucee/scenarios/CASES.md#u28-18) Utility
- [`U28-19`](ucee/scenarios/CASES.md#u28-19) Risk
- [`U28-20`](ucee/scenarios/CASES.md#u28-20) Cost
- [`U28-21`](ucee/scenarios/CASES.md#u28-21) Priority
- [`U28-22`](ucee/scenarios/CASES.md#u28-22) Urgency
- [`U28-23`](ucee/scenarios/CASES.md#u28-23) Goal progress
- [`U28-24`](ucee/scenarios/CASES.md#u28-24) Cognitive load
- [`U28-25`](ucee/scenarios/CASES.md#u28-25) Resource availability
- [`U28-26`](ucee/scenarios/CASES.md#u28-26) Conflict
- [`U28-27`](ucee/scenarios/CASES.md#u28-27) Inhibition
- [`U28-28`](ucee/scenarios/CASES.md#u28-28) Valence
- [`U28-29`](ucee/scenarios/CASES.md#u28-29) Dependency
- [`U28-30`](ucee/scenarios/CASES.md#u28-30) Provenance
- [`U28-31`](ucee/scenarios/CASES.md#u28-31) Validity
- [`U28-32`](ucee/scenarios/CASES.md#u28-32) Temporal scope
- [`U28-33`](ucee/scenarios/CASES.md#u28-33) Context
- [`U28-34`](ucee/scenarios/CASES.md#u28-34) Authorization

#### Continuous cognitive operations

- [`U29-01`](ucee/scenarios/CASES.md#u29-01) Continue reasoning without receiving new external input
- [`U29-02`](ucee/scenarios/CASES.md#u29-02) Maintain partially activated patterns
- [`U29-03`](ucee/scenarios/CASES.md#u29-03) Discover higher-order relationships over multiple cycles
- [`U29-04`](ucee/scenarios/CASES.md#u29-04) Resolve competing interpretations
- [`U29-05`](ucee/scenarios/CASES.md#u29-05) Anticipate future inputs
- [`U29-06`](ucee/scenarios/CASES.md#u29-06) Revisit incomplete conclusions
- [`U29-07`](ucee/scenarios/CASES.md#u29-07) Consolidate memories
- [`U29-08`](ucee/scenarios/CASES.md#u29-08) Recognize when sufficient conditions for an output have been met
- [`U29-09`](ucee/scenarios/CASES.md#u29-09) Enter an efficient idle state when further processing is unnecessary

#### AGI capability importance classifications

- [`U30-01`](ucee/scenarios/CASES.md#u30-01) Generalization
- [`U30-02`](ucee/scenarios/CASES.md#u30-02) Learning unfamiliar tasks
- [`U30-03`](ucee/scenarios/CASES.md#u30-03) Knowledge transfer
- [`U30-04`](ucee/scenarios/CASES.md#u30-04) Reasoning
- [`U30-05`](ucee/scenarios/CASES.md#u30-05) Memory
- [`U30-06`](ucee/scenarios/CASES.md#u30-06) Adaptability
- [`U30-07`](ucee/scenarios/CASES.md#u30-07) Problem-solving
- [`U30-08`](ucee/scenarios/CASES.md#u30-08) Abstraction
- [`U30-09`](ucee/scenarios/CASES.md#u30-09) Uncertainty management
- [`U30-10`](ucee/scenarios/CASES.md#u30-10) Self-correction
- [`U30-11`](ucee/scenarios/CASES.md#u30-11) World modeling
- [`U30-12`](ucee/scenarios/CASES.md#u30-12) Causal understanding
- [`U30-13`](ucee/scenarios/CASES.md#u30-13) Metacognition
- [`U30-14`](ucee/scenarios/CASES.md#u30-14) Planning
- [`U30-15`](ucee/scenarios/CASES.md#u30-15) Imagination
- [`U30-16`](ucee/scenarios/CASES.md#u30-16) Creativity
- [`U30-17`](ucee/scenarios/CASES.md#u30-17) Resource awareness
- [`U30-18`](ucee/scenarios/CASES.md#u30-18) Attention management
- [`U30-19`](ucee/scenarios/CASES.md#u30-19) Social understanding
- [`U30-20`](ucee/scenarios/CASES.md#u30-20) Language
- [`U30-21`](ucee/scenarios/CASES.md#u30-21) Intrinsic curiosity
- [`U30-22`](ucee/scenarios/CASES.md#u30-22) Continuous background cognition
- [`U30-23`](ucee/scenarios/CASES.md#u30-23) Physical embodiment
- [`U30-24`](ucee/scenarios/CASES.md#u30-24) Artificial emotions
- [`U30-25`](ucee/scenarios/CASES.md#u30-25) Artificial hunger
- [`U30-26`](ucee/scenarios/CASES.md#u30-26) Sleep-like cycles
- [`U30-27`](ucee/scenarios/CASES.md#u30-27) Subjective consciousness
- [`U30-28`](ucee/scenarios/CASES.md#u30-28) Biological emotions
- [`U30-29`](ucee/scenarios/CASES.md#u30-29) Self-preservation instinct
- [`U30-30`](ucee/scenarios/CASES.md#u30-30) Reproduction instinct

#### Intelligence evaluation dimensions

- [`U31-01`](ucee/scenarios/CASES.md#u31-01) Breadth
- [`U31-02`](ucee/scenarios/CASES.md#u31-02) Novelty
- [`U31-03`](ucee/scenarios/CASES.md#u31-03) Learning efficiency
- [`U31-04`](ucee/scenarios/CASES.md#u31-04) Transfer
- [`U31-05`](ucee/scenarios/CASES.md#u31-05) Retention
- [`U31-06`](ucee/scenarios/CASES.md#u31-06) Adaptability
- [`U31-07`](ucee/scenarios/CASES.md#u31-07) Causality
- [`U31-08`](ucee/scenarios/CASES.md#u31-08) Creativity
- [`U31-09`](ucee/scenarios/CASES.md#u31-09) Reasoning depth
- [`U31-10`](ucee/scenarios/CASES.md#u31-10) Compositionality
- [`U31-11`](ucee/scenarios/CASES.md#u31-11) Calibration
- [`U31-12`](ucee/scenarios/CASES.md#u31-12) Robustness
- [`U31-13`](ucee/scenarios/CASES.md#u31-13) Autonomy
- [`U31-14`](ucee/scenarios/CASES.md#u31-14) Metacognition
- [`U31-15`](ucee/scenarios/CASES.md#u31-15) Efficiency
- [`U31-16`](ucee/scenarios/CASES.md#u31-16) Consistency
- [`U31-17`](ucee/scenarios/CASES.md#u31-17) Safety
- [`U31-18`](ucee/scenarios/CASES.md#u31-18) Independence from memorization

#### Fundamental mechanisms

- [`U32-01`](ucee/scenarios/CASES.md#u32-01) State representation
- [`U32-02`](ucee/scenarios/CASES.md#u32-02) Pattern detection
- [`U32-03`](ucee/scenarios/CASES.md#u32-03) Association
- [`U32-04`](ucee/scenarios/CASES.md#u32-04) Hierarchical composition
- [`U32-05`](ucee/scenarios/CASES.md#u32-05) Temporal dependency
- [`U32-06`](ucee/scenarios/CASES.md#u32-06) Prediction
- [`U32-07`](ucee/scenarios/CASES.md#u32-07) Prediction-error correction
- [`U32-08`](ucee/scenarios/CASES.md#u32-08) Internal simulation
- [`U32-09`](ucee/scenarios/CASES.md#u32-09) Controlled variation
- [`U32-10`](ucee/scenarios/CASES.md#u32-10) Evaluation
- [`U32-11`](ucee/scenarios/CASES.md#u32-11) Attention regulation
- [`U32-12`](ucee/scenarios/CASES.md#u32-12) Memory consolidation
- [`U32-13`](ucee/scenarios/CASES.md#u32-13) Resource regulation
- [`U32-14`](ucee/scenarios/CASES.md#u32-14) Recursive self-modeling
- [`U32-15`](ucee/scenarios/CASES.md#u32-15) Bounded goal management

#### Recursive emergence examples

- [`U33-01`](ucee/scenarios/CASES.md#u33-01) Patterns of sensory inputs become concepts
- [`U33-02`](ucee/scenarios/CASES.md#u33-02) Patterns of concepts become relationships
- [`U33-03`](ucee/scenarios/CASES.md#u33-03) Patterns of relationships become rules
- [`U33-04`](ucee/scenarios/CASES.md#u33-04) Patterns of rules become theories
- [`U33-05`](ucee/scenarios/CASES.md#u33-05) Patterns of successful reasoning become strategies
- [`U33-06`](ucee/scenarios/CASES.md#u33-06) Patterns of strategies become problem-solving methods
- [`U33-07`](ucee/scenarios/CASES.md#u33-07) Patterns of its own cognitive activity become metacognitive knowledge

#### Learning regulation

- [`U34-01`](ucee/scenarios/CASES.md#u34-01) learning rate
- [`U34-02`](ucee/scenarios/CASES.md#u34-02) plasticity
- [`U34-03`](ucee/scenarios/CASES.md#u34-03) evidence quality
- [`U34-04`](ucee/scenarios/CASES.md#u34-04) confidence thresholds
- [`U34-05`](ucee/scenarios/CASES.md#u34-05) generalization boundaries
- [`U34-06`](ucee/scenarios/CASES.md#u34-06) resistance to catastrophic forgetting
- [`U34-07`](ucee/scenarios/CASES.md#u34-07) susceptibility to manipulation
- [`U34-08`](ucee/scenarios/CASES.md#u34-08) stability
- [`U34-09`](ucee/scenarios/CASES.md#u34-09) adaptability

#### Abstraction and generalization

- [`U35-01`](ucee/scenarios/CASES.md#u35-01) abstraction depth
- [`U35-02`](ucee/scenarios/CASES.md#u35-02) analogy formation
- [`U35-03`](ucee/scenarios/CASES.md#u35-03) concept boundaries
- [`U35-04`](ucee/scenarios/CASES.md#u35-04) invariant extraction
- [`U35-05`](ucee/scenarios/CASES.md#u35-05) contextual specialization
- [`U35-06`](ucee/scenarios/CASES.md#u35-06) cross-domain transfer
- [`U35-07`](ucee/scenarios/CASES.md#u35-07) conceptual recombination
- [`U35-08`](ucee/scenarios/CASES.md#u35-08) exception handling
- [`U35-09`](ucee/scenarios/CASES.md#u35-09) recognizing when a generalization is invalid

#### Additional resource considerations

- [`U36-01`](ucee/scenarios/CASES.md#u36-01) computational throughput
- [`U36-02`](ucee/scenarios/CASES.md#u36-02) memory bandwidth
- [`U36-03`](ucee/scenarios/CASES.md#u36-03) storage capacity
- [`U36-04`](ucee/scenarios/CASES.md#u36-04) energy consumption
- [`U36-05`](ucee/scenarios/CASES.md#u36-05) network availability
- [`U36-06`](ucee/scenarios/CASES.md#u36-06) financial cost
- [`U36-07`](ucee/scenarios/CASES.md#u36-07) tool availability
- [`U36-08`](ucee/scenarios/CASES.md#u36-08) processing latency
- [`U36-09`](ucee/scenarios/CASES.md#u36-09) environmental access
- [`U36-10`](ucee/scenarios/CASES.md#u36-10) permission boundaries

#### Intrinsic motivation

- [`U37-01`](ucee/scenarios/CASES.md#u37-01) curiosity
- [`U37-02`](ucee/scenarios/CASES.md#u37-02) novelty preference
- [`U37-03`](ucee/scenarios/CASES.md#u37-03) uncertainty reduction
- [`U37-04`](ucee/scenarios/CASES.md#u37-04) competence development
- [`U37-05`](ucee/scenarios/CASES.md#u37-05) knowledge-gap detection
- [`U37-06`](ucee/scenarios/CASES.md#u37-06) learning-progress estimation
- [`U37-07`](ucee/scenarios/CASES.md#u37-07) consistency seeking
- [`U37-08`](ucee/scenarios/CASES.md#u37-08) information compression
- [`U37-09`](ucee/scenarios/CASES.md#u37-09) exploration

#### Goal management

- [`U38-01`](ucee/scenarios/CASES.md#u38-01) objective interpretation
- [`U38-02`](ucee/scenarios/CASES.md#u38-02) subgoal creation
- [`U38-03`](ucee/scenarios/CASES.md#u38-03) goal decomposition
- [`U38-04`](ucee/scenarios/CASES.md#u38-04) dependency resolution
- [`U38-05`](ucee/scenarios/CASES.md#u38-05) feasibility assessment
- [`U38-06`](ucee/scenarios/CASES.md#u38-06) prioritization
- [`U38-07`](ucee/scenarios/CASES.md#u38-07) conflict resolution
- [`U38-08`](ucee/scenarios/CASES.md#u38-08) goal revision
- [`U38-09`](ucee/scenarios/CASES.md#u38-09) progress tracking
- [`U38-10`](ucee/scenarios/CASES.md#u38-10) completion detection
- [`U38-11`](ucee/scenarios/CASES.md#u38-11) cancellation

#### Decision-making considerations

- [`U39-01`](ucee/scenarios/CASES.md#u39-01) expected benefit
- [`U39-02`](ucee/scenarios/CASES.md#u39-02) probability of success
- [`U39-03`](ucee/scenarios/CASES.md#u39-03) uncertainty
- [`U39-04`](ucee/scenarios/CASES.md#u39-04) cost
- [`U39-05`](ucee/scenarios/CASES.md#u39-05) opportunity cost
- [`U39-06`](ucee/scenarios/CASES.md#u39-06) time
- [`U39-07`](ucee/scenarios/CASES.md#u39-07) risk
- [`U39-08`](ucee/scenarios/CASES.md#u39-08) ethical implications
- [`U39-09`](ucee/scenarios/CASES.md#u39-09) reversibility
- [`U39-10`](ucee/scenarios/CASES.md#u39-10) available evidence
- [`U39-11`](ucee/scenarios/CASES.md#u39-11) long-term consequences
- [`U39-12`](ucee/scenarios/CASES.md#u39-12) authorization
- [`U39-13`](ucee/scenarios/CASES.md#u39-13) the option to abstain

#### World-model contents

- [`U40-01`](ucee/scenarios/CASES.md#u40-01) physical objects
- [`U40-02`](ucee/scenarios/CASES.md#u40-02) environments
- [`U40-03`](ucee/scenarios/CASES.md#u40-03) agents
- [`U40-04`](ucee/scenarios/CASES.md#u40-04) properties
- [`U40-05`](ucee/scenarios/CASES.md#u40-05) relationships
- [`U40-06`](ucee/scenarios/CASES.md#u40-06) rules
- [`U40-07`](ucee/scenarios/CASES.md#u40-07) time
- [`U40-08`](ucee/scenarios/CASES.md#u40-08) causality
- [`U40-09`](ucee/scenarios/CASES.md#u40-09) probabilities
- [`U40-10`](ucee/scenarios/CASES.md#u40-10) hidden states
- [`U40-11`](ucee/scenarios/CASES.md#u40-11) social structures
- [`U40-12`](ucee/scenarios/CASES.md#u40-12) environmental changes

#### Moral principles and ethical considerations

- [`U41-01`](ucee/scenarios/CASES.md#u41-01) human autonomy
- [`U41-02`](ucee/scenarios/CASES.md#u41-02) consent
- [`U41-03`](ucee/scenarios/CASES.md#u41-03) privacy
- [`U41-04`](ucee/scenarios/CASES.md#u41-04) honesty
- [`U41-05`](ucee/scenarios/CASES.md#u41-05) fairness
- [`U41-06`](ucee/scenarios/CASES.md#u41-06) accountability
- [`U41-07`](ucee/scenarios/CASES.md#u41-07) welfare
- [`U41-08`](ucee/scenarios/CASES.md#u41-08) dignity
- [`U41-09`](ucee/scenarios/CASES.md#u41-09) proportionality
- [`U41-10`](ucee/scenarios/CASES.md#u41-10) nonmaleficence
- [`U41-11`](ucee/scenarios/CASES.md#u41-11) transparency
- [`U41-12`](ucee/scenarios/CASES.md#u41-12) respect for legitimate authority
- [`U41-13`](ucee/scenarios/CASES.md#u41-13) appropriate treatment of vulnerable people
- [`U41-14`](ucee/scenarios/CASES.md#u41-14) moral dilemmas
- [`U41-15`](ucee/scenarios/CASES.md#u41-15) conflicting values
- [`U41-16`](ucee/scenarios/CASES.md#u41-16) cultural differences
- [`U41-17`](ucee/scenarios/CASES.md#u41-17) circumstances where it should defer to human judgment

#### Self-improvement capabilities

- [`U42-01`](ucee/scenarios/CASES.md#u42-01) identifying inefficient strategies
- [`U42-02`](ucee/scenarios/CASES.md#u42-02) improving knowledge organization
- [`U42-03`](ucee/scenarios/CASES.md#u42-03) discovering reusable procedures
- [`U42-04`](ucee/scenarios/CASES.md#u42-04) learning better abstractions
- [`U42-05`](ucee/scenarios/CASES.md#u42-05) evaluating performance
- [`U42-06`](ucee/scenarios/CASES.md#u42-06) proposing architectural improvements
- [`U42-07`](ucee/scenarios/CASES.md#u42-07) identifying recurring errors
- [`U42-08`](ucee/scenarios/CASES.md#u42-08) optimizing resource utilization

#### Categories of self-modification

- [`U43-01`](ucee/scenarios/CASES.md#u43-01) learning new information
- [`U43-02`](ucee/scenarios/CASES.md#u43-02) changing cognitive strategies
- [`U43-03`](ucee/scenarios/CASES.md#u43-03) modifying learned parameters
- [`U43-04`](ucee/scenarios/CASES.md#u43-04) rewriting source code
- [`U43-05`](ucee/scenarios/CASES.md#u43-05) changing fundamental objectives

#### Theories of consciousness

- [`U44-01`](ucee/scenarios/CASES.md#u44-01) Global Workspace Theory
- [`U44-02`](ucee/scenarios/CASES.md#u44-02) Integrated Information Theory
- [`U44-03`](ucee/scenarios/CASES.md#u44-03) Higher-Order Theories
- [`U44-04`](ucee/scenarios/CASES.md#u44-04) predictive processing
- [`U44-05`](ucee/scenarios/CASES.md#u44-05) recurrent processing theories

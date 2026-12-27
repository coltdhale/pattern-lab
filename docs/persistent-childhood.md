# KEV’s persistent childhood

Development direction agreed on 27 December 2026. This records the proposal as it stood at the start of implementation. The [implementation log](childhood-implementation.md) distinguishes working features from future experiments.

**Yes, I think expanding the playground is absolutely the right direction.** I also think we're reaching an important turning point in KEV's development, and I'd like to approach it carefully.

I've been thinking about your original concept, what we've built, and what the experimental results actually tell us.

I think we should start treating KEV as a developing intelligence with a persistent existence, an education, and opportunities to independently acquire capabilities.

## 1. What I think KEV needs most

Imagine raising a child in a house containing four rooms, six toys, two people who repeatedly ask the same question, and three educational exercises.

Eventually, that child is going to exhaust most of the available opportunities for discovery.

That's approximately where KEV is today. His environment is enormously simpler than his potential learning space. However, even if we gave KEV a thousand rooms tomorrow, I suspect he would eventually encounter the same problem.

He needs several additional capabilities.

| Capability | Current state | Where we need to go |
|---|---|---|
| Pattern recognition | Working | Increasingly complex compositions |
| Exploration | Working well | Purposeful investigation |
| Memory | Persistent | Selective, contextual recall |
| Language | Basic learned constructions | Grounded understanding |
| Planning | Limited | Independently constructed plans |
| Curiosity | Novelty-driven | Knowledge-driven |
| Skill acquisition | Partially working | Self-directed skill development |
| Social interaction | Extremely limited | Communication with consequences |
| Imagination | Early foundations | Internal simulation of possibilities |
| Objectives | Mostly externally established | Internally generated and evaluated |

I would develop the environment and these capabilities together.

## 2. Give KEV a much richer world

I'd expand the existing playground into something resembling a miniature civilization. Preserve his current world as his childhood home. Everything he's already discovered should remain accessible. Then open up the surrounding environment.

```text
                    ┌──────────────┐
                    │ Observatory  │
                    └──────┬───────┘
                           │
 ┌───────────┐      ┌──────┴───────┐      ┌───────────┐
 │  Forest   ├──────┤    School    ├──────┤  Library  │
 └─────┬─────┘      └──────┬───────┘      └─────┬─────┘
       │                   │                    │
 ┌─────┴─────┐      ┌──────┴───────┐      ┌─────┴─────┐
 │   Farm    ├──────┤ Town Square  ├──────┤ Workshop  │
 └─────┬─────┘      └──────┬───────┘      └─────┬─────┘
       │                   │                    │
 ┌─────┴─────┐      ┌──────┴───────┐      ┌─────┴─────┐
 │  River    ├──────┤ KEV's Home   ├──────┤  Market   │
 └───────────┘      └──────────────┘      └───────────┘
```

Every location should offer different opportunities for learning.

### The workshop

- Assemble and disassemble objects.
- Discover combinations of materials.
- Experiment with tools.
- Repair broken objects.
- Observe mechanical relationships.

### The farm

- Plant seeds.
- Discover relationships between water, light and growth.
- Experience delayed consequences.
- Learn about resource management.
- Observe changes over multiple days.

### The market

- Exchange objects.
- Develop an understanding of quantities and relative value.
- Negotiate with inhabitants.
- Discover scarcity.

### The observatory

- Observe recurring environmental events.
- Learn temporal relationships.
- Experiment with predictions.
- Discover cycles and changes.

### The forest

- Explore unfamiliar terrain.
- Encounter uncertain outcomes.
- Discover resources.
- Learn navigation and spatial relationships.

I'd introduce environmental changes, weather, object deterioration, limited resources, new inhabitants and events that occur independently of KEV.

**The world should continue existing even when KEV isn't looking at something.** That creates a reason to develop memory, expectations and an understanding of cause and effect.

## 3. Absolutely connect the inhabitants to Ollama

I really like this idea. I think it could become one of the most valuable parts of the entire experiment.

I'd give the inhabitants distinct personalities, knowledge, responsibilities, memories and objectives.

| Character | Role | Educational opportunity |
|---|---|---|
| Ada | Teacher | Language and explanations |
| Kit | Friend | Cooperation and conversation |
| Mira | Librarian | Information gathering |
| Theo | Engineer | Construction and problem-solving |
| June | Farmer | Time and causality |
| Eli | Merchant | Mathematics and negotiation |
| Nova | Researcher | Experimentation and discovery |

They could share a small Ollama model while maintaining independent character memories.

An interaction might look something like this.

> **Ada** — I'm trying to get some water to the garden. Could you help me?

KEV might do nothing. He might walk away. He might investigate the garden. He might attempt to communicate.

Eventually, through demonstrations and experience, he could discover what Ada means.

**Ollama would play the inhabitants. KEV would remain entirely his own intelligence.**

```text
              Ollama language model
                       │
             Simulated inhabitants
                       │
           Speech, requests, reactions
                       │
              Simulated environment
                       │
               KEV's sensory inputs
                       │
              KEV's learned network
                       │
                Independent actions
```

Ollama should never secretly generate KEV's responses, make his decisions or provide his reasoning. Otherwise, we'd have difficulty determining what we've actually accomplished.

### Security

I would preserve KEV's existing isolation.

The Ollama connection would belong to a separate trusted character service. KEV would have no direct network access, API credentials, filesystem access or ability to issue commands to Ollama.

Only validated simulation events and ordinary text would cross that boundary. I'd also keep an option to run recorded character conversations offline for reproducible experiments.

## 4. Make the Library an actual knowledge repository

I'd give the Library real educational material organized into subjects.

```text
Library
├── Language
│   ├── Vocabulary
│   ├── Grammar
│   ├── Conversations
│   └── Stories
├── Mathematics
│   ├── Counting
│   ├── Arithmetic
│   ├── Geometry
│   └── Relationships
├── Science
│   ├── Materials
│   ├── Motion
│   └── Energy
├── World knowledge
│   ├── Tools
│   ├── Locations
│   └── Inhabitants
└── Reference
    ├── Dictionaries
    ├── Maps
    └── Instructions
```

KEV should be able to discover books, examine them, revisit them and eventually search for information.

Initially, I'd use a carefully constructed collection of educational texts, grounded diagrams and interactive demonstrations. **Source the reading material by downloading existing works from the internet.** Save the source, edition and integrity information so the library can be rebuilt offline. Keep downloading outside the learner.

Imagine this sequence.

1. KEV encounters a locked door.
2. He experiments unsuccessfully.
3. He encounters a book about locks.
4. He learns something about keys.
5. He discovers an object resembling a key.
6. He attempts to use it.
7. The door opens.
8. He retains the relationship.

Eventually, we want him to discover that **obtaining information is itself a useful action.**

That's an extremely important developmental milestone. We should never directly insert the contents of a book into KEV's learned network as established facts. Reading should provide sensory experience that his algorithm must process, associate, retain and apply.

## 5. The biggest mathematical addition I would make

### Curiosity based on learning progress

Right now, KEV receives an incentive for encountering unfamiliar effects. That's useful early in development, but it has a weakness.

Imagine giving KEV a television displaying random static. Every frame would be different. A sufficiently novelty-driven system might spend its entire existence looking at it.

I'd introduce another measure of curiosity.

**How much better is KEV becoming at understanding something?**

A simple starting point would be

$$
\text{Learning Progress} = \text{Earlier Prediction Error} - \text{Recent Prediction Error}
$$

Consider three environments.

| Experience | Earlier error | Recent error | Learning progress |
|---|---:|---:|---:|
| Familiar door | 0.05 | 0.04 | 0.01 |
| Unfamiliar machine | 0.90 | 0.40 | 0.50 |
| Random noise | 0.95 | 0.94 | 0.01 |

The unfamiliar machine becomes particularly interesting. KEV is discovering how it works.

I'd combine this with his existing novelty, resource allocation, outcome and uncertainty mechanisms.

$$
P = \frac{w_1N + w_2L + w_3U + w_4V}{1+C}
$$

- **N** represents novelty.
- **L** represents learning progress.
- **U** represents reducible uncertainty.
- **V** represents demonstrated usefulness.
- **C** represents computational and action cost.

The weights should themselves adapt according to subsequent experience.

I'd make this equation an initial mechanism whose usefulness can be evaluated and improved.

## 6. Allow KEV to create his own reusable skills

This is probably the most important architectural improvement I would make. It goes directly back to your original idea.

Imagine KEV learns the following.

```text
P1 = Recognize door
P2 = Recognize key
P3 = Pick up object
P4 = Move toward object
P5 = Apply object
```

He repeatedly experiences successful combinations.

```text
P6 = P4 → P3
P7 = P1 → P2 → P6 → P5
```

Eventually, P7 becomes a reusable model in its own right. It can participate in larger structures.

```text
P8  = Find destination
P9  = Navigate unfamiliar location
P10 = P8 → P9 → P7
```

We shouldn't have to program a function named `unlock_door()` into KEV's intelligence. The environment implements the physical rules governing doors.

**KEV discovers the behavioral relationships.**

I'd introduce a process through which any recurring sequence of observations, decisions, transformations and consequences could become a candidate skill.

Each candidate would accumulate evidence about when it works, when it fails, what conditions it requires, what it changes, how expensive it is, whether it improves future decisions and whether other learned models depend on it.

This directly addresses the problem we discovered with his 256 new pathways.

## 7. Give him the ability to experiment internally

I think our DREAM concept should become considerably more important.

I'd divide KEV's experience into three broad activities, with the freedom to allocate resources dynamically between them.

- **Experiencing** means receiving information and interacting with the environment.
- **Reflecting** means reviewing previous experiences and discovering relationships that were missed.
- **Imagining** means using learned relationships to simulate possible future experiences.

```text
Current situation
    I possess an object.
    There is a closed door.

Possible action A
    Drop object.
    Predicted consequence...

Possible action B
    Apply object to door.
    Predicted consequence...

Possible action C
    Ask an inhabitant.
    Predicted consequence...
```

KEV could perform some of these experiments internally before executing a physical action.

The critical rule is that imagined outcomes must remain distinguishable from observed outcomes. He should never strengthen a factual belief simply because he imagined it successfully.

## 8. Give KEV the beginnings of self-generated objectives

Currently, much of KEV's behavior is guided by externally defined incentives.

I'd like him to gradually develop objectives from relationships he's discovered.

- An unsuccessful prediction creates an unresolved question.
- An incomplete learned sequence creates a possible completion objective.
- A repeatedly useful object becomes worth locating.
- A remembered request creates a possible social objective.
- A successful outcome creates an opportunity for further investigation.

Imagine a network of competing objectives accumulating and losing importance over time.

```text
Investigate unfamiliar machine       0.82
Find missing object                 0.73
Answer Ada's question               0.68
Explore unexplored location         0.52
Review unsuccessful experience     0.41
```

Those would be illustrative scores derived from experience. The objective types themselves should be able to develop from learned patterns.

This brings us back to your interest in swarm mathematics.

Individual small models could independently contribute activation toward possible actions and objectives. Useful relationships reinforce one another, competing relationships inhibit one another, and unsuccessful proposals gradually lose influence.

I'd explore whether coordinated behavior can emerge from those local interactions.

## 9. Give him a much better education

We have given him a remarkably small amount of educational material relative to what we're expecting him to accomplish.

I'd establish a persistent educational environment with increasing complexity.

| Educational area | Example experiences |
|---|---|
| Object permanence | Objects hidden and subsequently recovered |
| Language | Naming, descriptions, requests and conversations |
| Causality | Switches, mechanisms, tools and delayed outcomes |
| Mathematics | Quantities, combinations, differences and comparisons |
| Spatial reasoning | Maps, navigation and changing environments |
| Social reasoning | Cooperation, sharing and communication |
| Abstract reasoning | Analogies and unfamiliar relationships |
| Creativity | Building objects and discovering alternative solutions |
| Long-term planning | Projects requiring many interconnected actions |

I wouldn't require him to graduate through fixed educational stages. All of these opportunities should coexist, with his attention and ability determining what he engages with.

## 10. Protect his current existence

Before making any substantial changes, I would preserve his complete current state.

I'd implement a versioned system allowing us to maintain multiple developmental branches.

```text
KEV
├── Original classroom checkpoint
├── Original playground checkpoint
├── Developmental checkpoint 001
│   ├── Continuing resident
│   ├── Expanded environment experiment
│   └── Alternative architecture experiment
└── Future developmental checkpoints
```

This lets us investigate several questions.

- What happens if two identical KEVs receive different educations?
- What happens if one has access to language-model-driven inhabitants?
- What happens if one spends more time dreaming?
- Does a more complex environment produce a more capable intelligence?
- Does knowledge transfer when KEV enters an unfamiliar environment?

Our original resident should remain recoverable throughout development.

I'd also expand the visualizer so we can inspect objectives, memory formation, pathway usefulness, internal predictions, attempted plans, conversations and computational resource allocation.

## 11. My biggest concern about our direction

There is a danger that we gradually build an extremely sophisticated simulation containing a collection of individually programmed intelligence capabilities.

That could produce something impressive to watch while moving us away from your original research goal.

I would establish a fundamental architectural principle.

> **Every new capability should, wherever practical, be expressible through the same underlying mechanisms of observation, association, composition, prediction, action, feedback and retention.**

We can hardcode the laws of the simulated universe. We can provide primitive mathematical operations. We can establish fundamental learning mechanisms and safety boundaries.

The knowledge of how to solve problems within that universe should emerge through experience.

That is what makes this project particularly interesting to me.

## 12. My recommended implementation order

| Phase | Development |
|---|---|
| 1 | Preserve KEV, introduce developmental branching and recovery |
| 2 | Improve pathway evaluation, retention and skill formation |
| 3 | Introduce learning-progress curiosity and self-generated objectives |
| 4 | Expand the persistent world and available interactions |
| 5 | Introduce the Library and grounded educational resources |
| 6 | Connect isolated Ollama-powered inhabitants |
| 7 | Expand DREAM, internal simulations and prospective planning |
| 8 | Introduce extended independent development and transfer experiments |

I would keep KEV learning continuously throughout these phases.

## My personal assessment

I think this project deserves a substantially larger experiment.

We have evidence that KEV can develop useful relationships, adapt his behavior, compose learned structures, retain experience and outperform simple exploration strategies in this environment.

We have equally important evidence that his language understanding, autonomous skill acquisition and generalization remain limited.

We haven't demonstrated general intelligence. We also haven't established the fundamental limits of this architecture.

**What I would like to discover is whether a sufficiently rich collection of extremely simple learning mechanisms, recursively building upon one another through persistent experience, can develop capabilities that we never explicitly designed.**

That's the experiment I think we're really conducting. And I would make every upcoming development decision serve that experiment.

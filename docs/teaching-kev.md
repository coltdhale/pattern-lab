# Teaching KEV from saved examples

KEV's classroom now keeps its own SQLite memory between runs. The lesson books contain synthetic English about deliveries and gifts. They exercise a small part of language learning.

## Use the saved classroom

From the project root, run both books with one command.

```sh
docker compose run --rm --build classroom
```

The first run sends 610 inputs. A second run on the same memory should print zero new inputs for both books. The worker exits when it finishes. The named volume `classroom-data` keeps `/data/student.sqlite3` separate from the web lab, room tests and exam copies. Removing this volume would erase classroom progress.

| Material | Contents |
| --- | --- |
| [Book 1](../examples/lessons/english-01.txt) | 350 passages, 580 inputs. Objects, properties, destinations, descriptions, transfers and two ways to ask for directions. |
| [Book 2](../examples/lessons/english-02.txt) | 18 passages, 30 inputs. A third question form and two-word names. Builds on Book 1. |
| [Dispatch lessons](../examples/lessons/dispatch/) | 22 separate lesson sets. Two development sets and 20 comparison sets. Assignments conflict across worlds, so each comparison starts in separate memory. |
| [Checks](../examples/exams/) | Questions, scene updates, action menus, timing and answer keys. The classroom replay command never reads these files. |
| [Results](../experiments/english-lessons.json) | Individual comparison scores, time, memory size, learning stages and harder simulations. |

Each nonblank line is one observation. A blank line resets the current exchange while keeping learned knowledge. For example, a fact can stand alone. Put a prompt and its demonstration on adjacent lines.

```text
The notebook is violet.

What color is the notebook?
Violet
```

Append complete passages after a blank line, or create a new UTF-8 file. KEV checks the previously consumed prefix against a saved digest. Give revised material a new file name. Editing old examples in place would make its memory disagree with the book. To teach another book, put it under `examples/lessons/` and run this command with its file name.

```sh
docker compose run --rm --build classroom examples/lessons/english-03.txt
```

Use `--blocks 20` before the file name to process up to 20 new passages. The cursor is per stream and file name. Use one writer per memory. Every ten passages or at the end of a shorter batch, the worker commits the cursor, decisions, observation log, sensory state, and byte detectors together. A failed batch rolls back. Restarting clears short-term dialogue context.

The worker runs as UID 10001 with no external model calls, no published ports, [Docker networking disabled](https://docs.docker.com/engine/network/drivers/none/), a read-only root, dropped capabilities and [resource limits](https://docs.docker.com/engine/containers/resource_constraints/). The initial image build can download dependencies. Keep the memory private, as the live event journal includes input and output text. This is a bounded offline job. A separate watchdog, automatic quarantine and an always-on service remain future work.

## What changed in the learner

In [dispatch set 92000](../examples/lessons/dispatch/92000.txt), KEV saw “Rae carries the box.” and “The box goes to Riga.” It learned from answers about other people. After reopening the database, it answered “Where should Rae go?” with “Rae should travel to Riga.” The decision cited observations 103 and 133. That reply had never appeared in the teaching text.

1. [SequenceRules](../pattern_lab/sequence_rules.py) compares two different transitions. Positions that stay fixed suggest a pattern. Positions that vary together suggest reusable variables. It can reorder variables or follow parallel paths through other observations. It keeps punctuation, so a question and a statement can have different signatures.
2. The learner predicts before seeing the next observation. An unchanged example cannot confirm its own generalization. A proposed rule needs more later hits than misses. Its weight is `hits / (hits + misses + 1)`. Missing bindings leave the rule without an answer.
3. A confirmed rule becomes a firing with a reusable ID. It competes through the existing pathways and can participate in larger pairs. An output matching a menu entry also gives the planner a prior. Reward updates that role across different action names. Conflicting bindings prevent copying a prior state's literal move. An explicitly successful single-step action can serve as a demonstration.
4. Text and lists of symbol IDs share this path. The experiments supply token boundaries for the symbol lists. The learner still depends on a programmed word and punctuation splitter for ordinary text. A reply can copy new tokens into an observed structure. It has no general grammar or independent source of world knowledge.

The engine currently examines up to 32 tokens in a sequence and searches a bounded number of nearby rows, rules and paths. It prefers the newest matching relation. This is a bias toward change, and conflicting observations can yield multiple plausible answers. Variable-width phrases need additional examples. Persistent rows can grow even when per-step work is bounded.

## Evidence and limits

Twenty matched worlds, numbered 92000 through 92019, each had 40 facts, 35 demonstrated exchanges and 55 checks. Each column below has 100 opportunities per row. All four conditions kept learning. The control with rules disabled kept the original exact dialogue memory, sensory learning, pathway forecasts and planner. Menus received feedback after the choice. No text answer key entered the learner. We scored the words in order after normalizing punctuation and case.

| Check | Fresh | Facts only | Taught, rules off | Taught, rules on |
| --- | ---: | ---: | ---: | ---: |
| Repeated question after restart | 0 | 0 | 100 | 100 |
| One observed link | 0 | 0 | 0 | 100 |
| Reverse a link | 0 | 0 | 0 | 100 |
| Two links | 0 | 0 | 0 | 100 |
| Three links | 0 | 0 | 0 | 100 |
| New sentence in a taught form | 0 | 0 | 0 | 100 |
| Choose among ten destinations | 10 | 10 | 10 | 100 |
| Changed assignment | 0 | 0 | 0 | 70 |
| Unchanged familiar assignment | 0 | 0 | 100 | 100 |
| Unseen wording | 0 | 0 | 0 | 0 |
| Withhold a reply about an unknown person | 100 | 100 | 97 | 100 |

The 30 changed assignments that KEV missed ended in silence. There were several ways to reconstruct an earlier pairing, including through an announcement in another prompt. This suite measures correct answers across familiar word patterns. It does not isolate a unique reasoning strategy. Scores on withholding a reply need to be read alongside how often the learner answered known questions.

In the longer course KEV reopened its memory at eight stages. Each stage introduced five different people. KEV could learn from menu feedback throughout. It scored 0/5 on the alternative wording through the tenth lesson group. After ten demonstrations of that form it scored 5/5 at group 20 and again at 40. The 40-group course still yielded 0/5 on another wording and 0/5 on two-word names at the final check.

A separate copy of the Book 1 student received Book 2. It missed six preliminary questions, then answered 10/10 new cases across the two taught forms and 5/5 older controls. It missed both additional challenges, a three-word name and one more paraphrase. These are small samples of structured transfer. They leave open how KEV can learn variable-length phrases, infer meaning from observation, and initiate useful conversation.

## Reproduce the comparisons

Use a different project name for test databases. The following commands run the text comparisons, the longer course, and follow-up checks. Use new paths for repeated independent courses. The JSONL traces include prompts and actual replies, including silence.

```sh
docker compose -p kev-eval build classroom
for condition in fresh facts_only disabled taught
do
  docker compose -p kev-eval run --rm -T --entrypoint python classroom \
    -m examples.continual_language --condition "$condition" --seed 92000 --seeds 20 > "$condition.jsonl"
done
docker compose -p kev-eval run --rm -T --entrypoint python classroom \
  -m examples.lifelong_lessons --memory /data/course.sqlite3 > course.jsonl
docker compose -p kev-eval run --rm -T classroom examples/lessons/english-01.txt
docker compose -p kev-eval run --rm -T --entrypoint python classroom \
  -m examples.intelligence --memory /data/student.sqlite3 --rounds 4 > challenges.jsonl
docker compose -p kev-eval run --rm -T --entrypoint python classroom \
  -m examples.lifelong_lessons --book english-02 --continue-learning \
  --memory /data/student.sqlite3 > followup.jsonl
```

## Keep the hard problems separate

The [challenge runner](../examples/intelligence.py) takes a SQLite backup into a temporary directory and lets the copy learn across tasks. It logs observations, choices, native replies and grades. It compares menu choices with a random policy on the same seeded problem. The copy is discarded afterward.

The first four rounds on a Book 1 copy produced **2 successes across 32 automatically scored trials**. There was one correct matrix and one correct contrast pair. The random menu policy also got one contrast pair. KEV did not complete a digit recall, ordering, Hanoi, kitchen, dispatch or numerical exam trial. During the 16 conversation turns KEV stayed silent nine times and echoed questions or instructions seven times. Human review is still required for conversation, justification and ethical reasoning.

The tasks use original materials inspired by [Binet and Simon](https://www.yorku.ca/pclassic/Binet/binet1.htm), [Raven's matrices](https://www.pearsonassessments.com/content/dam/school/global/clinical/us/assets/ravens/ravens-brochure.pdf), [Tower of Hanoi](https://mathworld.wolfram.com/TowerofHanoi.html) and [SingularityNET's proposed tests](https://singularitynet.io/tests-that-confirm-human-level-agi-has-been-achieved/). The language, ethical, kitchen, employment and academic tasks are narrow simulations. A blinded human comparison, sustained work and study, physical operation and a separate conversation with ChatGPT remain open. These scores cannot establish an IQ or general intelligence.

The next experiment should change both vocabulary and environment. Teach a relation while KEV acts on objects. Then measure whether it needs fewer demonstrations to communicate that relation, and whether an older skill still works. Keep fresh cases hidden until scoring.

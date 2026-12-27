"""Teach through live observations. Keep prompts, labels and scoring out of KEV."""
import argparse
import asyncio
import json
from pathlib import Path
import sqlite3
import tempfile
import time

from pattern_lab.associations import Associations
from pattern_lab.live import LiveEngine
from pattern_lab.dialogue import DialogueMemory
from examples.replay_lessons import ROOT, read_book


def curriculum(seed):
    lessons = read_book(ROOT / 'lessons' / 'dispatch' / f'{seed}.txt')
    with (ROOT / 'exams' / 'dispatch-checks.jsonl').open(encoding='utf8') as checks:
        row = next(row for row in map(json.loads, checks) if row['seed'] == seed)
    boundary = row['facts']
    return ([x for x, in lessons[:boundary]], lessons[boundary:], row['probes'],
            row['changes'], row['followups'])


async def trial(seed, path, condition):
    events = []
    async def publish(event):
        events.append(event)

    async def observe(text, reset=True, actions=None):
        events.clear()
        await engine.submit(text=text, actions=actions, reset_context=reset, stream='session')
        await engine.queue.join()
        for event in events:
            if event['type'] == 'processing_error':
                raise RuntimeError(event['detail'])
        d = next(e for e in events if e['type'] == 'live_decision')
        out = next((e for e in events if e['type'] == 'output'), {})
        return dict(response=d['action'] if actions else out.get('text'),
                    source=d['strategy'], decision=d['decision'], id=d['decision_id'],
                    evidence=d.get('proposal') or (out.get('evidence') if out.get('source') == 'sequence_rule' else None))

    async def evaluate(questions):
        for category, prompt, answer, actions in questions:
            result = await observe(prompt, actions=actions)
            norm = DialogueMemory.normalize
            actual = result['response']
            passed = actual is None if answer is None else norm(actual or '') == norm(answer)
            rows.append(dict(category=category, prompt=prompt, answer=answer, actions=actions,
                             correct=passed, **result))
            if actions:
                await engine.feedback('session', result['id'], 1 if passed else -1,
                                      terminal=True, success=passed)

    facts, lessons, probes, changes, followups = curriculum(seed)
    rows = []
    start = time.monotonic()
    # Reopen from disk. A probe never receives a teacher answer. Each text and
    # each menu decision still goes through the normal online learning cycle.
    for phase in range(2):
        db = sqlite3.connect(path)
        engine = LiveEngine(db, Associations(db), publish, cooldown=0, allow_external=False,
                            sequence_rules=condition != 'disabled')
        await engine.start()
        try:
            if phase == 0:
                if condition != 'fresh':
                    for fact in facts:
                        await observe(fact)
                if condition not in ('fresh', 'facts_only'):
                    for prompt, response in lessons:
                        await observe(prompt)
                        await observe(response, reset=False)
            else:
                await evaluate(probes)
                for fact in changes:
                    await observe(fact)
                await evaluate(followups)
                status = engine.decisions.status()
                rules = engine.sequences.status() if engine.sequences else {}
        finally:
            await engine.stop()
            db.close()
    return dict(seed=seed, condition=condition, results=rows, decisions=status['decisions'], rules=rules,
                database_bytes=path.stat().st_size, elapsed=round(time.monotonic()-start, 3))


async def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seed', type=int, default=1000)
    p.add_argument('--seeds', type=int, default=1)
    p.add_argument('--condition', choices=['taught', 'fresh', 'facts_only', 'disabled'], default='taught')
    args = p.parse_args()
    seeds = range(args.seed, args.seed + args.seeds)
    if not seeds or not all((ROOT / 'lessons' / 'dispatch' / f'{s}.txt').exists() for s in seeds):
        p.error('Saved sets are 1000–1001 and 92000–92019')
    for seed in seeds:
        with tempfile.TemporaryDirectory() as tmp:
            result = await trial(seed, Path(tmp) / 'memory.sqlite3', args.condition)
            print(json.dumps(result, separators=(',', ':')), flush=True)


if __name__ == '__main__':
    asyncio.run(main())

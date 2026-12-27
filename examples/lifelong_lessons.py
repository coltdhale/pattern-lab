"""A continuing course through ordinary inputs, with new people at every check.

Run in a network-disabled lab container with a writable /data volume.
    python -m examples.lifelong_lessons --memory /data/student.sqlite3
"""
import argparse
import asyncio
import json
from pathlib import Path
import sqlite3

from pattern_lab.associations import Associations
from pattern_lab.dialogue import DialogueMemory
from pattern_lab.live import LiveEngine
from examples.replay_lessons import ROOT, read_book


def course(book):
    """Feed the book in order. Only the evaluator reads the separate checks."""
    lessons = read_book(book)
    completed = 0
    for line in (ROOT / 'exams' / f'{book.stem}-checks.jsonl').read_text(encoding='utf8').splitlines():
        row = json.loads(line)
        if row['kind'] == 'boundary':
            for block in lessons[completed:row['through']]:
                if len(block) == 1:
                    yield 'fact', block[0], None
                else:
                    query, response = block
                    yield 'teach', query, response
            completed = row['through']
            yield 'boundary', row['stage'], None
        else:
            yield row['kind'], row['prompt'], row['answer']


async def run(path, book):
    events = []

    async def publish(event):
        events.append(event)

    async def send(**kwargs):
        events.clear()
        await engine.submit(stream='session', **kwargs)
        await engine.queue.join()
        error = next((e for e in events if e['type'] == 'processing_error'), None)
        if error:
            raise RuntimeError(error['detail'])
        decision = next(e for e in events if e['type'] == 'live_decision')
        reply = next((e['text'] for e in events if e['type'] == 'output'), None)
        return decision, reply

    def open_student():
        db = sqlite3.connect(path)
        return LiveEngine(db, Associations(db), publish, cooldown=0, allow_external=False)

    engine = open_student()
    await engine.start()
    try:
        for kind, prompt, expected in course(book):
            if kind == 'boundary':
                await engine.stop()
                engine.db.close()
                engine = open_student()
                await engine.start()
                stage = prompt
                print(json.dumps(dict(stage=stage, book=book.name, rules=engine.sequences.status(),
                                      bytes_seen=engine.text_stream.bytes_seen,
                                      decisions=engine.decisions.status()['decisions'])), flush=True)
                continue
            if kind == 'select':
                symbols, menu = prompt
                decision, _ = await send(symbols=symbols, actions=menu, reset_context=True)
                result = decision['action']
            else:
                decision, result = await send(text=prompt, reset_context=True)
            if kind == 'fact':
                continue
            if kind == 'teach':
                await send(text=expected)
                continue
            correct = DialogueMemory.normalize(result or '') == DialogueMemory.normalize(expected)
            print(json.dumps(dict(stage=stage, task=kind, prompt=prompt, expected=expected,
                                  response=result, correct=correct, decision=decision['decision_id'],
                                  source=decision['strategy'])), flush=True)
            if kind == 'select':
                await engine.feedback('session', decision['decision_id'], 1 if correct else -1,
                                      terminal=True, success=correct)
    finally:
        await engine.stop()
        engine.db.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--book', choices=['english-01', 'english-02'], default='english-01')
    parser.add_argument('--memory', type=Path, required=True)
    parser.add_argument('--continue-learning', action='store_true')
    args = parser.parse_args()
    if args.memory.exists() and not args.continue_learning:
        parser.error('Use a new memory path or --continue-learning to add a course to an existing student.')
    asyncio.run(run(args.memory, ROOT / 'lessons' / (args.book + '.txt')))

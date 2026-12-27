"""Teach a saved text book through KEV's native, online decision loop.

Adjacent lines form an exchange. Blank lines separate contexts. A database
cursor commits with the learner so the same book can be resumed or extended.
"""
import argparse
import asyncio
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from pattern_lab.arena_checkpoint import EpisodeDB
from pattern_lab.associations import Associations
from pattern_lab.live import LiveEngine


ROOT = Path(__file__).parent
BOOK = ROOT / 'lessons' / 'english-01.txt'


def read_book(path):
    blocks = []
    current = []
    for line in path.read_text(encoding='utf-8-sig').splitlines() + ['']:
        if line.strip():
            current.append(line.strip())
        elif current:
            blocks.append(current)
            current = []
    return blocks


def prefix(blocks):
    return sha256(json.dumps(blocks, ensure_ascii=False).encode()).hexdigest()


async def replay(connection, book=BOOK, stream='session', limit=None):
    blocks = read_book(book)
    db = EpisodeDB(connection)
    db.execute("""CREATE TABLE IF NOT EXISTS lesson_progress (
        stream TEXT, book TEXT, completed INTEGER, digest TEXT, PRIMARY KEY(stream,book))""")
    events = []

    async def publish(event):
        events.append(event)

    engine = LiveEngine(db, Associations(db), publish, cooldown=0, allow_external=False,
                        background_credit=False)
    engine.defer_sensory_checkpoint = True
    await engine.start()
    observations = replies = 0
    try:
        with db.episode():
            cursor = db.execute('SELECT completed,digest FROM lesson_progress WHERE stream=? AND book=?',
                                (stream, book.name)).fetchone()
            cursor = tuple(cursor) if cursor else None
            start = cursor[0] if cursor else 0
            if cursor and (start > len(blocks) or prefix(blocks[:start]) != cursor[1]):
                raise ValueError('Previously learned passages changed. Use a new book name or memory.')
        end = min(len(blocks), start + limit) if limit is not None else len(blocks)
        for offset in range(start, end, 10):
            with db.episode():
                # Check the cursor inside the write transaction, including when
                # a second reader opened the same memory between checkpoints.
                row = db.execute('SELECT completed,digest FROM lesson_progress WHERE stream=? AND book=?',
                                 (stream, book.name)).fetchone()
                if (tuple(row) if row else None) != cursor:
                    raise RuntimeError('Book cursor changed during replay')
                completed = min(end, offset + 10)
                for block in blocks[offset:completed]:
                    for i, line in enumerate(block):
                        events.clear()
                        await engine.submit(text=line, stream=stream, reset_context=(i == 0))
                        await engine.queue.join()
                        error = next((e for e in events if e['type'] == 'processing_error'), None)
                        if error:
                            raise RuntimeError(error['detail'])
                        observations += 1
                        replies += sum(e['type'] == 'output' for e in events)
                engine.sensory.checkpoint()
                engine.text_stream.save(db)
                cursor = completed, prefix(blocks[:completed])
                db.execute('INSERT OR REPLACE INTO lesson_progress VALUES (?,?,?,?)',
                           (stream, book.name, *cursor))
        return dict(book=book.name, previous=start, completed=end, total=len(blocks), inputs=observations,
                    replies=replies, bytes_seen=engine.text_stream.bytes_seen, **engine.sequences.status())
    finally:
        await engine.stop()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('books', nargs='*', type=Path, default=[BOOK])
    parser.add_argument('--memory', type=Path, required=True)
    parser.add_argument('--stream', default='session')
    parser.add_argument('--blocks', type=int, help='maximum new passages for this invocation')
    args = parser.parse_args()
    if args.blocks is not None and args.blocks <= 0:
        parser.error('--blocks must be positive')
    with closing(sqlite3.connect(args.memory)) as db:
        for book in args.books:
            print(json.dumps(asyncio.run(replay(db, book, args.stream, args.blocks))))

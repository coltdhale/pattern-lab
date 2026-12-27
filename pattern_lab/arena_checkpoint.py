"""Commit one arena episode, its learning, and its export record together."""
from contextlib import contextmanager
import json


class EpisodeDB:
    """Give the arena ownership of the outer transaction on its private connection.

    Within an episode the engine still uses its normal context managers. None
    may publish a partial commit. Exceptions escape to the episode owner, which
    discards the engine on failure. Schema creation runs before the first episode.
    """

    def __init__(self, db):
        self.db = db
        self.active = False
        db.executescript("""
            CREATE TABLE IF NOT EXISTS arena_checkpoint (
                id INTEGER PRIMARY KEY CHECK(id=1), run TEXT, number INTEGER,
                rng TEXT, cursor INTEGER, bytes_seen INTEGER);
            CREATE TABLE IF NOT EXISTS arena_journal (
                number INTEGER PRIMARY KEY, line TEXT NOT NULL);
        """)

    def __getattr__(self, name):
        return getattr(self.db, name)

    def __enter__(self):
        return self

    def __exit__(self, *error):
        if not self.active:
            return self.db.__exit__(*error)
        if error[0]:
            self.failed = True

    def commit(self):
        if not self.active:
            self.db.commit()

    def executescript(self, sql):
        if self.active:
            raise RuntimeError('Cannot change arena schema during an episode')
        return self.db.executescript(sql)

    @contextmanager
    def episode(self):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.active, self.failed = True, False
            try:
                yield
                if self.failed:
                    raise RuntimeError('An arena update failed during the episode')
            finally:
                self.active = False

    def prepare(self, engine, job):
        row = self.db.execute("""SELECT number,rng,cursor,bytes_seen FROM arena_checkpoint
            WHERE id=1 AND run=?""", (job['id'],)).fetchone()
        if row is None:
            if job['completed']:
                raise RuntimeError('Missing learner checkpoint for this run')
            with self.db:
                # Only the latest job is resumable. Older JSONL archives stay intact.
                self.db.execute('DELETE FROM arena_journal')
                self.snapshot(engine, job['id'], 0)
            return
        number, rng, cursor, seen = row
        if number != job['completed']:
            raise RuntimeError('Arena progress does not match its learner checkpoint')
        version, state, gaussian = json.loads(rng)
        engine.decisions.rng.setstate((version, tuple(state), gaussian))
        engine.pathways.cursor = cursor
        engine.text_stream.bytes_seen = seen

    def snapshot(self, engine, run, number, line=None):
        engine.sensory.checkpoint()
        if line is not None:
            self.db.execute('INSERT INTO arena_journal VALUES (?,?)', (number, line))
        self.db.execute('INSERT OR REPLACE INTO arena_checkpoint VALUES (1,?,?,?,?,?)',
                        (run, number, json.dumps(engine.decisions.rng.getstate()),
                         engine.pathways.cursor, engine.text_stream.bytes_seen))
        self.db.execute('DELETE FROM live_events WHERE id < (SELECT max(id)-256 FROM live_events)')


def include(job, name, episode):
    group = next(g for g in job['challenges'] if g['name'] == name)
    group['episodes'] = (group['episodes'] + [episode])[-12:]
    group['wins'] += int(episode['success'])
    group['attempts'] += 1
    group['passed'] = len(group['episodes']) == 12 and sum(e['success'] for e in group['episodes']) >= 10
    job['completed'] += 1
    job['frame'] = dict(**episode, name=name, mode=group['mode'], reversed=group['reversed'],
                        number=job['completed'], done=True)


def recover(db, job, path):
    """Replace a stale or partially written export with committed episodes only."""
    store = EpisodeDB(db)
    row = store.execute('SELECT number FROM arena_checkpoint WHERE run=?', (job['id'],)).fetchone()
    if row is None and (job['completed'] or path.exists()):
        raise RuntimeError('No checkpoint for the saved arena trace')
    if not row:
        return
    if row[0] < job['completed']:
        raise RuntimeError('Run summary is ahead of the learner checkpoint')
    for group in job['challenges']:
        group.update(episodes=[], wins=0, attempts=0, passed=False)
    job['completed'] = 0
    job.pop('frame', None)
    temp = path.with_suffix('.recover')
    try:
        with temp.open('w', encoding='utf-8') as output:
            for number, line in store.execute('SELECT number,line FROM arena_journal ORDER BY number'):
                episode = json.loads(line)
                if number != job['completed'] + 1 or episode.pop('number') != number:
                    raise RuntimeError('Missing episode in learner checkpoint')
                include(job, episode.pop('challenge'), episode)
                print(line, file=output)
        if job['completed'] != row[0]:
            raise RuntimeError('Incomplete learner checkpoint')
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)

"""Online next-byte experiment with a separate model for each output bit."""
import json

from .hierarchy import Hierarchy

class TextStream:
    def __init__(self):
        self.models = [Hierarchy(limit=128, proposal_budget=32) for _ in range(8)]
        self.previous = {}
        self.bytes_seen = 0

    @classmethod
    def load(cls, db):
        db.execute('''CREATE TABLE IF NOT EXISTS text_models (
            id INTEGER PRIMARY KEY CHECK(id=1), bytes_seen INTEGER, models TEXT)''')
        stream = cls()
        row = db.execute('SELECT bytes_seen,models FROM text_models WHERE id=1').fetchone()
        if row:
            stream.bytes_seen = row[0]
            stream.models = [Hierarchy.restore(state) for state in json.loads(row[1])]
        return stream

    def save(self, db):
        """Persist the detectors and pending trials, leaving context at the boundary."""
        data = json.dumps([m.snapshot() for m in self.models], separators=(',', ':'))
        db.execute('INSERT OR REPLACE INTO text_models VALUES (1,?,?)', (self.bytes_seen, data))

    def observe(self, text, source):
        previous = self.previous.get(source)
        for value in text.encode('utf-8')[:512]:
            if previous is not None:
                symbols = [f'position:{i}={((previous >> i) & 1)}' for i in range(8)]
                for bit, model in enumerate(self.models):
                    model.learn(symbols, (value >> bit) & 1)
            previous = value
            self.bytes_seen += 1
        self.previous[source] = previous
        return {'bytes_seen': self.bytes_seen, 'patterns': sum(len(m.definitions) for m in self.models)}

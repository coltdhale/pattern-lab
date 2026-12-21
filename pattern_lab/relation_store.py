"""Atomic SQLite checkpoints for the experimental relation graph."""
from dataclasses import asdict
import json

from .relation_graph import Definition, RelationGraph
from .relations import Value


class GraphStore:
    def __init__(self, db):
        self.db = db
        self.db.execute('''CREATE TABLE IF NOT EXISTS relation_graph_v1
                        (name TEXT PRIMARY KEY, revision INTEGER NOT NULL, state TEXT NOT NULL)''')

    def save(self, name, graph, expected_revision):
        snapshot = dict(limit=graph.limit, pending_limit=graph.pending_limit,
                        receipt_limit=graph.receipt_limit,
                        definitions=[asdict(d) for d in graph.definitions.values()],
                        pending={k: dict(model=v[0], inputs=[(n, asdict(x)) for n, x in v[1]],
                                         result=asdict(v[2]), trace=[(n, asdict(x)) for n, x in v[3]])
                                 for k, v in graph.pending.items()},
                        resolved={k: [asdict(v[0]), v[1]] for k, v in graph.resolved.items()})
        encoded = json.dumps(snapshot, sort_keys=True, allow_nan=False)
        with self.db:
            row = self.db.execute('SELECT revision FROM relation_graph_v1 WHERE name=?', (name,)).fetchone()
            current = row[0] if row else 0
            if current != expected_revision:
                raise ValueError('stale graph revision')
            if row:
                self.db.execute('UPDATE relation_graph_v1 SET revision=?,state=? WHERE name=?',
                                (current+1, encoded, name))
            else:
                self.db.execute('INSERT INTO relation_graph_v1 VALUES (?,?,?)', (name, 1, encoded))
        return current + 1

    def load(self, name):
        row = self.db.execute('SELECT revision,state FROM relation_graph_v1 WHERE name=?', (name,)).fetchone()
        if not row:
            raise KeyError(name)
        state = json.loads(row[1])
        graph = RelationGraph(state['limit'], state['pending_limit'], state['receipt_limit'])
        for item in state['definitions']:
            graph.add(Definition(item['name'], item['op'], tuple(map(tuple, item['arguments']))))
        for key, item in state['pending'].items():
            graph.pending[key] = (item['model'], tuple((n, Value(**v)) for n, v in item['inputs']),
                                  Value(**item['result']), tuple((n, Value(**v)) for n, v in item['trace']))
        graph.resolved = {key: (Value(**item[0]), item[1]) for key, item in state['resolved'].items()}
        return row[0], graph

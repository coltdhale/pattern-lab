"""Induce reusable transformations between ordered observations.

Two different transitions suggest a rule. Later transitions test its prediction
before learning. A variable can be copied, reordered, or obtained by following
the same sequence of observed relations in both examples.
"""
from collections import deque
from dataclasses import dataclass
from itertools import islice, product
import json
import re


def split(text):
    # Retain the surface form and separators for rendering new sequences.
    if not isinstance(text, str):
        return list(text), [''] + [' '] * (len(text) - 1) + ['']
    parts = re.split(r'(\w+|[^\w\s])', text.strip())
    return parts[1::2], parts[::2]


def keys(tokens):
    return [t.casefold() for t in tokens]


@dataclass(frozen=True)
class Prediction:
    rule: int
    value: str | None
    observations: tuple
    hits: int
    misses: int

    @property
    def score(self):
        return self.hits / (self.hits + self.misses + 1)

    def evidence(self):
        return dict(rule=self.rule, observations=self.observations, hits=self.hits, misses=self.misses)


class SequenceRules:
    """Store observations by token and search only nearby, parallel paths."""

    def __init__(self, db, budget=16):
        self.db = db
        self.budget = budget
        db.executescript("""
            CREATE TABLE IF NOT EXISTS sequence_rows (
                id INTEGER PRIMARY KEY, stream TEXT, tokens TEXT);
            CREATE TABLE IF NOT EXISTS sequence_terms (
                stream TEXT, token TEXT, frame INTEGER, PRIMARY KEY(stream,token,frame));
            CREATE TABLE IF NOT EXISTS sequence_examples (
                stream TEXT, width INTEGER, prompt TEXT, reply TEXT, PRIMARY KEY(stream,prompt));
            CREATE INDEX IF NOT EXISTS example_lookup ON sequence_examples(stream,width);
            CREATE TABLE IF NOT EXISTS sequence_rules (
                id INTEGER PRIMARY KEY, stream TEXT, width INTEGER, pattern TEXT, recipe TEXT,
                hits INTEGER DEFAULT 0, misses INTEGER DEFAULT 0,
                UNIQUE(stream,pattern,recipe));
            CREATE INDEX IF NOT EXISTS rule_lookup ON sequence_rules(stream,width);
        """)

    def _neighbors(self, stream, token):
        """Index by position and surrounding constants. Latest matching row wins."""
        result = {}
        rows = self.db.execute("""SELECT r.id,r.tokens FROM sequence_terms t
            JOIN sequence_rows r ON r.id=t.frame
            WHERE t.stream=? AND t.token=? ORDER BY t.frame DESC LIMIT ?""",
                               (stream, token, self.budget*4))
        for ident, data in rows:
            values = json.loads(data)
            frame = keys(values)
            for i, word in enumerate(frame):
                if word != token:
                    continue
                for j, other in enumerate(frame):
                    if other == token:
                        continue
                    context = frame.copy()
                    context[i] = context[j] = None
                    result.setdefault((i, j, tuple(context)), (values[j], ident))
                    if len(result) >= self.budget**2:
                        return result
        return result

    def _paths(self, slots, required, neighbors):
        # Search two examples in lockstep. No vocabulary, known predicates, or
        # fixed path lengths. Each new binding can seed another hop.
        # Shortcuts through earlier replies need not work on new inputs.
        # Keep competing paths and let later predictions distinguish them.
        paths = {pair: [[i, []]] for pair, i in slots.items()}
        if required <= slots.keys():
            return paths
        pending = deque((pair, i, [], {pair}) for pair, i in slots.items())
        for _ in range(self.budget):
            if not pending:
                break
            pair, source, path, visited = pending.popleft()
            left, right = map(neighbors, pair)
            for edge in left:
                if edge not in right:
                    continue
                a, b = left[edge][0].casefold(), right[edge][0].casefold()
                dest = a, b
                if a == b or dest in visited or len(paths.get(dest, [])) >= self.budget:
                    continue
                route = path + [edge]
                paths.setdefault(dest, []).append([source, route])
                if len(pending) < self.budget:
                    pending.append((dest, source, route, visited | {dest}))
        return paths

    def _propose(self, before, after, old, reply, neighbors):
        target, gaps = split(after)
        other, other_gaps = split(reply)
        if gaps != other_gaps or not target or len(target) > 2*self.budget:
            return
        slots = {}
        pattern = []
        for i, pair in enumerate(zip(before, old)):
            a, b = pair
            pattern.append(a if a == b else slots.setdefault(pair, i))
        if not slots or not any(isinstance(term, str) and term.isalnum() for term in pattern):
            return
        # Demand at least one varying output. Constant successors are already
        # represented by ordinary transition memory.
        required = list(dict.fromkeys((a.casefold(), b.casefold()) for a, b in zip(target, other) if a != b))
        if not required:
            return
        paths = self._paths(slots, set(required), neighbors)
        alternatives = product(*(paths.get(k, []) for k in required))
        for bindings in islice(alternatives, self.budget):
            chosen = dict(zip(required, bindings))
            recipe = [a if a == b else chosen[a.casefold(), b.casefold()] for a, b in zip(target, other)]
            yield pattern, [gaps, recipe]

    @staticmethod
    def _apply(tokens, recipe, neighbors):
        gaps, pieces = recipe
        result = [gaps[0]]
        evidence = []
        for piece, gap in zip(pieces, gaps[1:]):
            if isinstance(piece, str):
                word = piece
            else:
                index, path = piece
                word = tokens[index]
                for i, j, context in path:
                    match = neighbors(word.casefold()).get((i, j, tuple(context)))
                    if match is None:
                        return None, tuple(evidence)
                    word, ident = match
                    evidence.append(ident)
            result.extend([word, gap])
        text = ''.join(result)
        return (text if len(text) <= 2000 else None), tuple(dict.fromkeys(evidence))

    def _cache(self, stream):
        seen = {}
        def neighbors(token):
            if token not in seen:
                seen[token] = self._neighbors(stream, token)
            return seen[token]
        return neighbors

    def predict(self, stream, text):
        tokens, _ = split(text)
        if not 1 < len(tokens) <= 2*self.budget:
            return []
        normalized = keys(tokens)
        predictions = []
        neighbors = self._cache(stream)
        rules = self.db.execute("""SELECT id,pattern,recipe,hits,misses FROM sequence_rules
            WHERE stream=? AND width=? ORDER BY hits-misses DESC,id DESC LIMIT ?""",
                                (stream, len(tokens), self.budget**2))
        for ident, frame, recipe, hits, misses in rules:
            if all(word == (normalized[t] if isinstance(t, int) else t)
                   for word, t in zip(normalized, json.loads(frame))):
                value, evidence = self._apply(tokens, json.loads(recipe), neighbors)
                predictions.append(Prediction(ident, value, evidence, hits, misses))
                if len(predictions) >= self.budget:
                    break
        return predictions

    def learn(self, stream, previous, response, predictions):
        """A repeated demonstration cannot confirm its own generalization."""
        before = keys(split(previous)[0])
        if not 1 < len(before) <= 2*self.budget or len(response) > 2000:
            return
        prompt = json.dumps(before)
        saved = self.db.execute('SELECT reply FROM sequence_examples WHERE stream=? AND prompt=?',
                                (stream, prompt)).fetchone()
        if saved and saved[0] == response:
            return
        for p in predictions:
            if p.value is not None:
                correct = p.value == response
                self.db.execute('UPDATE sequence_rules SET hits=hits+?,misses=misses+? WHERE id=?',
                                (correct, not correct, p.rule))
        neighbors = self._cache(stream)
        rows = self.db.execute("""SELECT prompt,reply FROM sequence_examples WHERE stream=? AND width=?
                               AND prompt<>? ORDER BY rowid DESC LIMIT ?""",
                               (stream, len(before), prompt, 2*self.budget))
        for old, reply in rows:
            for pattern, recipe in self._propose(before, response, json.loads(old), reply, neighbors):
                self.db.execute("""INSERT OR IGNORE INTO sequence_rules(stream,width,pattern,recipe)
                                   VALUES (?,?,?,?)""",
                                (stream, len(before), json.dumps(pattern), json.dumps(recipe)))
        self.db.execute('INSERT OR REPLACE INTO sequence_examples VALUES (?,?,?,?)',
                        (stream, len(before), prompt, response))

    def remember(self, stream, ident, text):
        tokens, _ = split(text)
        if 1 < len(tokens) <= 2*self.budget:
            self.db.execute('INSERT INTO sequence_rows VALUES (?,?,?)', (ident, stream, json.dumps(tokens)))
            self.db.executemany('INSERT INTO sequence_terms VALUES (?,?,?)',
                                ((stream, token, ident) for token in set(keys(tokens))))

    def status(self):
        n, confirmed = self.db.execute('SELECT count(*),sum(hits>misses) FROM sequence_rules').fetchone()
        return dict(rules=n, confirmed=confirmed or 0,
                    observations=self.db.execute('SELECT count(*) FROM sequence_rows').fetchone()[0])

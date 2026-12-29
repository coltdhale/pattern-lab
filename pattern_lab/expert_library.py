"""Persistent specialist definitions, versions and data-only teaching packets."""
import json
import math

from .expert_learning import new_model, predict
from .expert_storage import Archive, unpack
from .live_features import identity

FORMAT = 'kev-specialists/1'
PACKET_BYTES = 256 * 1024
MAX_PARTS = 64
HEADS = ('immediate', 'completion', 'continuation', 'inquiry')


def dump(value):
    return json.dumps(value, separators=(',', ':'), allow_nan=False, sort_keys=True)


def stable(term):
    # Local prototype, sequence, skill and database row numbers can refer to
    # different models on a second learner. Only explicit shared channels cross.
    return (term.startswith(('symbol/', 'word/', 'delta/', 'innovation/', 'goal/',
                             'effect/', 'relation/', 'prediction/', 'roles/', 'prior/',
                             'act/', 'decision/', 'observer/', 'output/', 'source/'))
            and not term.startswith('roles/sequence/'))


def number(value):
    return type(value) in (int, float) and -1 <= value <= 1 and math.isfinite(value)


def token(value, limit=256):
    return isinstance(value, str) and 0 < len(value) <= limit and value.isprintable()


class Library:
    def __init__(self, db):
        self.db = db
        self.can_expand = True
        db.executescript("""
            CREATE TABLE IF NOT EXISTS expert_keys (
                id INTEGER PRIMARY KEY, signature TEXT UNIQUE NOT NULL, head TEXT, action TEXT,
                terms TEXT, parents TEXT, anchor TEXT, depth INTEGER, enabled INTEGER DEFAULT 1,
                priority REAL DEFAULT 0, last INTEGER DEFAULT 0, visits INTEGER DEFAULT 0,
                source TEXT, portable INTEGER, started INTEGER);
            CREATE INDEX IF NOT EXISTS expert_recent ON expert_keys(last,id);
            CREATE INDEX IF NOT EXISTS expert_match
                ON expert_keys(head,action,anchor,enabled,priority DESC);
            CREATE INDEX IF NOT EXISTS expert_rotation
                ON expert_keys(head,action,anchor,enabled,last);
            CREATE TABLE IF NOT EXISTS expert_models (id INTEGER PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS expert_revisions (
                expert INTEGER, stage TEXT, decision INTEGER, score REAL, body TEXT,
                PRIMARY KEY(expert,stage));
            CREATE TABLE IF NOT EXISTS expert_examples (
                expert INTEGER, role TEXT, example TEXT, PRIMARY KEY(expert,role));
            CREATE TABLE IF NOT EXISTS expert_teachers (
                expert INTEGER, fingerprint TEXT, seed REAL, packet TEXT,
                PRIMARY KEY(expert,fingerprint));
            CREATE TABLE IF NOT EXISTS expert_confidence (
                expert INTEGER, scope TEXT, evidence TEXT, PRIMARY KEY(expert,scope));
            CREATE TABLE IF NOT EXISTS expert_observer (
                scope TEXT, head TEXT, evidence TEXT, PRIMARY KEY(scope,head));
            CREATE TABLE IF NOT EXISTS expert_cases (
                n INTEGER PRIMARY KEY, decision INTEGER, scope TEXT, head TEXT, action TEXT,
                terms TEXT, fired TEXT, actual REAL, base REAL, mixed REAL,
                changes TEXT, importance REAL, done INTEGER DEFAULT 0);
            CREATE INDEX IF NOT EXISTS expert_window ON expert_cases(scope,head,action,n DESC);
            CREATE INDEX IF NOT EXISTS expert_open ON expert_cases(done,importance DESC,n);
            CREATE TABLE IF NOT EXISTS expert_activity (
                id INTEGER PRIMARY KEY, decision INTEGER, expert INTEGER, event TEXT, detail TEXT);
        """)
        self.archive = Archive(db)

    @staticmethod
    def signature(head, action, terms):
        return identity([FORMAT, head, action, sorted(set(terms))])

    def lookup(self, key):
        return self.db.execute('SELECT id,depth,portable FROM expert_keys WHERE signature=?', (key,)).fetchone()

    def note(self, decision, ident, event, **detail):
        self.db.execute('INSERT INTO expert_activity(decision,expert,event,detail) VALUES (?,?,?,?)',
                        (decision, ident, event, dump(detail)))
        self.db.execute('DELETE FROM expert_activity WHERE id <= last_insert_rowid()-1024')

    def save_stage(self, ident, stage, decision, score, model):
        self.db.execute("""INSERT INTO expert_revisions VALUES (?,?,?,?,?)
            ON CONFLICT(expert,stage) DO UPDATE SET decision=excluded.decision,
            score=excluded.score,body=excluded.body WHERE excluded.score>expert_revisions.score""",
                        (ident, stage, decision, score, dump(model)))

    def model(self, ident):
        return unpack(self.db.execute("""SELECT coalesce(c.model,m.body) FROM expert_models m
            LEFT JOIN expert_cold c ON c.expert=m.id WHERE m.id=?""", (ident,)).fetchone()[0])

    def create(self, head, action, terms, parents, anchor, *, examples=(), start=0,
               source='discovery', seed=None):
        if not self.can_expand or len(terms) > MAX_PARTS or not terms:
            return None
        key = self.signature(head, action, terms)
        existing = self.lookup(key)
        if existing:
            return existing[0]
        depth = 1
        portable = all(stable(t) and token(t) for t in terms) and token(action, 512)
        if head=='signal':
            portable = token(action,512) and all(token(t) and (stable(t) or t.startswith('question/')) for t in terms)
        for parent in parents:
            record = self.lookup(parent)
            if not record:
                raise ValueError('Missing prerequisite')
            depth = max(depth, 1 + record[1])
            portable = portable and bool(record[2])
        ident = self.db.execute("""INSERT INTO expert_keys
            (signature,head,action,terms,parents,anchor,depth,source,portable,started)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (key, head, action, dump(sorted(terms)), dump(parents), anchor, depth,
             source, portable, start)).lastrowid
        model = new_model(seed)
        self.db.execute('INSERT INTO expert_models VALUES (?,?)', (ident, dump(model)))
        self.archive.touch(ident, start)
        self.save_stage(ident, 'start', start, 0., model)
        for i, sample in enumerate(examples):
            self.db.execute('INSERT INTO expert_examples VALUES (?,?,?)', (ident, f'case/{i}', dump(sample)))
        self.note(start, ident, 'created', origin=source, depth=depth)
        return ident

    def enable(self, ident, enabled):
        if type(enabled) is not bool or type(ident) is not int:
            raise ValueError('Supply an integer ID and a boolean switch')
        if not self.db.execute('UPDATE expert_keys SET enabled=? WHERE id=?', (enabled, ident)).rowcount:
            raise KeyError('Unknown specialist')
        self.note(0, ident, 'enabled' if enabled else 'offloaded')
        return dict(id=ident, enabled=enabled)

    def describe(self, ident):
        row = self.db.execute("""SELECT signature,head,action,terms,parents,depth,enabled,
            priority,last,visits,source,portable,started FROM expert_keys WHERE id=?""", (ident,)).fetchone()
        if row is None:
            raise KeyError('Unknown specialist')
        key, head, action, terms, parents, depth, enabled, priority, last, visits, source, portable, start = row
        stages = {stage: dict(decision=d, score=s, model=unpack(body)) for stage, d, s, body in
                  self.db.execute('SELECT stage,decision,score,body FROM expert_revisions WHERE expert=?', (ident,))}
        examples = [json.loads(e) for e, in self.db.execute(
            'SELECT example FROM expert_examples WHERE expert=? ORDER BY role', (ident,))]
        return dict(id=ident, key=key, head=head, action=action, terms=json.loads(terms),
                    parents=json.loads(parents), depth=depth, enabled=bool(enabled),
                    priority=priority, last=last, visits=visits, source=source, portable=bool(portable),
                    started=start, stages=stages, current=self.model(ident), examples=examples)

    def pack(self, ident=None, *, method='both', limit=16):
        """Parent-first, indivisible dependency closures. Keep local trust private."""
        if method not in ('skill', 'lesson', 'both') or type(limit) is not int or not 1 <= limit <= 128:
            raise ValueError('Invalid teaching request')
        roots = ([ident] if ident is not None else [row[0] for row in self.db.execute("""
            SELECT k.id FROM expert_keys k JOIN expert_revisions r ON k.id=r.expert
            WHERE k.enabled=1 AND k.portable=1 AND r.stage IN ('breakthrough','teachable')
            GROUP BY k.id ORDER BY k.priority DESC,max(r.score) DESC,k.visits DESC,k.id LIMIT ?""", (limit,))])
        packet = dict(format=FORMAT, method=method, records=[])
        included = set()
        for root in roots:
            group = {}
            stack = [root]
            while stack:
                candidate = self.describe(stack.pop())
                key = candidate['key']
                if key in included or key in group:
                    continue
                if not candidate['portable'] or not candidate['enabled']:
                    break
                if candidate['head'] == 'signal':
                    record = self.challenger.export(candidate, method)
                    if not record:
                        break
                    group[key] = (candidate['id'], record)
                    if len(group) + len(included) > 128:
                        break
                    stack.extend(self.lookup(parent)[0] for parent in candidate['parents'])
                    continue
                teachable = candidate['stages'].get('teachable', {}).get('model', candidate['current'])
                model = candidate['stages'].get('best', {}).get('model', teachable)
                if model['mean'] is None and not candidate['examples']:
                    break
                record = {k: candidate[k] for k in ('key', 'head', 'action', 'terms', 'parents')}
                if method != 'lesson':
                    if model['mean'] is None:
                        break
                    record['forecast'] = predict(model, 0.)
                if method != 'skill':
                    record['examples'] = candidate['examples']
                group[key] = (candidate['id'], record)
                if len(group) + len(included) > 128:
                    break
                stack.extend(self.lookup(parent)[0] for parent in candidate['parents'])
            else:
                additions = [r for _, r in sorted(group.values())]
                updated = dict(packet, records=packet['records'] + additions)
                if len(dump(updated).encode()) <= PACKET_BYTES:
                    packet = updated
                    included.update(group)
        return packet

    def attach(self, packet, origin='external'):
        """Receive a lesson or forecast through the sandbox data channel.

        The source's decisions, confidence, counters and learning policy are
        never imported. A demonstration can initialize a prior but cannot
        register as a local outcome. Repeated imports are idempotent.
        """
        if (not token(origin, 128) or not isinstance(packet, dict) or set(packet) != {'format', 'method', 'records'}
                or packet['format'] != FORMAT or packet['method'] not in ('skill', 'lesson', 'both')
                or not isinstance(packet['records'], list) or len(packet['records']) > 128
                or len(dump(packet).encode()) > PACKET_BYTES):
            raise ValueError('Invalid teaching packet')
        method = packet['method']
        expected = {'key', 'head', 'action', 'terms', 'parents'}
        if method != 'lesson':
            expected.add('forecast')
        if method != 'skill':
            expected.add('examples')
        ids, seen = [], {}
        for record in packet['records']:
            if isinstance(record, dict) and record.get('head') == 'signal':
                ident = self.challenger.import_question(record, method, expected, seen, origin)
                seen[record['key']] = set(record['terms'])
                ids.append(ident)
                continue
            if not isinstance(record, dict) or set(record) != expected:
                raise ValueError('Invalid specialist fields')
            terms, parents = record['terms'], record['parents']
            key, head, action = record['key'], record['head'], record['action']
            if (head not in HEADS or not token(action, 512) or not isinstance(terms, list)
                    or not 1 <= len(terms) <= MAX_PARTS or not all(token(t) and stable(t) for t in terms)
                    or terms != sorted(set(terms)) or key != self.signature(head, action, terms)
                    or not isinstance(parents, list) or len(parents) > MAX_PARTS + 2
                    or any(not isinstance(p, str) or p not in seen for p in parents)
                    or any(t.startswith('prior/') and t[6:] not in parents for t in terms)
                    or any('prior/' + p not in terms and not seen[p] < set(terms) for p in parents)):
                raise ValueError('Invalid or incompatible specialist structure')
            if key in seen:
                raise ValueError('Repeated specialist')
            seen[key] = set(terms)
            samples = record.get('examples', [])
            if not isinstance(samples, list) or len(samples) > 12:
                raise ValueError('Invalid lesson size')
            demonstrations = {}
            for s in samples:
                if (not isinstance(s, dict) or set(s) != {'decision','observed','outcome','before','after'}
                        or type(s['decision']) is not int or not 0 <= s['decision'] < 2**63
                        or not isinstance(s['observed'], list) or len(s['observed']) > len(terms)
                        or any(t not in terms for t in s['observed'])
                        or not all(number(s[k]) for k in ('outcome','before','after'))):
                    raise ValueError('Invalid teaching example')
                if set(s['observed']) == set(terms):
                    demonstrations[s['decision']] = s['outcome']
            seed = record.get('forecast')
            if method == 'lesson':
                seed = sum(demonstrations.values()) / len(demonstrations) if demonstrations else None
            elif not number(seed):
                raise ValueError('Invalid prediction')
            existing = self.lookup(key)
            ident = self.create(head, action, terms, parents, terms[0], source=method,
                                examples=samples, seed=seed)
            if ident is None:
                raise ValueError('Insufficient specialist capacity')
            fingerprint = identity(record)
            self.db.execute('INSERT OR IGNORE INTO specialist_sources VALUES (?,?,?)',
                            (ident, fingerprint, origin))
            inserted = self.db.execute('INSERT OR IGNORE INTO expert_teachers VALUES (?,?,?,?)',
                                       (ident, fingerprint, seed, dump(record))).rowcount
            if existing and inserted and seed is not None:
                # Pool distinct teachers only while untried. Never overwrite a
                # working local model, and never import another learner's trust.
                model = self.model(ident)
                if not model['count']:
                    self.archive.touch(ident, 0)
                    prior = self.db.execute('SELECT avg(seed) FROM expert_teachers WHERE expert=?',
                                            (ident,)).fetchone()[0]
                    self.db.execute('UPDATE expert_models SET body=? WHERE id=?', (dump(new_model(prior)), ident))
                self.note(0, ident, 'taught', method=method)
            ids.append(ident)
        return dict(received=len(ids), ids=ids)

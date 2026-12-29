"""Consolidate recorded choices without manufacturing feedback."""
from itertools import combinations
import json
import math


def example(case, terms):
    return dict(decision=case['decision'], observed=sorted(terms.intersection(case['features'])),
                outcome=case['actual'], before=case['base'], after=case['mixed'])


def lesson(rows, features):
    """Keep a chronological sample spanning acquisition, surprises and near misses."""
    required = set(features)
    positive = [r for r in rows if required <= r['features']]
    other = [r for r in rows if not required <= r['features']]
    selected = [positive[0], positive[-1],
                max(positive, key=lambda r: abs(r['residual'])),
                min(positive, key=lambda r: r['actual']),
                max(positive, key=lambda r: r['actual'])]
    if other:
        selected.append(max(other, key=lambda r: (len(required & r['features']),
                                                   abs(r['actual']-positive[0]['actual']))))
    by_id = {r['decision']: example(r, required) for r in selected}
    return [by_id[k] for k in sorted(by_id)]


def candidates(rows, centre, parents):
    """Intersect occurrence bitsets. Prefer the least structure explaining the error.

    A parent can be a previous specialist, a pathway expanded into its stable
    leaves, or an individual firing. Hold out all subsequent real experience
    for admission. A window has already seen the labels it proposes from.
    """
    bitsets = {}
    for index, row in enumerate(rows):
        for feature in row['features']:
            bitsets[feature] = bitsets.get(feature, 0) | (1 << index)
    everyone = (1 << len(rows)) - 1
    values = [r['residual'] for r in rows]
    cache = {}

    def mean(mask):
        if mask not in cache:
            bits, total = mask, 0.
            while bits:
                index = (bits & -bits).bit_length()-1
                total += values[index]
                bits &= bits - 1
            cache[mask] = total / mask.bit_count()
        return cache[mask]

    def signature(members):
        mask = everyone
        for k in members:
            mask &= bitsets.get(k, 0)
        return mask

    base = mean(everyone)
    # A single changed relation can be useful even if no pair beats it.
    letters = [(frozenset([f]), bitsets[f], None) for f in sorted(centre['features'])
               if 2 <= bitsets[f].bit_count() < len(rows)]
    # Limit one pass, rotating the candidate context on each idle turn.
    letters.sort(key=lambda v: abs(mean(v[1]) - base) * math.sqrt(v[1].bit_count()), reverse=True)
    letters = letters[:32]
    for key, terms in parents:
        mask = signature(terms)
        if 2 <= mask.bit_count() < len(rows):
            letters.append((frozenset(terms), mask, key))
    proposals = {}

    def add(features, mask, controls, dependencies):
        count = mask.bit_count()
        if count < 2 or count == len(rows) or len(features) > 64:
            return
        value = mean(mask)
        contrast = min(abs(value-m) for m in [base, *controls])
        if contrast < 1e-8:
            return
        # The jointly active set has to say something beyond each part alone.
        merit = contrast**2 * count * (1 - count/len(rows)) / math.sqrt(len(features))
        key = tuple(sorted(features))
        record = dict(features=key, score=merit, hits=count, parents=sorted(set(dependencies)))
        previous = proposals.get(key)
        if previous is None or (len(record['parents']), merit) > (len(previous['parents']), previous['score']):
            proposals[key] = record

    for terms, mask, parent in letters:
        if parent is None:
            add(terms, mask, [], [])
        elif len(terms) > 1:
            # Revisit earlier explanations in light of later counterexamples.
            # Remove one constraint at a time, letting the smaller candidate
            # compete prospectively before assigning it any influence.
            reduced = terms
            reference = mean(mask)
            uncertainty = math.sqrt(sum((v-reference)**2 for i,v in enumerate(values)
                                        if mask & (1 << i))) / mask.bit_count()
            while len(reduced) > 1:
                trials = []
                for term in sorted(reduced):
                    subset = reduced - {term}
                    hits = signature(subset)
                    if hits != everyone and abs(mean(hits)-reference) <= uncertainty:
                        trials.append((hits.bit_count(), term, hits))
                if not trials:
                    break
                _, removed, hits = max(trials)
                reduced = reduced - {removed}
                add(reduced, hits, [], [])
    for (a, left, u), (b, right, v) in combinations(letters, 2):
        joint = left & right
        if joint != left and joint != right and joint.bit_count() >= 2:
            add(a | b, joint, [mean(left), mean(right)], [p for p in (u, v) if p])
    return sorted(proposals.values(), key=lambda p: (-p['score'], len(p['features']), p['features']))


class Consolidation:
    def __init__(self, pool):
        self.pool = pool
        self.db = pool.db
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS replay_landmarks (
                scope TEXT, head TEXT, action TEXT, slot INTEGER, decision INTEGER,
                terms TEXT, actual REAL, base REAL, mixed REAL, importance REAL,
                PRIMARY KEY(scope,head,action,slot)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS replay_work (
                job TEXT PRIMARY KEY, passes INTEGER DEFAULT 0, cost REAL DEFAULT 0,
                proposed INTEGER DEFAULT 0, grades INTEGER DEFAULT 0, benefit REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS replay_origins (
                expert INTEGER PRIMARY KEY, job TEXT, graded INTEGER DEFAULT 0);
            CREATE INDEX IF NOT EXISTS replay_oldest ON expert_cases(done,n);
        """)
        if 'cost' not in {r[1] for r in self.db.execute('PRAGMA table_info(replay_origins)')}:
            self.db.execute('ALTER TABLE replay_origins ADD COLUMN cost REAL DEFAULT 1')
        # Store the endpoint independently of the short-lived decision log.
        for table in ('expert_cases','replay_landmarks'):
            if 'outcome_id' not in {r[1] for r in self.db.execute(f'PRAGMA table_info({table})')}:
                self.db.execute(f'ALTER TABLE {table} ADD COLUMN outcome_id INTEGER')
                if self.db.execute("SELECT 1 FROM sqlite_master WHERE name='live_returns'").fetchone():
                    self.db.execute(f'''UPDATE {table} SET outcome_id=(
                        SELECT endpoint FROM live_returns WHERE decision={table}.decision)
                        WHERE head='completion' ''')
        for job in ('signal','surprise','simplify','distant'):
            self.db.execute('INSERT OR IGNORE INTO replay_work(job) VALUES (?)', (job,))

    def remember(self, scope, head, action, decision, terms, actual, base, mixed, importance, outcome_id=None):
        # Keep separated examples of overestimation and underestimation
        # after their full traces rotate out. Never duplicate an event in
        # a discovery batch and never grade a proposal from this archive.
        slot = 2*((decision//256) % 8) + int(actual >= base)
        self.db.execute("""INSERT INTO replay_landmarks VALUES (?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(scope,head,action,slot) DO UPDATE SET decision=excluded.decision,
            terms=excluded.terms,actual=excluded.actual,base=excluded.base,
            mixed=excluded.mixed,importance=excluded.importance,outcome_id=excluded.outcome_id
            WHERE excluded.importance>importance OR excluded.decision-decision>=8192""",
            (scope,head,action,slot,decision,json.dumps(terms),actual,base,mixed,importance,outcome_id))

    def comparison(self, base, offers):
        """Freeze the ensemble with recently discovered direct votes omitted.

        Hold all other issued votes and their confidence fixed. Include
        untrusted discoveries in work even when they cannot yet improve a
        prediction. This is a forecast comparison, not a policy experiment.
        """
        if not offers:
            return None
        slots = ','.join('?' for _ in offers)
        origins = dict(self.db.execute(f"""SELECT expert,cost FROM replay_origins
            WHERE graded<32 AND expert IN ({slots})""", tuple(r['id'] for r in offers)))
        if not origins:
            return None
        keep = [r for r in offers if r['id'] not in origins]
        total = base + sum(r['confidence']*r['proposal'] for r in keep)
        cheap = total/(1+sum(r['confidence'] for r in keep))
        return dict(cheap=cheap, work=sum(origins.values())/32, omitted=sorted(origins))

    def grade(self, ident, gain, mass=1.):
        # A frequently used model must not monopolize the discovery budget.
        row = self.db.execute("""UPDATE replay_origins SET graded=graded+?
            WHERE expert=? AND graded<32 RETURNING job""", (mass,ident)).fetchone()
        if row:
            self.db.execute("""UPDATE replay_work SET grades=grades+1,
                benefit=benefit+? WHERE job=?""", (mass*max(-1.,min(1.,gain)),row[0]))

    def summary(self):
        return {j:dict(passes=p, work=c, proposals=n, outcomes=g, gain=v)
                for j,p,c,n,g,v in self.db.execute('SELECT * FROM replay_work')}

    def replay(self, budget):
        # Give every job a chance. A pass earns additional compute only
        # when the models it creates later avoid real prediction error.
        jobs = self.summary()
        if not self.db.execute('SELECT 1 FROM signal_cases WHERE reviewed=0 LIMIT 1').fetchone():
            jobs.pop('signal')
        if not self.db.execute('SELECT 1 FROM expert_cases WHERE done=0 LIMIT 1').fetchone():
            jobs = {j:v for j,v in jobs.items() if j=='signal'}
        def priority(job):
            v = jobs[job]
            return max(0.,v['gain'])/(1+v['work']) + 1/math.sqrt(1+v['passes'])
        for job in sorted(jobs,key=priority,reverse=True)[:min(3,budget)]:
            if job == 'signal':
                found = self.pool.challenger.propose()
                cost = self.pool.challenger.work
            else:
                self.work = 1
                found = self.step(job)
                cost = self.work
            self.db.execute("""UPDATE replay_work SET passes=passes+1,cost=cost+?,
                proposed=proposed+? WHERE job=?""", (cost,int(bool(found)),job))
            if found:
                # Include search passes that yielded no candidate when
                # estimating the average discovery cost per new specialist.
                cost_per_proposal = (jobs[job]['work']+cost)/(jobs[job]['proposals']+1)
                self.db.execute('INSERT OR IGNORE INTO replay_origins(expert,job,cost) VALUES (?,?,?)',
                                (found['id'],job,cost_per_proposal))
                return found

    def step(self, job='surprise'):
        # Oldest first periodically gives quiet contexts a turn. Recycling
        # experience is useful for discovery only, never a second rating.
        item = self.db.execute("""SELECT n,scope,head,action FROM expert_cases
            WHERE done=0 ORDER BY importance DESC,n LIMIT 1""").fetchone()
        if item is None:
            return None
        if job == 'distant' or item[0] % 4 == 0:
            item = self.db.execute("""SELECT n,scope,head,action FROM expert_cases
                WHERE done=0 ORDER BY n LIMIT 1""").fetchone()
        n, scope, head, action = item
        self.db.execute('UPDATE expert_cases SET done=1 WHERE n=?', (n,))
        records = self.db.execute("""SELECT n,decision,terms,fired,actual,base,mixed,outcome_id,importance
            FROM expert_cases WHERE scope=? AND head=? AND action=?
            ORDER BY n DESC LIMIT 128""", (scope, head, action))
        rows = [dict(n=i, decision=d, features=set(json.loads(features)), fired=json.loads(fired),
                     actual=y, base=b, mixed=m, residual=y-b, outcome_id=owner, importance=priority)
                for i, d, features, fired, y, b, m, owner, priority in records]
        if job == 'distant':
            known = {r['decision'] for r in rows}
            for d,terms,y,b,m,owner,priority in self.db.execute("""SELECT decision,terms,actual,base,mixed,outcome_id,importance
                    FROM replay_landmarks WHERE scope=? AND head=? AND action=? ORDER BY decision DESC""",
                    (scope, head, action)):
                if d not in known:
                    rows.append(dict(n=None,decision=d,features=set(json.loads(terms)),fired=[],
                                     actual=y,base=b,mixed=m,residual=y-b,outcome_id=owner,importance=priority))
                    known.add(d)
        self.work = 1 + len(rows)/32
        if head == 'completion':
            # Keep the focal decision and one informative example from each
            # other episode. Never discover a rule from repeated steps of a
            # single request. Omit legacy rows with no recoverable endpoint.
            episodes = {}
            for case in rows:
                owner = case['outcome_id']
                if owner is None:
                    continue
                prior = episodes.get(owner)
                if (not prior or case['n']==n or
                        prior['n']!=n and case['importance']>prior['importance']):
                    episodes[owner] = case
            rows = sorted(episodes.values(), key=lambda r:-r['decision'])
        centre = next((r for r in rows if r['n'] == n), None)
        if len(rows) < 3 or not centre or not centre['features']:
            return None
        # Existing local pathways are candidate reusable parts too.
        parents = []
        for key in centre['fired']:
            entry = self.db.execute('SELECT terms FROM expert_keys WHERE signature=?', (key,)).fetchone()
            if entry:
                terms = json.loads(entry[0])
                if centre['features'].issuperset(terms):
                    parents.append((key, terms))
        choices = candidates(rows, centre, parents)
        # A generalist that already solves a problem has little residual
        # error. Its learned distinctions may still teach an inexperienced KEV.
        if not choices or n % 2 == 0:
            effects = [dict(r, residual=r['actual']) for r in rows]
            choices = candidates(effects, centre, parents) + choices
            self.work *= 2
        if job == 'simplify':
            # A smaller candidate starts with no local ratings. It can
            # later replace a redundant parent on the active shortlist.
            choices.sort(key=lambda c:(not any(set(c['features']) < set(terms)
                                              for _,terms in parents),
                                       len(c['features']), -c['score']))
        for choice in choices:
            features = choice['features']
            key = self.pool.signature(head, action, features)
            if self.pool.lookup(key):
                continue
            dependencies = set(choice['parents'])
            dependencies.update(term[6:] for term in features if term.startswith('prior/'))
            anchor = min(features, key=lambda term: sum(term in r['features'] for r in rows))
            examples = lesson(rows, features)
            # Keep the lesson and the pre-learning baseline. The live model
            # starts empty and has to earn its own influence prospectively.
            matching = [r for r in rows if r['features'].issuperset(features)]
            origin = min(r['decision'] for r in matching)
            seed = sum(r['actual'] for r in matching) / len(matching)
            ident = self.pool.create(head, action, features, sorted(dependencies), anchor,
                                     examples=examples, start=origin, seed=seed)
            if ident is not None:
                return dict(id=ident, head=head, occurrences=choice['hits'],
                            parents=len(dependencies), inputs=len(features),
                            merit=choice['score'])
            break
        return None

"""Predict arbitrary future firings, including from a prior numeric prediction.

Central KEV records intentions before feedback. Challenger searches actual
transitions during quiet time. Discovery examples never count as forecasts.
"""
import json
import math

from .expert_library import dump, stable, token, number
from .live_features import identity


class Challenger:
    def __init__(self, pool):
        self.pool = pool
        self.work = 1
        self.db = pool.db
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS signal_priors (
                expert INTEGER, fingerprint TEXT, low REAL, high REAL,
                PRIMARY KEY(expert,fingerprint));
            CREATE TABLE IF NOT EXISTS signal_cases (
                id INTEGER PRIMARY KEY, action TEXT, lag INTEGER, cues TEXT,
                targets TEXT, decision INTEGER, reviewed INTEGER DEFAULT 0);
            CREATE INDEX IF NOT EXISTS signal_match ON signal_cases(action,lag,id DESC);
            CREATE TABLE IF NOT EXISTS signal_models (
                expert INTEGER PRIMARY KEY, action TEXT, cue TEXT, target TEXT, lag INTEGER,
                n INTEGER DEFAULT 0, x REAL DEFAULT 0, y REAL DEFAULT 0, xx REAL DEFAULT 0,
                xy REAL DEFAULT 0, bits REAL DEFAULT 0, recent REAL DEFAULT 0, last INTEGER DEFAULT 0,
                UNIQUE(action,cue,target,lag));
            CREATE INDEX IF NOT EXISTS signal_work ON signal_models(action,last);
        """)

    def export(self, candidate, method):
        row = self.db.execute("""SELECT cue,target,lag,n,x,y,xx,xy,bits,recent
            FROM signal_models WHERE expert=?""", (candidate['id'],)).fetchone()
        if not row:
            return
        cue,target,lag,n,x,y,xx,xy,bits,recent = row
        if not n or bits<=math.log2(1+n) or recent<=0 or not stable(target):
            return
        record = {k:candidate[k] for k in ('key','head','action','terms','parents')}
        record.update(target=target,lag=lag)
        slope = (xy-x*y/n)/(1+max(0.,xx-x*x/n))
        if method!='lesson':
            record['forecast'] = [max(0.,min(1.,(y+.5)/(1+n)+slope*(v-x/n))) for v in (0,1)]
        if method!='skill':
            record['examples'] = [[json.loads(c).get(cue,0.),int(target in json.loads(t))]
                for c,t in self.db.execute("""SELECT cues,targets FROM signal_cases
                    WHERE action=? AND lag=? ORDER BY id DESC LIMIT 12""",(candidate['action'],lag))
                if not cue.startswith('expert/') or cue in json.loads(c)]
            if not record['examples'] and method=='lesson':
                return
        return record

    def import_question(self, record, method, expected, seen, origin):
        if set(record)!=expected|{'target','lag'}:
            raise ValueError('Invalid question fields')
        target,lag,key,terms,parents,action = (record[k] for k in
            ('target','lag','key','terms','parents','action'))
        if (not token(target,180) or not stable(target) or type(lag)!=int or not 1<=lag<=65536
                or not token(action,512) or not isinstance(terms,list) or len(terms)!=2
                or not all(token(t) for t in terms) or not isinstance(parents,list)
                or key in seen or key!=self.pool.signature('signal',action,terms)):
            raise ValueError('Invalid question')
        cue = next((t for t in terms if stable(t)),None)
        if not cue or terms!=sorted([cue,'question/'+identity([target,lag])]):
            raise ValueError('Invalid signal cue')
        if cue.startswith('prior/'):
            parent = cue[6:]
            if parents!=[parent] or parent not in seen:
                raise ValueError('Missing signal dependency')
            cue = 'expert/'+str(self.pool.lookup(parent)[0])
        elif parents:
            raise ValueError('Unexpected signal dependency')
        examples = record.get('examples',[])
        if (not isinstance(examples,list) or len(examples)>12 or any(
                not isinstance(e,list) or len(e)!=2 or not number(e[0]) or e[0]<0
                or type(e[1])!=int or e[1] not in (0,1) for e in examples)):
            raise ValueError('Invalid signal examples')
        predictions = record.get('forecast')
        if method=='lesson' and examples:
            predictions = [(.5+sum(y*(1-abs(x-v)) for x,y in examples)) /
                           (1+sum(1-abs(x-v) for x,y in examples)) for v in (0,1)]
        if (not isinstance(predictions,list) or len(predictions)!=2 or
                any(not number(v) or v<0 for v in predictions)):
            raise ValueError('Invalid signal prior')
        ident = self.pool.create('signal',action,terms,parents,cue,source=method)
        if not ident:
            raise ValueError('Insufficient specialist capacity')
        self.db.execute("""INSERT OR IGNORE INTO signal_models(expert,action,cue,target,lag)
            VALUES (?,?,?,?,?)""",(ident,action,cue,target,lag))
        row = self.db.execute('SELECT expert FROM signal_models WHERE action=? AND cue=? AND target=? AND lag=?',
                              (action,cue,target,lag)).fetchone()
        if not row or row[0] != ident:
            raise ValueError('Conflicting signal dependency')
        fingerprint = identity(record)
        self.db.execute('INSERT OR IGNORE INTO signal_priors VALUES (?,?,?,?)',
                        (ident,fingerprint,*predictions))
        self.db.execute('INSERT OR IGNORE INTO specialist_sources VALUES (?,?,?)',
                        (ident,fingerprint,origin))
        return ident

    def observe(self, working, previous, scope):
        # Only observed firings are targets. Inferences can be cues, never
        # observations. The engine clears previous on reset or stream change.
        observed = dict.fromkeys([f.name for f in working.get('observed', working['selected'])
                                  if len(f.name)<=180 and not f.name.startswith('expert/')] +
                                 [k for k in working['nodes'] if k.startswith('delta/')], 1.)
        # The complete observed effect is available here even when only
        # one of its slots wins a place in the limited attention sample.
        if previous and previous.get('scope')==scope:
            observed.update(dict.fromkeys(previous.get('effects', ()),1.))
        history = (previous or {}).get('signals', []) if (previous or {}).get('scope') == scope else []
        span = max(1, working['resources']['memory'])
        history = history[-span:]
        cues = dict(observed)
        if not history:
            return history, cues
        for age, old in enumerate(reversed(history), 1):
            for forecast in old['forecasts']:
                if forecast['lag'] == age:
                    self._score(forecast, int(forecast['target'] in observed))
        for f in history[-1]['forecasts']:
            if f['used'] and self._enabled(f['id']):
                cues['expert/'+str(f['id'])] = f['p']
        if self.pool.can_expand:
            # Allocate more evidence to short horizons and keep sampling
            # longer ones as working memory expands. No preset task duration.
            decision = history[-1]['decision']
            draw = int(identity(['delay', decision])[:12],16)/16**12
            lag = min(len(history), int(1/max(draw, 1/len(history))))
            old = history[-lag]
            self.db.execute("""INSERT INTO signal_cases(action,lag,cues,targets,decision)
                VALUES(?,?,?,?,?)""", (old['action'], lag, dump(old['cues']),dump(list(observed)),decision))
            self.db.execute('DELETE FROM signal_cases WHERE id<=last_insert_rowid()-2048')
        return history, cues

    def _enabled(self, ident):
        return bool(self.db.execute('SELECT 1 FROM expert_keys WHERE id=? AND enabled=1',
                                    (ident,)).fetchone())

    def _score(self, issued, y):
        # Score the original, pre-observation estimate against the same
        # action without this cue. Recompute neither after a late observation.
        p, base, x = issued['p'], issued['base'], issued['x']
        bits = math.log2(p/base if y else (1-p)/(1-base))
        ident = issued['id']
        row = self.db.execute("""UPDATE signal_models SET n=n+1,x=x+?,y=y+?,
            xx=xx+?,xy=xy+?,bits=bits+?,recent=recent+?-(recent/sqrt(n+1))
            WHERE expert=? RETURNING n,bits,recent,x,y,xx,xy""", (x,y,x*x,x*y,bits,bits,ident)).fetchone()
        if row is None:
            return
        n, total, recent, sx, sy, sxx, sxy = row
        if issued.get('sources'):
            self.pool.sources.learn(issued,issued['scope'],y)
        self.pool.effort.calibrate('signal',p,y)
        self.pool.archive.touch(ident,self.pool.latest)
        self.pool.consolidation.grade(ident,bits)
        model = dict(count=n,bits=total,recent=recent,x=sx,y=sy,xx=sxx,xy=sxy)
        self.pool.save_stage(ident,'latest',self.pool.latest,n,model)
        if total>math.log2(n+1) and recent>0:
            if not self.db.execute("""SELECT 1 FROM expert_revisions
                    WHERE expert=? AND stage='breakthrough'""",(ident,)).fetchone():
                self.pool.save_stage(ident,'breakthrough',self.pool.latest,total,model)
                self.pool.note(self.pool.latest,ident,'breakthrough',bits=total)
            self.pool.save_stage(ident,'teachable',self.pool.latest,total,model)
            self.pool.save_stage(ident,'best',self.pool.latest,total,model)
        elif issued.get('used'):
            self.pool.note(self.pool.latest,ident,'lost_advantage',bits=total)
        self.db.execute("""UPDATE expert_models SET body=json_set(body,'$.count',?) WHERE id=?""",
                        (n,ident))
        self.db.execute('UPDATE expert_keys SET priority=? WHERE id=?',
                        (max(0.,min(total,recent))/math.sqrt(n),ident))

    def issue(self, frame, action, history, cues, budget, scope=None):
        # Only the selected action can issue a real forecast. Recent gain
        # and a rotating cold slot let offloaded definitions return.
        width = max(2, math.isqrt(budget))
        rows = {}
        parents = [cue for cue in cues if cue.startswith('expert/')]
        available = ' OR s.cue IN (' + ','.join('?' for _ in parents) + ')' if parents else ''
        for order in ('k.priority DESC,s.last', 's.last'):
            query = """SELECT s.expert,s.cue,s.target,s.lag,s.n,s.x,s.y,s.xx,s.xy,s.bits,s.recent,k.signature
                 FROM signal_models s JOIN expert_keys k ON k.id=s.expert
                 WHERE s.action=? AND k.enabled=1 AND s.lag<=?
                   AND (s.cue NOT LIKE 'expert/%'""" + available + ') ORDER BY ' + order + ',s.expert LIMIT ?'
            for r in self.db.execute(query,(action,budget,*parents,width)):
                rows[r[0]] = r
        forecasts = []
        for ident,cue,target,lag,n,x,y,xx,xy,bits,recent,key in rows.values():
            signal = cues.get(cue, 0.)
            base = (y+.5)/(n+1)
            # A tiny linear predictor on a binary or continuous parent.
            # One unit of regularization also covers a constant input.
            slope = (xy-x*y/max(1,n)) / (1+max(0.,xx-x*x/max(1,n)))
            estimate = base + slope*(signal-x/max(1,n))
            low = .5/(n+2)
            local = min(1-low, max(low,estimate))
            # A teacher provides a conditional probability, never an outcome.
            # Keep the exact predictions until their lagged answer arrives.
            p, sources, disagreement = self.pool.sources.advise(
                ident, scope or '', local, signal=signal)
            p = min(1-low, max(low,p))
            self.pool.archive.touch(ident,frame['decision'])
            self.pool.archive.charge(ident,1+len(sources),int(cue.startswith('expert/')),False)
            used = bits > math.log2(1+n) and recent > 0
            forecasts.append(dict(id=ident, key=key, target=target, lag=lag, p=p, base=base,
                                  local=local, sources=sources, scope=scope or '',
                                  disagreement=disagreement, x=signal, used=used,
                                  uncertainty=min(1.,1/math.sqrt(1+n)+disagreement),
                                  parent=int(cue[7:]) if cue.startswith('expert/') else None))
            self.db.execute('UPDATE signal_models SET last=? WHERE expert=?',(frame['decision'],ident))
            self.db.execute('UPDATE expert_keys SET last=?,visits=visits+1 WHERE id=?',
                            (frame['decision'],ident))
        history = [*history,dict(decision=frame['decision'], action=action, cues=cues, forecasts=forecasts)]
        return history[-budget:],forecasts

    def propose(self):
        self.work = 1
        row = self.db.execute("""SELECT id,action,lag,decision,cues,targets FROM signal_cases
            WHERE reviewed=0 ORDER BY id LIMIT 1""").fetchone()
        if not row:
            return
        ident,action,lag,decision,raw_cues,raw_targets = row
        self.db.execute('UPDATE signal_cases SET reviewed=1 WHERE id=?',(ident,))
        examples = [(json.loads(c),set(json.loads(t))) for c,t in self.db.execute(
            'SELECT cues,targets FROM signal_cases WHERE action=? AND lag=? ORDER BY id DESC LIMIT 128',
            (action,lag))]
        if len(examples)<4:
            return
        # The same residual search works for any source channel. A learned
        # parent's fractional output is preserved all the way into the child.
        latest,targets = json.loads(raw_cues),json.loads(raw_targets)
        self.work += len(examples)*len(latest)*len(targets)/1024
        candidates = []
        for cue in latest:
            parent = cue.startswith('expert/')
            samples = [(c.get(cue,0.),t) for c,t in examples if not parent or cue in c]
            n = len(samples)
            if n < 4:
                continue
            mean = sum(x for x,t in samples)/n
            energy = sum((x-mean)**2 for x,t in samples)
            if energy < 1e-8 or not parent and min(mean,1-mean)*n < 1.99:
                continue
            for target in targets:
                if cue == target:
                    continue
                hits = [x-mean for x,t in samples if target in t]
                if 2 <= len(hits) <= n-2:
                    gain = sum(hits)**2/(energy+1)
                    # One extra coefficient must account for enough variance
                    # to justify testing a new model. Selection is retrospective,
                    # so it never grants the model initial credit.
                    variance = len(hits)*(n-len(hits))/n
                    savings = n*math.log2((variance+1)/(variance-gain+1)) - math.log2(n)
                    if savings > 0:
                        candidates.append((-savings,cue,target))
        for _,cue,target in sorted(candidates):
            if self.db.execute("""SELECT 1 FROM signal_models
                WHERE action=? AND cue=? AND target=? AND lag=?""",(action,cue,target,lag)).fetchone():
                continue
            parents = []
            if cue.startswith('expert/'):
                parent = self.db.execute('SELECT signature FROM expert_keys WHERE id=? AND enabled=1',
                                         (int(cue[7:]),)).fetchone()
                if not parent:
                    continue
                parents.append(parent[0])
            # Keep target identifiers local. They are a question, not a
            # requirement that the target has already appeared in the input.
            terms = ['prior/'+parents[0] if parents else cue,'question/'+identity([target,lag])]
            i = self.pool.create('signal',action,terms,parents,cue,start=decision)
            if i is not None:
                if not stable(target) or not token(target,180):
                    self.db.execute('UPDATE expert_keys SET portable=0 WHERE id=?',(i,))
                self.db.execute("""INSERT INTO signal_models(expert,action,cue,target,lag)
                    VALUES(?,?,?,?,?)""",(i,action,cue,target,lag))
                return dict(id=i, head='signal', parents=len(parents), inputs=1, lag=lag)
            return

    def summary(self):
        count, rated, useful, nested = self.db.execute("""SELECT count(*),
            count(*) FILTER(WHERE n>0),count(*) FILTER(WHERE k.enabled AND recent>0 AND bits>log2(1+n)),
            count(*) FILTER(WHERE cue LIKE 'expert/%') FROM signal_models s
            JOIN expert_keys k ON k.id=s.expert""").fetchone()
        return dict(total=count, rated=rated, useful=useful, nested=nested)

"""Sparse, reversible experts over KEV's own firings and prior decisions."""
import json
import math

from .expert_discovery import Consolidation
from .expert_learning import (allocation, combine, new_evidence, observer, offer,
                              priority, regulate, score, update)
from .expert_library import Library, dump, HEADS
from .expert_effort import Effort
from .beliefs import Beliefs
from .expert_sources import Sources
from .expert_associations import Associations
from .expert_returns import ReturnWindows
from .decision_observer import DecisionObserver
from .inquiry_policy import InquiryPolicy
from .signal_questions import Challenger
from . import expert_composition as composition
from .expert_storage import unpack


MODES = ('off', 'shadow', 'active')


def build_pool(db, memory, mode):
    if mode not in MODES:
        raise ValueError('Expected off, shadow or active specialist routing')
    return None if mode == 'off' else ExpertPool(db, memory, mode)


class ExpertPool(Library):
    def __init__(self, db, memory, mode):
        super().__init__(db)
        self.memory = memory
        self.mode = mode
        self.consolidation = Consolidation(self)
        self.effort = Effort(db)
        self.beliefs = Beliefs(db, self.effort)
        self.sources = Sources(db)
        self.associations = Associations(db)
        self.returns = ReturnWindows(db, self.effort)
        self.observer = DecisionObserver(db)
        self.inquiries = InquiryPolicy(db)
        self.challenger = Challenger(self)
        self.latest = 0
        self.replay_budget = 1

    def begin(self, item, working, previous):
        # Expand local pathway IDs into canonical leaves. This also allows an
        # expert learned on a different copy to recognize the same relation.
        selected = [f.name for f in working['selected']]
        nodes = list(dict.fromkeys(selected + list(working['nodes'])))
        terms = json.loads(self.memory.shape(nodes))
        self.latest = item['id']
        recent = (previous or {}).get('specialists', [])
        numeric = dict((previous or {}).get('numeric_outputs', {}))
        signals = (previous or {}).get('signals')
        if signals:
            for f in signals[-1]['forecasts']:
                if f['used']:
                    numeric[f['key']] = dict(id=f['id'], decision=signals[-1]['decision'],
                                             value=2*f['p']-1, delay=f['lag'],
                                             uncertainty=f.get('uncertainty', 1.))
        if numeric or recent:
            keys = list(dict.fromkeys([*numeric, *recent]))
            enabled = {key for key, in self.db.execute("""SELECT signature FROM expert_keys
                WHERE enabled AND signature IN (""" + ','.join('?' for _ in keys) + ')', keys)}
            recent = [key for key in recent if key in enabled]
            numeric = {key:r for key,r in numeric.items() if key in enabled}
        old_state = (previous or {}).get('belief', {}).get('state')
        prior = sorted(self.beliefs.signals(old_state)) if old_state else None
        limit = max(2, math.isqrt(working['resources']['memory']))
        cross_modal = self.associations.experience(working, previous, prior, limit)
        features = list(dict.fromkeys(['prior/' + key for key in recent] +
                                      [k for k in selected if k in terms] + cross_modal + terms))
        return dict(decision=item['id'], numeric=numeric,
                    terms=[k for k in features if len(k) <= 256][:96],
                    budget=working['resources']['memory'], observer={}, associated=cross_modal)

    def observation(self, scope, head):
        row = self.db.execute('SELECT evidence FROM expert_observer WHERE scope=? AND head=?',
                              (scope, head)).fetchone()
        return json.loads(row[0]) if row else observer()

    def _shortlist(self, head, action, features, plan):
        if not features:
            return []
        marks = ','.join('?' for _ in features)
        # No permanent Python model cache. Indexed headers nominate candidates
        # and only the selected few have their parameter records materialized.
        sql = f"""SELECT id,signature,terms,parents,priority,last,visits
            FROM expert_keys WHERE head=? AND action=? AND enabled=1 AND anchor IN ({marks})"""
        args = (head, action, *features, 12*plan['width'])
        eligible = set(features)
        matches = {}
        for order in ('priority DESC,id', 'last,id'):
            for row in self.db.execute(sql + ' ORDER BY ' + order + ' LIMIT ?', args):
                if row[0] not in matches and eligible.issuperset(json.loads(row[2])):
                    matches[row[0]] = row
        # Give dormant definitions a path back even after a long absence.
        popular = sorted(matches.values(), key=lambda r: (-r[4], r[0]))
        keep = popular[:plan['width']-plan['explore']]
        used = {r[0] for r in keep}
        rest = sorted((r for r in popular if r[0] not in used), key=lambda r: (r[5], r[0]))
        return keep + rest[:plan['width'] - len(keep)]

    def advise(self, frame, scope, head, action, base, controls=None, *, imagined=False):
        if head not in frame['observer']:
            plan = allocation(self.observation(scope, head), frame['budget'])
            if 'allocation' in frame:
                limit = frame['allocation']['budget']['experts']
                plan['width'] = max(2, min(plan['width'], limit))
                plan['explore'] = min(plan['explore'], plan['width']-1)
            frame['observer'][head] = plan
        plan = frame['observer'][head]
        choices = self._shortlist(head, action, frame['terms'], plan)
        offers = []
        parents = {}
        current = {}
        # Evaluate a bounded dependency closure in creation order. A helper
        # parent is a computation, not a second independent ensemble vote.
        nominated = {r[1] for r in choices}
        closure = {r[1]:r for r in choices}
        for row in choices:
            for sig in json.loads(row[3]):
                if len(closure) >= 2*plan['width']:
                    break
                if sig in closure or sig in frame.get('numeric', {}):
                    continue
                extra = self.db.execute("""SELECT id,signature,terms,parents,priority,last,visits
                    FROM expert_keys WHERE signature=? AND head=? AND action=? AND enabled""",
                    (sig,head,action)).fetchone()
                if extra and set(json.loads(extra[2])).issubset(frame['terms']):
                    closure[sig] = extra
        for ident, key, terms, dependencies, _, last, visits in sorted(closure.values()):
            row = self.db.execute('SELECT evidence FROM expert_confidence WHERE expert=? AND scope=?',
                                  (ident, scope)).fetchone()
            evidence = unpack(row[0]) if row else new_evidence()
            features = json.loads(terms)
            simpler = {}
            if controls and len(features) > 1:
                simpler = {t:controls[t] for t in features if t in controls}
            result = offer(ident, key, self.model(ident), evidence, base, simpler)
            result['issued_at'] = frame.get('decision', 0)
            parents[key] = json.loads(dependencies)
            inputs = []
            for sig in parents[key]:
                values = frame.get('numeric', {}) if 'prior/'+sig in features else current
                if sig in values:
                    inputs.append(values[sig])
            composition.propose(result, evidence, inputs[:4])
            local = result['forecast']
            value, sources, disagreement = self.sources.advise(ident, scope, local)
            result.update(local=local, sources=sources, disagreement=disagreement, forecast=value,
                          proposal=base + result['weight'] * (value-base))
            current[key] = composition.output(result, result['issued_at'])
            if key in nominated:
                offers.append(result)
            if not imagined:
                self.archive.touch(ident, frame['decision'])
                self.archive.charge(ident, len(features)+len(inputs)+len(sources)+1,
                                    min(4,len(inputs)), bool(result.get('composition', {}).get('used')))
                self.db.execute('UPDATE expert_keys SET last=?,visits=visits+1 WHERE id=?',
                                (frame['decision'], ident))
        forecasts = {r['key']: r['proposal'] for r in offers}
        for r in offers:
            r['controls'].update({k:forecasts[k] for k in parents[r['key']] if k in forecasts})
        # Shared evidence is one opinion. Divide the available influence
        # among correlated explanations instead of counting votes twice.
        for r in offers:
            overlap = sum(other['key'] in parents[r['key']] or r['key'] in parents[other['key']]
                          for other in offers if other is not r)
            r['confidence'] /= (1 + overlap)
        self.sources.overlap(offers)
        value = combine(base, offers)
        competing = [base] + [r['forecast'] for r in offers]
        disagreement = max([max(competing)-min(competing)] + [r['disagreement'] for r in offers])
        prediction = dict(base=base, value=value, offers=offers, allocation=plan, disagreement=disagreement)
        if not imagined:
            prediction['replay'] = self.consolidation.comparison(base,offers)
        return prediction

    def choose(self, frame, predictions):
        return dict(decision=frame['decision'], terms=frame['terms'], mode=self.mode,
                    effort=frame.get('allocation'), **predictions)

    @staticmethod
    def public(trace):
        return dict(mode=trace['mode'], forecasts={
            head: dict(baseline=prediction['base'], combined=prediction['value'],
                       disagreement=prediction['disagreement'],
                       allocation=prediction['allocation'],
                       specialists=[dict(id=r['id'], forecast=r['forecast'], weight=r['weight'],
                                         influence=r['share'], evaluations=r['trials'])
                                    for r in prediction['offers']])
            for head, prediction in trace.items() if head in HEADS})

    @staticmethod
    def outputs(trace):
        return {r['key']:composition.output(r, trace['decision'], delay=1)
                for head in HEADS for r in trace.get(head, {}).get('offers', ())
                if r.get('mass',r['trials']) >= 2}

    @staticmethod
    def fired(trace):
        # Record identities of actual activations, including unanswered probes.
        return list(dict.fromkeys(r['key'] for head in HEADS
                                  for r in trace.get(head, {}).get('offers', ())))

    def settle(self, trace, scope, head, action, actual, *, mass=1., outcome_id=None):
        if not trace or head not in trace or mass<=0:
            return
        issued = trace[head]
        base, mixed = issued['base'], issued['value']
        decision = trace['decision']
        changes = []
        self.sources.overlap(issued['offers'], learn=True)
        for r in issued['offers']:
            ident = r['id']
            item = self.db.execute('SELECT terms,depth FROM expert_keys WHERE id=? AND signature=?',
                                   (ident, r['key'])).fetchone()
            if not item:
                continue
            row = self.db.execute('SELECT evidence FROM expert_confidence WHERE expert=? AND scope=?',
                                  (ident, scope)).fetchone()
            evidence = unpack(row[0]) if row else new_evidence()
            self.archive.touch(ident, max(self.latest,decision))
            old = evidence['gain']
            model = self.model(ident)
            if r.get('sources'):
                self.sources.learn(r, scope, actual, mass)
            gain, marginal = score(evidence, r, base, mixed, actual, mass)
            self.consolidation.grade(ident, marginal if r['share'] else gain, mass)
            composition.learn(evidence, r, actual, mass)
            update(model, r, actual, mass)
            changes.append(dict(id=ident, change=model['change'], gain=gain, marginal=marginal))
            self.db.execute('UPDATE expert_models SET body=? WHERE id=?', (dump(model), ident))
            self.save_stage(ident, 'latest', decision, model['count'], model)
            # A demonstrable capability can be useful to a novice even
            # when central KEV already makes an equally accurate prediction.
            if evidence['mass'] >= 2 and evidence['teaching'] > 0:
                self.save_stage(ident, 'teachable', decision, evidence['teaching'], model)
            self.db.execute('INSERT OR REPLACE INTO expert_confidence VALUES (?,?,?)',
                            (ident, scope, dump(evidence)))
            features = json.loads(item[0])
            merit = priority(evidence, len(features) + item[1])
            self.db.execute('UPDATE expert_keys SET priority=? WHERE id=?', (merit, ident))
            if merit > 0 and evidence['mass'] >= 2:
                if not self.db.execute("""SELECT 1 FROM expert_revisions
                        WHERE expert=? AND stage='breakthrough'""", (ident,)).fetchone():
                    self.save_stage(ident, 'breakthrough', decision, merit, model)
                    self.note(decision, ident, 'breakthrough', merit=merit)
                self.save_stage(ident, 'best', decision, merit, model)
            if old > 0 >= evidence['gain']:
                self.note(decision, ident, 'lost_advantage', gain=evidence['gain'])
            example = dict(decision=decision, observed=features, outcome=actual, before=base, after=mixed)
            role = 'improved' if gain > 0 else 'missed' if gain < 0 else 'neutral'
            self.db.execute('INSERT OR REPLACE INTO expert_examples VALUES (?,?,?)',
                            (ident, role, dump(example)))

        state = self.observation(scope, head)
        if head in ('completion','continuation'):
            self.effort.calibrate(head, max(0.,min(1.,(1+mixed)/2)), actual>0)
        offers = issued['offers']
        if offers:
            comparison = issued.get('replay')
            if comparison:
                self.effort.learn(scope, 'replay', comparison['cheap'], mixed, actual,
                                  comparison['work']*mass, mass=mass)
                gain = (actual-comparison['cheap'])**2 - (actual-mixed)**2
                state['replay_gain'] = state.get('replay_gain',0.) + mass*gain
                state['replay_mass'] = state.get('replay_mass',0.) + mass
            if len(offers) > 1:
                first = offers[0]
                cheap = (base + first['confidence']*first['proposal']) / (1+first['confidence'])
                self.effort.learn(scope, 'experts', cheap, mixed, actual, len(offers)-1, mass=mass)
        movement = sum(c['change'] for c in changes) / max(1, len(changes))
        regulate(state, actual, issued, movement, mass)
        self.db.execute('INSERT OR REPLACE INTO expert_observer VALUES (?,?,?)',
                        (scope, head, dump(state)))
        priority_scale = (trace.get('effort') or {}).get('budget', {}).get('replay', 1)
        self.replay_budget = max(1, math.isqrt(priority_scale))
        importance = (abs(actual - base) + abs(actual - mixed) + movement +
                      issued['allocation']['surprise']) * mass * math.sqrt(priority_scale)
        self.consolidation.remember(scope,head,action,decision,trace['terms'],
                                    actual,base,mixed,importance,outcome_id)
        self.db.execute("""INSERT INTO expert_cases
            (decision,scope,head,action,terms,fired,actual,base,mixed,changes,importance,outcome_id)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", (decision, scope, head, action, dump(trace['terms']),
            dump(self.fired(trace)), actual, base, mixed, dump(changes), importance, outcome_id))
        self.db.execute('DELETE FROM expert_cases WHERE n<=last_insert_rowid()-2048')

    def dream(self):
        with self.db:
            self.archive.retire(self.latest, 2*self.replay_budget)
            if not self.can_expand:
                return None
            return self.consolidation.replay(self.replay_budget)

    def status(self):
        total, enabled, portable, depth, nested, borrowed = self.db.execute("""SELECT count(*),
            coalesce(sum(enabled),0),coalesce(sum(portable),0),coalesce(max(depth),0),
            count(*) FILTER (WHERE depth>1),count(*) FILTER (WHERE source!='discovery')
            FROM expert_keys""").fetchone()
        questions = self.challenger.summary()
        measured = self.db.execute("""SELECT count(DISTINCT expert) FROM expert_confidence""").fetchone()[0]
        measured += questions['rated']
        gains = self.db.execute("""SELECT count(*) FROM expert_revisions
            WHERE stage='breakthrough'""").fetchone()[0]
        waiting = self.db.execute('SELECT count(*) FROM expert_cases WHERE done=0').fetchone()[0]
        totals = {}
        for head, count, base, blend, calls, worse, mass, weighted_base, weighted_mix, replay_gain, replay_mass in self.db.execute("""
                SELECT head,sum(json_extract(evidence,'$.samples')),
                sum(json_extract(evidence,'$.base_loss')),sum(json_extract(evidence,'$.mixture_loss')),
                sum(json_extract(evidence,'$.load')),sum(json_extract(evidence,'$.mistakes')),
                sum(coalesce(json_extract(evidence,'$.mass'),json_extract(evidence,'$.samples'))),
                sum(coalesce(json_extract(evidence,'$.weighted_base'),json_extract(evidence,'$.base_loss'))),
                sum(coalesce(json_extract(evidence,'$.weighted_mix'),json_extract(evidence,'$.mixture_loss'))),
                sum(coalesce(json_extract(evidence,'$.replay_gain'),0)),
                sum(coalesce(json_extract(evidence,'$.replay_mass'),0))
                FROM expert_observer GROUP BY head"""):
            totals[head] = dict(rated=count, baseline=base/count, combined=blend/count,
                                gain=(base-blend)/count, calls=calls, worse=worse,
                                evidence_mass=mass, weighted_gain=(weighted_base-weighted_mix)/mass,
                                replay_mass=replay_mass, replay_gain=replay_gain/replay_mass if replay_mass else None)
        return dict(mode=self.mode, total=total, enabled=enabled, portable=portable, nested=nested,
                    depth=depth, imported=borrowed, evaluated=measured, breakthroughs=gains,
                    waiting=waiting, outcomes=totals, calibration=self.effort.reliability(),
                    observer=self.observer.summary(), challenger=questions,
                    beliefs=self.beliefs.summary(), replay=self.consolidation.summary(),
                    answers=self.inquiries.summary(),
                    dormant=self.db.execute('SELECT count(*) FROM expert_cold').fetchone()[0],
                    planning=self.returns.summary(),
                    situations=self.db.execute('SELECT count(*) FROM belief_states').fetchone()[0])

    def explain(self, ident):
        definition = self.describe(ident)
        if definition['head'] == 'signal':
            cue, target, lag, bits, recent, n = self.db.execute(
                'SELECT cue,target,lag,bits,recent,n FROM signal_models WHERE expert=?', (ident,)).fetchone()
            definition['question'] = dict(cue=cue,target=target,lag=lag,bits=bits,recent=recent,
                                          eligible=definition['enabled'] and bits>math.log2(n+1) and recent>0)
        definition['sources'] = self.sources.explain(ident,signal=definition['head']=='signal')
        definition['work'] = self.archive.explain(ident)
        definition['decisions'] = self.observer.explain(ident)
        definition['trust'] = [dict(scope=s, evidence=unpack(e)) for s,e in
            self.db.execute('SELECT scope,evidence FROM expert_confidence WHERE expert=?', (ident,))]
        return definition

    def events(self, limit=24):
        return [dict(decision=d, id=i, event=e, detail=json.loads(data))
                for d,i,e,data in self.db.execute("""SELECT decision,expert,event,detail
                    FROM expert_activity ORDER BY id DESC LIMIT ?""", (limit,))]

    def catalogue(self, after=0, limit=50):
        return [dict(id=i, head=h, action=a, depth=d, enabled=bool(e), visits=n, priority=p,
                     portable=bool(portable), source=origin)
                for i,h,a,d,e,n,p,portable,origin in self.db.execute("""SELECT id,head,action,depth,
                    enabled,visits,priority,portable,source FROM expert_keys WHERE id>? ORDER BY id LIMIT ?""",
                    (after, limit))]

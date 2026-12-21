"""Transactional delayed relation discovery with prospective confirmation."""
from dataclasses import asdict
import json
import math
import sqlite3

from .relations import Value, apply


class RelationSession:
    def __init__(self, db: sqlite3.Connection, session: str, *, minimum=8, confirmation=32, receipt_limit=4096):
        if not session or minimum < 1 or confirmation < 1 or receipt_limit < 1:
            raise ValueError('invalid configuration')
        self.db, self.session = db, session
        self.db.execute('''CREATE TABLE IF NOT EXISTS relation_session_v1
                        (session TEXT PRIMARY KEY, config TEXT NOT NULL, state TEXT NOT NULL)''')
        self.db.execute('''CREATE TABLE IF NOT EXISTS relation_forecast_v1
                        (session TEXT, id TEXT, request TEXT, record TEXT,
                         target TEXT, correct INTEGER, PRIMARY KEY(session,id))''')
        config = json.dumps([minimum, confirmation, receipt_limit])
        state = dict(phase='nominate', selected=None, candidate=None, count=0,
                     losses={'add': 0, 'subtract': 0}, baseline_loss=0,
                     last=None, confirm_count=0, candidate_loss=0, reference_loss=0,
                     generation=0)
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO relation_session_v1 VALUES (?,?,?)',
                            (session, config, json.dumps(state)))
            old = self.db.execute('SELECT config FROM relation_session_v1 WHERE session=?', (session,)).fetchone()
            if old[0] != config:
                raise ValueError('session configuration differs')
        self.minimum, self.confirmation, self.receipt_limit = minimum, confirmation, receipt_limit

    def status(self):
        return json.loads(self.db.execute('SELECT state FROM relation_session_v1 WHERE session=?',
                                          (self.session,)).fetchone()[0])

    def issue(self, key, a, b):
        if not isinstance(key, str) or not key or not isinstance(a, Value) or not isinstance(b, Value):
            raise ValueError('invalid input')
        request = json.dumps([asdict(a), asdict(b)], sort_keys=True, allow_nan=False)
        with self.db:
            old = self.db.execute('SELECT request,record FROM relation_forecast_v1 WHERE session=? AND id=?',
                                  (self.session, key)).fetchone()
            if old:
                if old[0] != request:
                    raise ValueError('conflicting forecast')
                return Value(**json.loads(old[1])['public'])
            count = self.db.execute('SELECT count(*) FROM relation_forecast_v1 WHERE session=?',
                                    (self.session,)).fetchone()[0]
            if count >= self.receipt_limit:
                raise ValueError('receipt capacity reached')
            state = self.status()
            forecasts = {op: apply(op, a, b) for op in ('add', 'subtract')}
            if any(v.reason for v in forecasts.values()):
                raise ValueError('invalid operands')
            public = forecasts[state['selected']] if state['selected'] else Value('unknown', '', '', None, reason='unconfirmed')
            record = dict(public=asdict(public), forecasts={k: asdict(v) for k, v in forecasts.items()},
                          baseline=state['last'], phase=state['phase'], candidate=state['candidate'],
                          generation=state['generation'])
            self.db.execute('INSERT INTO relation_forecast_v1 VALUES (?,?,?,?,NULL,NULL)',
                            (self.session, key, request, json.dumps(record, allow_nan=False)))
            return public

    def resolve(self, key, target):
        if (not isinstance(target, Value) or target.reason or target.kind not in ('scalar', 'count')
                or type(target.data) not in (int, float) or not math.isfinite(target.data)):
            raise ValueError('invalid target')
        payload = json.dumps(asdict(target), sort_keys=True, allow_nan=False)
        with self.db:
            row = self.db.execute('SELECT record,target,correct FROM relation_forecast_v1 WHERE session=? AND id=?',
                                  (self.session, key)).fetchone()
            if not row:
                raise ValueError('unknown forecast')
            if row[1] is not None:
                if row[1] != payload:
                    raise ValueError('conflicting feedback')
                return bool(row[2])
            record = json.loads(row[0])
            forecasts = {k: Value(**v) for k, v in record['forecasts'].items()}
            if any((v.unit, v.frame) != (target.unit, target.frame) for v in forecasts.values()):
                raise ValueError('incompatible target')
            public = Value(**record['public'])
            correct = public.reason is None and public.data == target.data
            state = self.status()
            # Only forecasts issued during this phase and generation can
            # advance it. Delayed old forecasts never enter confirmation.
            if record['generation'] == state['generation'] and record['phase'] == state['phase']:
                baseline = record['baseline']
                if baseline is not None and state['phase'] == 'nominate':
                    state['count'] += 1
                    for op, value in forecasts.items():
                        state['losses'][op] += value.data != target.data
                    state['baseline_loss'] += baseline != target.data
                    best = min(state['losses'], key=state['losses'].get)
                    if state['count'] >= self.minimum and state['losses'][best] + 2 < state['baseline_loss']:
                        state.update(phase='confirm', candidate=best, generation=state['generation']+1)
                elif baseline is not None and state['phase'] == 'confirm' and record['candidate'] == state['candidate']:
                    state['confirm_count'] += 1
                    state['candidate_loss'] += forecasts[state['candidate']].data != target.data
                    state['reference_loss'] += baseline != target.data
                    if state['confirm_count'] >= self.confirmation:
                        if (state['candidate_loss'] <= .1 * state['confirm_count']
                                and state['reference_loss'] - state['candidate_loss'] >= .05 * state['confirm_count']):
                            state.update(phase='active', selected=state['candidate'], generation=state['generation']+1)
                        else:
                            state.update(phase='nominate', candidate=None, count=0,
                                         losses={'add': 0, 'subtract': 0}, baseline_loss=0,
                                         confirm_count=0, candidate_loss=0, reference_loss=0,
                                         generation=state['generation']+1)
            state['last'] = target.data
            self.db.execute('UPDATE relation_session_v1 SET state=? WHERE session=?',
                            (json.dumps(state, allow_nan=False), self.session))
            self.db.execute('UPDATE relation_forecast_v1 SET target=?,correct=? WHERE session=? AND id=?',
                            (payload, int(correct), self.session, key))
            return correct

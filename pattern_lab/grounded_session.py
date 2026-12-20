"""SQLite transactions for the optional grounded room and idle consolidation."""
import json
import time
from collections import Counter
from copy import deepcopy
from .grounding import Grounding
from .grounded_outcome import outcome_step
from .hierarchy import Hierarchy


class GroundedSessions:
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS grounded_session (
                name TEXT PRIMARY KEY, state TEXT NOT NULL, pending INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS grounded_receipt (
                session TEXT, key TEXT, request TEXT NOT NULL, decision TEXT NOT NULL,
                PRIMARY KEY(session,key));
            CREATE TABLE IF NOT EXISTS grounded_timer (
                session TEXT PRIMARY KEY, key TEXT NOT NULL, due REAL NOT NULL, message TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS grounded_due ON grounded_timer(due);
        """)

    def feedback(self, session, key, reward):
        with self.db:
            row = self.db.execute('SELECT decision FROM grounded_receipt WHERE session=? AND key=?',
                                  (session, key)).fetchone()
            if not row:
                raise ValueError('unknown decision')
            decision = json.loads(row[0])
            context = decision.get('speech_context')
            if not context:
                raise ValueError('feedback requires a decision about an available message')
            if decision['action'] == 'defer' and decision.get('delivery') != 'delivered':
                raise ValueError('deferred decision has no delivered output')
            if 'reward' in decision:
                if decision['reward'] != reward:
                    raise ValueError('conflicting feedback')
                return decision
            state = self.status(session)
            policy = state.setdefault('speech_values', {})
            values = policy.setdefault(context, {})
            n, total = values.get(decision['action'], [0, 0])
            values[decision['action']] = [n + 1, total + reward]
            decision['reward'] = reward
            state['revision'] += 1
            self.db.execute('UPDATE grounded_receipt SET decision=? WHERE session=? AND key=?',
                            (json.dumps(decision), session, key))
            self.db.execute('UPDATE grounded_session SET state=? WHERE name=?',
                            (json.dumps(state), session))
            return decision

    def deliver(self, record, now=None):
        now = time.time() if now is None else now
        with self.db:
            row = self.db.execute("""SELECT session,key,message FROM grounded_timer
                WHERE due<=? ORDER BY due,session LIMIT 1""", (now,)).fetchone()
            if not row:
                return
            session, key, message = row
            decision = self._delivery(session, key, 'delivered')
            return record('output', {**decision, 'text': message,
                                      'source': 'grounded_deadline'}, commit=False)

    def _delivery(self, session, key, disposition):
        row = self.db.execute('SELECT decision FROM grounded_receipt WHERE session=? AND key=?',
                              (session, key)).fetchone()
        decision = json.loads(row[0])
        decision['delivery'] = disposition
        self.db.execute('UPDATE grounded_receipt SET decision=? WHERE session=? AND key=?',
                        (json.dumps(decision), session, key))
        self.db.execute('DELETE FROM grounded_timer WHERE session=?', (session,))
        return decision

    def status(self, session):
        row = self.db.execute('SELECT state FROM grounded_session WHERE name=?', (session,)).fetchone()
        if row:
            return json.loads(row[0])
        return {'model': Grounding().snapshot(), 'recent': [], 'archive': [],
                'cue': None, 'revision': 0, 'dreams': 0, 'last_dream': None}

    def step(self, session, key, image=None, text=None, record=None, now=None,
             task='description', outcome=None):
        payload = [image, text]
        if task == 'outcome':
            if image is None or text is not None or outcome not in (None, 0, 1):
                raise ValueError('outcome trials require an image and optional binary feedback')
            payload += [task, outcome]
        elif outcome is not None or task != 'description':
            raise ValueError('binary feedback requires the outcome task')
        request = json.dumps(payload, ensure_ascii=False)
        with self.db:
            old = self.db.execute('SELECT request,decision FROM grounded_receipt WHERE session=? AND key=?',
                                  (session, key)).fetchone()
            if old:
                if request != old[0]:
                    raise ValueError('event ID already used with different content')
                return json.loads(old[1]), []
            if self.db.execute('SELECT count(*) FROM grounded_receipt WHERE session=?', (session,)).fetchone()[0] >= 20000:
                raise ValueError('session event limit reached')
            if not self.db.execute('SELECT 1 FROM grounded_session WHERE name=?', (session,)).fetchone():
                if self.db.execute('SELECT count(*) FROM grounded_session').fetchone()[0] >= 32:
                    raise ValueError('session limit reached')
            pending = self.db.execute('SELECT key FROM grounded_timer WHERE session=?', (session,)).fetchone()
            if pending:
                self._delivery(session, pending[0], 'cancelled')
            state = self.status(session)
            model = Grounding(**state['model'])
            action = {'action': 'wait', 'text': None, 'evidence': []}
            if task == 'outcome':
                learner = (Hierarchy.restore(state['outcomes']) if 'outcomes' in state
                           else Hierarchy(minimum=12, limit=128))
                action = outcome_step(model, learner, image, outcome)
                if outcome is not None:
                    state['outcomes'] = learner.snapshot()
            elif image is None:
                if not text:
                    raise ValueError('supply an image or a text cue')
                state['cue'] = text
            else:
                action = model.decision(image, state['cue'] if text is None else None)
                if action['action'] == 'emit' and text is None:
                    context = 'single' if len(action['evidence']) == 1 else 'sequence'
                    values = state.get('speech_values', {}).get(context, {})
                    def value(choice):
                        n, total = values.get(choice, [0, 0])
                        return total / max(1, n)
                    action['speech_context'] = context
                    choice = max(('emit', 'wait', 'defer'), key=value)
                    if choice == 'defer':
                        due = (time.time() if now is None else now) + 0.5
                        self.db.execute('INSERT INTO grounded_timer VALUES(?,?,?,?)',
                                        (session, key, due, action['text']))
                        action['delivery'] = 'pending'
                    if choice != 'emit':
                        action.update(action=choice, text=None)
                state['cue'] = None
                if text:
                    model.teach(image, text)
                    # Each stored demonstration has one original receipt.
                    state['recent'] = (state['recent'] + [[key, image, text]])[-32:]
            action.update(session=session, event_id=key, revision=state['revision'])
            state['model'] = model.snapshot()
            state['revision'] += 1
            self.db.execute("""INSERT INTO grounded_session VALUES(?,?,?)
                ON CONFLICT(name) DO UPDATE SET state=excluded.state,
                pending=max(pending,excluded.pending)""", (session, json.dumps(state), int(bool(text and image))))
            self.db.execute('INSERT INTO grounded_receipt VALUES(?,?,?,?)',
                            (session, key, request, json.dumps(action)))
            events = []
            if record:
                events.append(record('grounded_decision', action, commit=False))
                if action['action'] == 'emit':
                    events.append(record('output', {**action, 'source': 'grounded_description'}, commit=False))
            return action, events

    def rollback(self, session, revision):
        with self.db:
            state = self.status(session)
            dream = state['last_dream']
            if (not dream or not dream['accepted'] or dream['revision'] != revision
                    or state['revision'] != revision or 'previous_model' not in state):
                raise ValueError('consolidated revision is no longer current')
            state['model'] = state.pop('previous_model')
            state['revision'] += 1
            self.db.execute('UPDATE grounded_session SET state=? WHERE name=?',
                            (json.dumps(state), session))
            return state['revision']

    def pending(self):
        return self.db.execute("""SELECT name,state FROM grounded_session
            WHERE pending=1 ORDER BY rowid LIMIT 1""").fetchone()

    def consolidate(self, mode='structural', record=None):
        if mode == 'off':
            return
        row = self.pending()
        if row:
            session, original = row
            state = self.propose(session, original, mode)
            return self.commit_proposal(session, original, state, record)

    @staticmethod
    def propose(session, original, mode):
        if mode not in ('structural', 'replay'):
            raise ValueError('unknown consolidation mode')
        state = json.loads(original)
        # Later examples verify a candidate fit to earlier recent episodes.
        recent = state['recent']
        fit, check = recent[:-8], recent[-8:]
        base = Grounding(**state['model'])
        candidate = deepcopy(base)
        votes = {}
        for _, image, text in fit:
            path = base.parse(image)
            if len(path) == 1:
                votes.setdefault(path[0][0], Counter())[text] += 1
        for i, labels in votes.items():
            if mode == 'structural':
                candidate.names[i] = dict(labels)
            else:
                # One additional weight update per distinct episode in this trial.
                for label, n in labels.items():
                    candidate.names[i][label] = candidate.names[i].get(label, 0) + n
        def score(model, cases):
            return sum(model.decision(img)['text'] == target for _, img, target in cases)
        old, new = score(base, check), score(candidate, check)
        archive = state['archive']
        accepted = new > old and score(candidate, archive) >= score(base, archive)
        if accepted:
            state['previous_model'] = state['model']
            state['model'] = candidate.snapshot()
            state['revision'] += 1
        seen = {r[0] for r in archive}
        # Keep the first example per distinct caption as a retention probe.
        labels = {r[2] for r in archive}
        for episode in check:
            if len(archive) < 32 and episode[0] not in seen and episode[2] not in labels:
                archive.append(episode)
                labels.add(episode[2])
        state['dreams'] += 1
        detail = dict(session=session, mode=mode, accepted=accepted, before=old,
                      after=new, checks=len(check), revision=state['revision'])
        state['last_dream'] = detail
        return state

    def commit_proposal(self, session, original, state, record=None):
        detail = state['last_dream']
        with self.db:
            updated = self.db.execute("""UPDATE grounded_session SET state=?,pending=0
                WHERE name=? AND pending=1 AND state=?""", (json.dumps(state), session, original))
            if updated.rowcount != 1:
                return
            if record:
                return record('grounded_consolidation', detail, commit=False)
        return detail

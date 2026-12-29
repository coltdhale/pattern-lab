"""Retrieve past routes by observable features, keeping the exact graph intact."""
from collections import Counter
from itertools import zip_longest

from .live_credit import credit


class StateRecall:
    def __init__(self, db, budget):
        self.db = db
        self.budget = budget
        db.executescript("""
            CREATE TABLE IF NOT EXISTS live_state_keys (
                scope TEXT, state TEXT, feature TEXT, seen INTEGER,
                PRIMARY KEY(scope,state,feature));
            CREATE INDEX IF NOT EXISTS live_states_by_cue ON live_state_keys(scope,feature,seen DESC);
            CREATE TABLE IF NOT EXISTS live_recall_quality (
                scope TEXT, feature TEXT, gain REAL, weight REAL, tick INTEGER,
                PRIMARY KEY(scope,feature));
            CREATE TABLE IF NOT EXISTS live_distinctions (
                scope TEXT, feature TEXT, gain REAL, weight REAL, tick INTEGER,
                PRIMARY KEY(scope,feature));
        """)

    def index(self, scope, state, working, ident, budget=None):
        # Exclude the goal (constant in this scope), previous actions and
        # predictions. Learned conjunctions are eligible alongside raw cues.
        memory = working.get('memory', {})
        context = [*memory.get('keys', ()), *memory.get('recognized', ())]
        cues = ['context/' + key for key in context]
        # Reuse the relation when its binding changes. Copying the action
        # from a similar-looking scene would reuse the old binding too.
        for proposal in working.get('sequence_proposals', ()):
            if proposal.hits > proposal.misses and proposal.value in working.get('bound_actions', ()):
                cues.append(f'context/binding/{proposal.rule}/' + proposal.value.encode().hex())
        # A full attention set used to crowd out every learned relationship
        # when the resource allocator reduced the search budget.
        groups = ((f.name for f in working['selected'] if f.channel != 'goal'),
                  ('context/' + key for key in memory.get('focus', ())),
                  (n for n in working['nodes'] if n.startswith('relation/')),
                  (n for n in working['nodes'] if n.startswith('pair/')),
                  iter(working.get('prospects', ())))
        for row in zip_longest(*groups):
            cues.extend(cue for cue in row if cue is not None)
        cues = list(dict.fromkeys(cues))[:budget or self.budget]
        self.db.execute('DELETE FROM live_state_keys WHERE scope=? AND state=?', (scope, state))
        self.db.executemany('INSERT INTO live_state_keys VALUES (?,?,?,?)',
                            ((scope, state, cue, ident) for cue in cues))

    def cues(self, scope, state):
        return {row[0] for row in self.db.execute(
            'SELECT feature FROM live_state_keys WHERE scope=? AND state=?', (scope, state))}

    @staticmethod
    def exclusive(cues):
        # Different values of the same retained channel or different
        # effects for the same action conflict. Other differences are soft.
        return {key.rsplit('/', 1)[0]: key for key in cues
                if key.startswith(('context/held/', 'context/effect/', 'context/binding/')) and key.count('/') == 3}

    def matches(self, scope, state, expected=None, budget=None):
        budget = budget or self.budget
        cues = self.cues(scope, state)
        if not cues:
            return {}
        weights = {cue: 1. for cue in cues}
        marks = ','.join('?' for _ in cues)
        for cue, gain, weight in self.db.execute(f"""SELECT feature,gain,weight
            FROM live_recall_quality WHERE scope=? AND feature IN ({marks})""", (scope, *cues)):
            weights[cue] = max(.05, 1 + gain / (1 + weight))
        candidates = Counter()
        for cue in sorted(cues):
            for (other,) in self.db.execute("""SELECT state FROM live_state_keys
                WHERE scope=? AND feature=? AND state<>? ORDER BY seen DESC LIMIT ?""",
                                          (scope, cue, state, budget)):
                candidates[other] += weights[cue]
        shortlist = [key for key, _ in candidates.most_common(budget)]
        if expected and expected != state and expected not in shortlist:
            shortlist.append(expected)
        matches = {}
        required = self.exclusive(cues)
        penalties = {}
        for other in shortlist:
            prior = self.cues(scope, other)
            old = self.exclusive(prior)
            if any(required[k] != old[k] for k in required.keys() & old.keys()):
                continue
            shared = cues & prior
            differences = cues ^ prior
            unknown = differences - penalties.keys()
            if unknown:
                slots = ','.join('?' for _ in unknown)
                penalties.update(dict.fromkeys(unknown, 1.))
                for feature, gain, count in self.db.execute(f"""SELECT feature,gain,weight
                    FROM live_distinctions WHERE scope=? AND feature IN ({slots})""", (scope, *unknown)):
                    penalties[feature] = max(.05, 1 + gain / (1 + count))
            common = sum(weights[k] for k in sorted(shared))
            distance = sum(penalties[k] for k in sorted(differences))
            strength = common / max(1., len(shared), common + .5 * distance)
            if strength >= .5:
                matches[other] = (min(1., strength), sorted(shared))
        return matches

    def score(self, scope, trace, reward, tick):
        transfer = trace.get('transfer')
        if not transfer or transfer['prediction'] is None:
            return
        # Compare the borrowed immediate forecast to an uninformed zero.
        # A poor match must be able to lose eligibility after contradictory feedback.
        error = abs(reward - transfer['prediction'])
        self.learn(scope, transfer, abs(reward) - error, tick)

    def transition(self, previous, matches, state):
        # A borrowed route may have a future payoff with no direct rating.
        # In that case check its predicted successor against a real observation.
        transfer = previous.get('transfer')
        if not transfer or transfer['prediction'] is not None or not transfer['successor']:
            return
        predicted = transfer['successor']
        gain = 1 if predicted == state or predicted in matches else -1
        self.learn(previous['scope'], transfer, gain, previous['tick'])

    def learn(self, scope, transfer, gain, tick):
        for cue in transfer['cues']:
            credit(self.db, 'live_recall_quality', dict(scope=scope, feature=cue),
                   dict(gain=gain, weight=1), tick)
        for cue in transfer.get('differences', ()):
            credit(self.db, 'live_distinctions', dict(scope=scope, feature=cue),
                   dict(gain=-gain, weight=1), tick, decay=.995)

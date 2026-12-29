"""Predict completion separately from immediate reward and discounted cost."""
import json

from .live_credit import credit


class OutcomeCredit:
    def __init__(self, db, memory):
        self.db = db
        self.memory = memory
        db.executescript("""
            CREATE TABLE IF NOT EXISTS live_outcome_credit (
                scope TEXT, action TEXT, feature TEXT, total REAL, weight REAL, gain REAL,
                tick INTEGER, PRIMARY KEY(scope,action,feature));
            CREATE TABLE IF NOT EXISTS pathway_outcomes (
                id INTEGER PRIMARY KEY, gain REAL, weight REAL, tick INTEGER);
        """)

    def _forecast(self, scope, action, features, fallback):
        marks = ','.join('?' for _ in range(len(features)+1))
        rows = self.db.execute(f"""SELECT feature,total,weight,gain FROM live_outcome_credit
            WHERE scope=? AND action=? AND feature IN ({marks})""", (scope, action, '', *features))
        stats = {k: (v, n, gain) for k, v, n, gain in rows}
        total, weight, _ = stats.get('', (0., 0., 0.))
        base = (fallback + total) / (1 + weight)
        predictions = {}
        numerator, denominator = base, 1.
        for feature in features:
            total, count, gain = stats.get(feature, (0., 0., 0.))
            predicted = (base + total) / (1 + count)
            predictions[feature] = predicted
            if gain > 0:
                numerator += gain * predicted
                denominator += gain
        return dict(base=base, predictions=predictions, value=numerator/denominator, weight=weight)

    def abstractions(self, nodes):
        # Reusable evidence deliberately excludes raw labels, identities of
        # entire observations, and goals. Variable slots also cross action
        # vocabularies, but only where a binding identifies a unique option.
        prefixes = ('roles/', 'delta/', 'innovation/', 'expression/', 'transform/', 'relation/')
        portable = [n for n in nodes if n.startswith(prefixes)]
        pairs = [int(n.split('/')[1]) for n in nodes if n.startswith('pair/')]
        if pairs:
            marks = ','.join('?' for _ in pairs)
            for ident, leaves in self.db.execute(
                    f'SELECT id,leaves FROM pathway_shapes WHERE id IN ({marks}) ORDER BY id', pairs):
                if all(leaf.startswith(prefixes) for leaf in json.loads(leaves)):
                    portable.append(f'pair/{ident}')
        return portable

    def forecast(self, scope, action, nodes, bindings, portable):
        roles = [json.dumps([relation, slot]) for relation, slot, _ in bindings]
        shared = self._forecast('*', action, portable, 0.) if portable else None
        role = self._forecast('roles', '', roles, 0.) if roles else None
        # Only improvement over a shared baseline transfers. A goal-specific
        # forecast can override a bad prior even when actions have the same name.
        deltas = [f['value'] - f['base'] for f in (shared, role) if f]
        prior = max(-1., min(1., sum(deltas)))
        local = self._forecast(scope, action, nodes, prior)
        return dict(local=local, shared=shared, role=role, prior=prior,
                    value=local['value'], support=local['weight'] + abs(prior))

    def learn(self, scope, action, saved, outcome, tick, weight=1.):
        if not saved:
            return 0.
        for key, option, model in ((scope, action, saved['local']),
                                   ('*', action, saved['shared']), ('roles', '', saved['role'])):
            if not model:
                continue
            base_loss = (model['base'] - outcome)**2
            for feature, prediction in {'': model['base'], **model['predictions']}.items():
                gain = base_loss - (prediction - outcome)**2
                credit(self.db, 'live_outcome_credit', dict(scope=key, action=option, feature=feature),
                       dict(total=weight*outcome, weight=weight, gain=weight*gain), tick, decay=.995)
                if feature and key == scope:
                    credit(self.db, 'live_attention_outcomes', dict(node=feature),
                           dict(gain=weight*gain, weight=weight), tick, decay=.995)
                    if feature.startswith('pair/'):
                        pair = int(feature.split('/')[1])
                        credit(self.db, 'pathway_outcomes', dict(id=pair),
                               dict(gain=weight*gain, weight=weight), tick, decay=.995)
                        self.memory.review(pair)
        return weight*((saved['local']['base'] - outcome)**2 - (saved['value'] - outcome)**2)

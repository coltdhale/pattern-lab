"""Online associations between active pathways and later observed text."""
from collections import Counter, OrderedDict
from .pathway_memory import PathwayMemory
from .live_features import Attention, Firing
from itertools import combinations, islice
import math


class LivePathways:
    def __init__(self, db, budget=16, streams=128):
        self.db = db
        self.budget = budget
        self.streams = streams
        self.cursor = 0
        self.recent = OrderedDict()

        db.executescript("""
            CREATE TABLE IF NOT EXISTS pathway_returns (
                id INTEGER PRIMARY KEY, gain REAL, weight REAL);
            CREATE TABLE IF NOT EXISTS pathway_votes (
                node TEXT, target TEXT, hits INTEGER NOT NULL,
                PRIMARY KEY(node,target));
            CREATE INDEX IF NOT EXISTS pathway_best ON pathway_votes(node,hits DESC,target);
            CREATE TABLE IF NOT EXISTS pathway_pairs (
                id INTEGER PRIMARY KEY, a TEXT, b TEXT, utility REAL DEFAULT 0, UNIQUE(a,b));
            CREATE INDEX IF NOT EXISTS pathway_local ON pathway_pairs(a,utility DESC,id DESC);
            CREATE INDEX IF NOT EXISTS pathway_recent ON pathway_pairs(a,id DESC);
            CREATE TABLE IF NOT EXISTS pathway_quality (
                node TEXT PRIMARY KEY, gain REAL NOT NULL, trials INTEGER NOT NULL);
        """)

        self.memory = PathwayMemory(db)
        self.attention = Attention(db)
        # Existing definitions are chronological, so their parents precede them.
        with db:
            for ident, a, b in db.execute("""SELECT id,a,b FROM pathway_pairs
                    WHERE id NOT IN (SELECT id FROM pathway_usage) ORDER BY id"""):
                self.memory.register(ident, (a, b))
            for ident, a, b in db.execute('''SELECT id,a,b FROM pathway_pairs
                    WHERE id NOT IN (SELECT id FROM pathway_shapes) ORDER BY id'''):
                shape = self.memory.shape((a,b))
                db.execute('INSERT OR IGNORE INTO pathway_shapes VALUES (?,?)', (ident, shape))

    @property
    def replay(self):
        return self.db.execute('SELECT 1 FROM pathway_experiences LIMIT 1').fetchone()

    def observe(self, stream, sensory, sensors, target, domain):
        prior = self.recent.get(stream)
        firings = [f if isinstance(f, Firing) else Firing('sense/' + str(f), 'symbol') for f in sensory]
        signals = []
        error = None
        if prior:
            if target and prior['forecast']:
                error = int(prior['forecast'] != target)
                signals.append('prediction/missed' if error else 'prediction/matched')
            for index, (old, new) in enumerate(zip(prior['sensors'], sensors)):
                direction = (new > old) - (new < old)
                signals.append(f'delta/{index}/{direction}')
            if prior.get('decision', {}).get('skill'):
                signals.insert(0, 'skill/' + str(prior['decision']['skill'][0]))
        with self.db:
            if prior and sensors:
                firings.extend(self.attention.transforms(prior, sensors))
            selected, available = self.attention.select(firings, self.budget)
        effects = tuple(f.name for f in selected)
        if prior:
            signals.insert(0, prior['action'])
            if prior.get('strategy'):
                signals.insert(0, prior['strategy'])
            if prior.get('expected_effect'):
                matched = prior['expected_effect'] in available
                signals.insert(0, 'effect/matched' if matched else 'effect/missed')
        nodes = list(dict.fromkeys(signals[:self.budget] + list(effects)))
        with self.db:
            if prior:
                self.memory.observe_effects(prior['action'], effects)
                if prior.get('expected_effect') and prior['expected_effect'] not in available:
                    self.memory.remember(prior['nodes'], 1.)
                learned = self.memory.sensor_features(sensors, prior['sensors'])
                # Leave room for IDs from every observed modality on wide sensor inputs.
                nodes = list(dict.fromkeys(effects + tuple(signals[:self.budget])
                                           + tuple(learned[:self.budget])))
            if target and prior:
                for node in prior['nodes']:
                    self.db.execute("""INSERT INTO pathway_votes VALUES (?,?,1)
                        ON CONFLICT(node,target) DO UPDATE SET hits=hits+1""", (node, target))
                if error or prior['forecast'] is None:
                    self.memory.remember(prior['nodes'], -math.log(max(1e-8, 1-prior['score'])) if error else 0.)
                for node, guess in prior['guesses'].items():
                    gain = int(guess == target) - int(prior['baseline'] == target)
                    self.db.execute("""INSERT INTO pathway_quality VALUES (?,?,1)
                        ON CONFLICT(node) DO UPDATE SET gain=gain+excluded.gain,trials=trials+1""",
                                    (node, gain))
                    self.attention.credit(node, gain, 0.)
                    if node.startswith('pair/'):
                        ident = int(node.split('/')[1])
                        if gain > 0:
                            self.db.execute('INSERT OR IGNORE INTO pathway_domains VALUES (?,?)',
                                            (ident, prior['domain']))
                        self.db.execute("""UPDATE pathway_pairs SET utility=(
                            SELECT (1.0*gain/(trials+1)) *
                              (1 + (SELECT count(*) FROM pathway_domains WHERE id=?)) /
                              (1.0 + depth/(1.0+dependents))
                            FROM pathway_quality,pathway_usage WHERE node=? AND pathway_usage.id=?)
                            WHERE id=?""", (ident,node,ident,ident))
                        self.db.execute("""UPDATE pathway_usage SET archived=(dependents=0
                            AND NOT EXISTS(SELECT 1 FROM pathway_returns
                                WHERE id=pathway_usage.id AND gain>0)
                            AND EXISTS(
                            SELECT 1 FROM pathway_quality WHERE node=? AND gain<0 AND gain*gain>trials))
                            WHERE id=?""", (node, int(node.split('/')[1])))
                self.db.execute("""INSERT INTO pathway_votes VALUES ('prior',?,1)
                    ON CONFLICT(node,target) DO UPDATE SET hits=hits+1""", (target,))

            # Only locally connected pairs can activate. Repeated passes permit composition.
            active_set = set(nodes)
            waiting = {}
            for left in nodes:
                if len(nodes) >= 4*self.budget:
                    break
                retained = self.db.execute('''SELECT p.id,p.b FROM pathway_pairs p
                    JOIN pathway_usage u ON u.id=p.id
                    LEFT JOIN pathway_returns r ON r.id=p.id
                    WHERE p.a=? AND u.archived=0
                    ORDER BY p.utility+coalesce(r.gain/(1+r.weight),0) DESC,p.id DESC LIMIT ?''', (left, self.budget))
                recent = self.db.execute('''SELECT id,b FROM pathway_pairs WHERE a=? AND EXISTS
                    (SELECT 1 FROM pathway_usage u WHERE u.id=pathway_pairs.id AND archived=0)
                    ORDER BY id DESC LIMIT 1''', (left,)).fetchall()
                # A compound right operand may itself fire later in this pass.
                for ident, right in [*waiting.pop(left, ()), *recent, *retained]:
                    name = f'pair/{ident}'
                    if right not in active_set:
                        waiting.setdefault(right, []).append((ident, right))
                    elif name not in active_set:
                        active_set.add(name)
                        nodes.append(name)
                        if len(nodes) >= 4*self.budget:
                            break

            baseline = self.best('prior')
            votes = Counter()
            guesses = {}
            supporters = set()
            for node in nodes:
                best = self.best(node)
                if best is None:
                    continue
                guesses[node] = best
                quality = self.db.execute('SELECT gain,trials FROM pathway_quality WHERE node=?',
                                          (node,)).fetchone()
                if quality and quality[0] > 0:
                    supporters.add(node)
                    weight = quality[0] / (quality[1] + 1)
                    if node.startswith('pair/'):
                        weight = self.db.execute('SELECT utility FROM pathway_pairs WHERE id=?',
                                                 (int(node.split('/')[1]),)).fetchone()[0]
                    votes[best] += max(0., weight)
        ranking = votes.most_common(2)
        forecast = ranking[0][0] if ranking and (len(ranking) == 1 or ranking[0][1] > ranking[1][1]) else None
        total_weight = sum(votes.values())
        first_weight = ranking[0][1] if ranking else 0.
        second_weight = ranking[1][1] if len(ranking) > 1 else 0.
        # Unit prior mass keeps a single weak vote from forcing an emission.
        score = first_weight / (1 + total_weight)
        margin = (first_weight - second_weight) / (1 + total_weight)
        self.recent[stream] = dict(nodes=nodes, guesses=guesses, baseline=baseline, selected=selected,
                                   forecast=forecast, score=score, sensors=tuple(sensors), domain=domain,
                                   action='decision/wait', expected_effect=self.memory.simulate('decision/wait'),
                                   previous_decision=prior.get('decision') if prior else None,
                                   previous_routes=prior.get('routes', ()) if prior else ())
        self.recent.move_to_end(stream)
        if len(self.recent) > self.streams:
            self.recent.popitem(last=False)
        return dict(forecast=forecast, score=score, margin=margin, error=error, active=len(nodes),
                    attention=dict(available=len(available), selected=[vars(f) for f in selected]),
                    simulated_reply=self.best('output/' + forecast) if forecast else None,
                    contributors=[n for n in nodes if guesses.get(n) == forecast and n in supporters],
                    replay_pending=bool(self.replay))

    def best(self, node):
        row = self.db.execute('SELECT target FROM pathway_votes WHERE node=? ORDER BY hits DESC,target LIMIT 1',
                              (node,)).fetchone()
        return row[0] if row else None

    def status(self):
        def count(table):
            return self.db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
        return dict(definitions=count('pathway_pairs'), associations=count('pathway_votes'),
                    scored_nodes=count('pathway_quality'), working_streams=len(self.recent),
                    replay_pending=count('pathway_experiences'),
                    strategy_contexts=count('pathway_strategies'), recall_entries=count('pathway_recall'),
                    recall_comparisons_by_source=count('pathway_recall_checks'), scalar_units=count('pathway_units'),
                    archived=self.db.execute('SELECT count(*) FROM pathway_usage WHERE archived=1').fetchone()[0],
                    max_depth=self.db.execute('SELECT coalesce(max(depth),0) FROM pathway_usage').fetchone()[0], proposal_budget=self.budget)

    def emitted(self, stream, text, strategy):
        self.acted(stream, 'output/' + text, strategy)

    def acted(self, stream, action, strategy):
        state = self.recent[stream]
        state.update(action=action, strategy='strategy/' + strategy,
                     expected_effect=self.memory.simulate(action))
        state['nodes'] = list(dict.fromkeys([*state['nodes'], action, state['strategy']]))

    def dream(self):
        """Propose conjunctions from one real episode. Future observations score them."""
        if not self.replay:
            return 0
        # Dequeue and proposal creation commit together.
        # Rotate proposal order across episodes to give different operands access to the budget.
        with self.db:
            nodes = list(dict.fromkeys(self.memory.pop()))
            self.cursor += 1
            start = self.cursor % max(1, len(nodes))
            ordered = nodes[start:] + nodes[:start]
            created = 0
            for pair in islice(combinations(ordered, 2), self.budget):
                created += self.memory.propose(tuple(sorted(pair)))
            return created

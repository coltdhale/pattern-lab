"""Online associations between active pathways and later observed text."""
from collections import Counter, OrderedDict, deque
from itertools import combinations, islice
import math


class LivePathways:
    def __init__(self, db, budget=16, streams=128):
        self.db = db
        self.budget = budget
        self.streams = streams
        self.cursor = 0
        self.recent = OrderedDict()
        self.replay = deque(maxlen=streams)
        db.executescript("""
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

    def observe(self, stream, sensory, sensors, target, emitted):
        prior = self.recent.get(stream)
        active = list(dict.fromkeys(sensory))[:self.budget]
        nodes = ['sense/' + str(name) for name in active]
        signals = []
        error = None
        if prior:
            if target and prior['forecast']:
                error = int(prior['forecast'] != target)
                signals.append('prediction/missed' if error else 'prediction/matched')
            for index, (old, new) in enumerate(zip(prior['sensors'], sensors)):
                direction = (new > old) - (new < old)
                signals.append(f'delta/{index}/{direction}')
        if emitted:
            signals.insert(0, 'output/' + emitted)
        nodes = list(dict.fromkeys(signals[:self.budget] + nodes))
        with self.db:
            if target and prior:
                for node in prior['nodes']:
                    self.db.execute("""INSERT INTO pathway_votes VALUES (?,?,1)
                        ON CONFLICT(node,target) DO UPDATE SET hits=hits+1""", (node, target))
                for node, guess in prior['guesses'].items():
                    gain = int(guess == target) - int(prior['baseline'] == target)
                    self.db.execute("""INSERT INTO pathway_quality VALUES (?,?,1)
                        ON CONFLICT(node) DO UPDATE SET gain=gain+excluded.gain,trials=trials+1""",
                                    (node, gain))
                    if node.startswith('pair/'):
                        self.db.execute('''UPDATE pathway_pairs SET utility=(
                            SELECT 1.0*gain/(trials+1) FROM pathway_quality WHERE node=?)
                            WHERE id=?''', (node, int(node.split('/')[1])))
                self.db.execute("""INSERT INTO pathway_votes VALUES ('prior',?,1)
                    ON CONFLICT(node,target) DO UPDATE SET hits=hits+1""", (target,))

            # Only locally connected pairs can activate. Repeated passes permit composition.
            active_set = set(nodes)
            for left in nodes:
                if len(nodes) >= 3*self.budget:
                    break
                retained = self.db.execute('''SELECT id,b FROM pathway_pairs WHERE a=?
                    ORDER BY utility DESC,id DESC LIMIT ?''', (left, self.budget))
                recent = self.db.execute('''SELECT id,b FROM pathway_pairs WHERE a=?
                    ORDER BY id DESC LIMIT 1''', (left,)).fetchall()
                for ident, right in [*recent, *retained]:
                    name = f'pair/{ident}'
                    if right in active_set and name not in active_set:
                        active_set.add(name)
                        nodes.append(name)
                        if len(nodes) >= 3*self.budget:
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
                    votes[best] += quality[0] / (quality[1] + 1) / math.sqrt(1 + node.startswith('pair/'))
        ranking = votes.most_common(2)
        forecast = ranking[0][0] if ranking and (len(ranking) == 1 or ranking[0][1] > ranking[1][1]) else None
        total_weight = sum(votes.values())
        first_weight = ranking[0][1] if ranking else 0.
        second_weight = ranking[1][1] if len(ranking) > 1 else 0.
        # Unit prior mass keeps a single weak vote from forcing an emission.
        score = first_weight / (1 + total_weight)
        margin = (first_weight - second_weight) / (1 + total_weight)
        if target and prior and (error or prior['forecast'] is None):
            self.replay.append(prior['nodes'])
        self.recent[stream] = dict(nodes=nodes, guesses=guesses, baseline=baseline,
                                   forecast=forecast, sensors=tuple(sensors))
        self.recent.move_to_end(stream)
        if len(self.recent) > self.streams:
            self.recent.popitem(last=False)
        return dict(forecast=forecast, score=score, margin=margin, error=error, active=len(nodes),
                    simulated_reply=self.best('output/' + forecast) if forecast else None,
                    contributors=[n for n in nodes if guesses.get(n) == forecast and n in supporters],
                    pending_replay=len(self.replay))

    def best(self, node):
        row = self.db.execute('SELECT target FROM pathway_votes WHERE node=? ORDER BY hits DESC,target LIMIT 1',
                              (node,)).fetchone()
        return row[0] if row else None

    def status(self):
        def count(table):
            return self.db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
        return dict(definitions=count('pathway_pairs'), associations=count('pathway_votes'),
                    scored_nodes=count('pathway_quality'), working_streams=len(self.recent),
                    replay_pending=len(self.replay), proposal_budget=self.budget)

    def emitted(self, stream, text):
        # Only actual emissions can teach the model what tends to follow its output.
        self.recent[stream]['nodes'].append('output/' + text)

    def dream(self):
        """Propose conjunctions from one real episode. Future observations score them."""
        if not self.replay:
            return 0
        nodes = self.replay.pop()
        # Rotate proposal order across episodes to give different operands access to the budget.
        self.cursor += 1
        start = self.cursor % max(1, len(nodes))
        ordered = nodes[start:] + nodes[:start]
        with self.db:
            before = self.db.total_changes
            for pair in islice(combinations(ordered, 2), self.budget):
                self.db.execute('INSERT OR IGNORE INTO pathway_pairs(a,b) VALUES (?,?)', sorted(pair))
            return self.db.total_changes - before

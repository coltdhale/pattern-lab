"""Bounded planning over observed transitions and rewarded action sequences."""
from collections import deque
import json
import math


class LiveWorld:
    def __init__(self, db, budget=32, discount=.9):
        self.db = db
        self.budget = budget
        self.discount = discount
        db.executescript("""
            CREATE TABLE IF NOT EXISTS live_moves (
                scope TEXT, state TEXT, action TEXT, visits INTEGER, rated INTEGER,
                value REAL, error REAL, progress REAL, mean REAL, advantage REAL, PRIMARY KEY(scope,state,action));
            CREATE TABLE IF NOT EXISTS live_edges (
                scope TEXT, state TEXT, action TEXT, successor TEXT, support REAL,
                PRIMARY KEY(scope,state,action,successor));
            CREATE INDEX IF NOT EXISTS live_edges_by_support ON live_edges(scope,state,action,support DESC);
            CREATE TABLE IF NOT EXISTS live_skills (
                id INTEGER PRIMARY KEY, scope TEXT, state TEXT, action TEXT,
                successor TEXT, child INTEGER, successes INTEGER, failures INTEGER,
                UNIQUE(scope,state,action,successor,child));
            CREATE TABLE IF NOT EXISTS live_alternatives (
                scope TEXT, state TEXT, action TEXT, estimate REAL, origin INTEGER,
                PRIMARY KEY(scope,state));
            CREATE TABLE IF NOT EXISTS live_reflection (
                decision_id INTEGER PRIMARY KEY, priority REAL);
            CREATE INDEX IF NOT EXISTS live_reflection_priority ON live_reflection(priority DESC);
        """)

    def visit(self, scope, state, action):
        self.db.execute("""INSERT INTO live_moves VALUES (?,?,?,1,0,0,0,0,0,0)
            ON CONFLICT(scope,state,action) DO UPDATE SET visits=visits+1""",
                        (scope, state, action))

    def link(self, previous, successor):
        key = previous['scope'], previous['state'], previous['action']
        self.db.execute("""UPDATE live_edges SET support=.95*support
            WHERE scope=? AND state=? AND action=?""", key)
        self.db.execute("""INSERT INTO live_edges VALUES (?,?,?,?,1)
            ON CONFLICT(scope,state,action,successor) DO UPDATE SET support=support+1""",
                        (*key, successor))

    def rate(self, scope, state, action, reward, prediction):
        key = scope, state, action
        recent, rated, prior_error, mean = self.db.execute("""SELECT value,rated,error,mean FROM live_moves
            WHERE scope=? AND state=? AND action=?""", key).fetchone()
        # Compare the slow and fast hypotheses saved at decision time, even for late feedback.
        advantage = (prediction['mean'] - reward)**2 - (prediction['recent'] - reward)**2
        error = abs(reward - prediction['value'])
        progress = prior_error - error if rated else 0.
        rate = max(1 / (rated + 1), abs(reward - recent) / 2)
        self.db.execute("""UPDATE live_moves SET rated=rated+1,value=?,error=?,
            progress=.8*progress+.2*?,mean=?,advantage=.95*advantage+?
            WHERE scope=? AND state=? AND action=?""",
                        (recent + rate * (reward - recent), error, progress,
                         mean + (reward-mean)/(rated+1), advantage, *key))
        return error, progress

    def skills(self, scope, state):
        return self.db.execute("""SELECT id,action,successor,child,successes,failures
            FROM live_skills WHERE scope=? AND state=?
            ORDER BY successes-failures DESC,id LIMIT ?""", (scope, state, self.budget)).fetchall()

    def consolidate(self, scope, history):
        # Every suffix is a reusable subgoal. A child of zero ends the sequence.
        child = 0
        successor = ''
        for state, action in reversed(history):
            key = scope, state, action, successor, child
            self.db.execute("""INSERT INTO live_skills(scope,state,action,successor,child,successes,failures)
                VALUES (?,?,?,?,?,1,0) ON CONFLICT(scope,state,action,successor,child)
                DO UPDATE SET successes=successes+1""", key)
            child = self.db.execute("""SELECT id FROM live_skills
                WHERE scope=? AND state=? AND action=? AND successor=? AND child=?""", key).fetchone()[0]
            successor = state
        return child

    def simulate(self, scope, state, actions):
        """Collect a local graph, then back up expected returns without recording visits."""
        frontier = deque([state])
        discovered = {state}
        graph = {}
        remaining = self.budget
        while frontier and remaining:
            current = frontier.popleft()
            rows = self.db.execute("""SELECT action,visits,rated,value,progress,mean,advantage FROM live_moves
                WHERE scope=? AND state=? ORDER BY visits DESC,action LIMIT ?""",
                                   (scope, current, remaining)).fetchall()
            graph[current] = {}
            for action, visits, rated, recent, progress, mean, advantage in rows:
                if current == state and action not in actions:
                    continue
                remaining -= 1
                outcomes = self.db.execute("""SELECT successor,support FROM live_edges
                    WHERE scope=? AND state=? AND action=? ORDER BY support DESC,successor LIMIT ?""",
                                           (scope, current, action, self.budget)).fetchall()
                total = sum(weight for _, weight in outcomes)
                distribution = {next_state: weight / (1 + total) for next_state, weight in outcomes}
                graph[current][action] = dict(visits=visits, rated=rated, recent=recent, mean=mean,
                                              value=recent if advantage > 0 else mean,
                                              progress=progress, outcomes=distribution)
                for next_state in distribution:
                    if next_state not in discovered and len(discovered) < self.budget:
                        discovered.add(next_state)
                        frontier.append(next_state)

        # A rated action is a local payoff. Propagate it back through unrated steps.
        returns = {}
        for _ in range(len(graph)):
            updated = {}
            for origin, moves in graph.items():
                for move in moves.values():
                    future = sum(p * returns.get(dest, 0.) for dest, p in move['outcomes'].items())
                    move['estimate'] = move['value'] if move['rated'] else self.discount * future
                updated[origin] = max((m['estimate'] for m in moves.values()), default=0.)
            returns = updated
        return graph[state]

    def plan(self, scope, state, actions, credit, rng, continuation):
        moves = self.simulate(scope, state, actions)
        alternative = self.db.execute("""SELECT action,origin FROM live_alternatives
            WHERE scope=? AND state=?""", (scope, state)).fetchone()
        skills = {}
        for ident, action, successor, child, hits, misses in self.skills(scope, state):
            if hits > misses and action in actions:
                if action not in skills or ident == continuation:
                    skills[action] = (ident, successor, child, (hits-misses)/(hits+misses+2))
        visits = sum(move['visits'] for move in moves.values())
        scores = {}
        for action in actions:
            move = moves.get(action, {})
            seen = move.get('visits', 0)
            estimate = move.get('estimate', 0.)
            confidence = move.get('rated', 0)
            if confidence:
                value = (confidence * estimate + credit[action]) / (1 + confidence)
            else:
                value = max(-1., min(1., estimate + credit[action]))
            exploration = math.sqrt(math.log(2 + visits)/(1 + seen))
            progress = max(0., move.get('progress', 0.))
            skill = skills.get(action)
            # Skills and imagined alternatives can guide exploration until real evidence arrives.
            bonus = skill[3] / (1 + confidence) if skill else 0.
            if skill and skill[0] == continuation:
                bonus += skill[3] / (1 + seen)
            if alternative and alternative[0] == action:
                bonus += 1 / (1 + seen)
            scores[action] = dict(score=value + exploration + progress + bonus, value=value,
                                  mean=move.get('mean', 0.), recent=move.get('recent', 0.),
                                  alternative_from=alternative[1] if alternative and alternative[0] == action else None,
                                  exploration=exploration, progress=progress, skill=skill,
                                  outcomes=move.get('outcomes', {}))
        highest = max(entry['score'] for entry in scores.values())
        chosen = rng.choice([action for action in actions if scores[action]['score'] == highest])
        self.db.execute('DELETE FROM live_alternatives WHERE scope=? AND state=?', (scope, state))
        return chosen, scores

    def dream(self):
        """Reconsider an observed failure using current transitions, without awarding credit."""
        with self.db:
            row = self.db.execute("""SELECT d.id,d.scope,d.state,d.action,d.options
                FROM live_reflection r JOIN live_decisions d ON d.id=r.decision_id
                ORDER BY r.priority DESC,r.decision_id LIMIT 1""").fetchone()
            if not row:
                return None
            ident, scope, state, failed, options = row
            others = [a for a in json.loads(options) if a != failed]
            estimates = self.simulate(scope, state, others)
            alternative = max(others, key=lambda a: estimates.get(a, {}).get('estimate', 0.))
            estimate = estimates.get(alternative, {}).get('estimate', 0.)
            self.db.execute('INSERT OR REPLACE INTO live_alternatives VALUES (?,?,?,?,?)',
                            (scope, state, alternative, estimate, ident))
            self.db.execute('DELETE FROM live_reflection WHERE decision_id=?', (ident,))
            return dict(decision_id=ident, hypothetical_action=alternative, estimated_value=estimate)

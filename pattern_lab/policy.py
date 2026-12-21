"""Small, bounded action-value models for the simulated room."""
from collections import Counter
from dataclasses import asdict, dataclass
from contextlib import nullcontext
import json
import random

from .sensory_lab import SensoryLab
from .hierarchy import Hierarchy
from .world import MARK_CENTERS


@dataclass(frozen=True)
class Decision:
    action: str
    values: dict[str, float]
    probability: float
    explored: bool


def select_action(actions, values, rng, exploration, learn):
    best_value = max(values.values())
    best = [action for action in actions if values[action] == best_value]
    epsilon = exploration if learn else 0.
    explored = learn and rng.random() < epsilon
    if explored:
        action = rng.choice(actions)
    elif learn:
        action = rng.choice(best)
    else:
        action = best[0]
    probability = epsilon / len(actions)
    if action in best:
        probability += (1 - epsilon) / (len(best) if learn else 1)
    return Decision(action, values, probability, explored)


class ActionValues:
    """SARSA with replacing eligibility traces and bounded learned contexts.

    Joint contexts are learned state detectors assembled from existing model
    IDs. Independent and frequency modes provide simpler comparison policies.
    Only the environment's actual reward for the selected action is used.
    """

    def __init__(self, actions, seed=0, representation='joint', max_models=512,
                 learning_rate=.2, discount=.9, trace_decay=.7, exploration=.2):
        if representation not in ('joint', 'independent', 'frequency', 'factorized'):
            raise ValueError('unknown action representation')
        self.actions = tuple(actions)
        self.representation = representation
        self.max_models = max_models
        self.rate = learning_rate
        self.discount = discount
        self.trace_decay = trace_decay
        self.exploration = exploration
        self.rng = random.Random(seed)
        self.weights = {}
        self.traces = {}
        self.updates = 0
        self.capacity_skips = 0

    def keys(self, state):
        if self.representation == 'factorized':
            # The adapter marks observable fields explicitly. Pairing fields gives
            # the policy shared state fragments without assuming a task phase.
            from itertools import combinations
            fields = tuple(state)
            pairs = tuple(combinations(fields, 2))
            return tuple((field,) for field in fields) + pairs
        if self.representation == 'frequency':
            return (('all',),)
        if self.representation == 'independent':
            return tuple((name,) for name in state)
        return (tuple(state),)

    def values(self, state):
        keys = self.keys(state)
        return {action: sum(self.weights.get(key, {}).get(action, 0.) for key in keys) / len(keys)
                for action in self.actions}

    def choose(self, state, learn=True):
        return select_action(self.actions, self.values(state), self.rng, self.exploration, learn)

    def update(self, state, action, reward, next_state=None, next_action=None):
        current = self.values(state)[action]
        future = self.values(next_state)[next_action] if next_state is not None else 0.
        error = reward + self.discount * future - current
        for key in self.keys(state):
            if key not in self.weights:
                if len(self.weights) >= self.max_models:
                    self.capacity_skips += 1
                    continue
                self.weights[key] = {name: 0. for name in self.actions}
            self.traces[key, action] = 1.
        for (key, name), eligibility in list(self.traces.items()):
            self.weights[key][name] += self.rate * error * eligibility
            remaining = eligibility * self.discount * self.trace_decay
            if next_state is None or remaining < .001:
                del self.traces[key, name]
            else:
                self.traces[key, name] = remaining
        self.updates += 1
        return error

    def snapshot(self):
        if self.traces:
            raise ValueError('checkpoint at an episode boundary')
        return {
            'kind': 'action_values',
            'actions': self.actions, 'representation': self.representation,
            'max_models': self.max_models, 'learning_rate': self.rate,
            'discount': self.discount, 'trace_decay': self.trace_decay,
            'exploration': self.exploration, 'rng_state': self.rng.getstate(),
            'weights': [[key, values.copy()] for key, values in self.weights.items()],
            'updates': self.updates, 'capacity_skips': self.capacity_skips,
        }

    @classmethod
    def restore(cls, state):
        fields = ('actions', 'representation', 'max_models', 'learning_rate',
                  'discount', 'trace_decay', 'exploration')
        policy = cls(**{name: state[name] for name in fields})
        version, internal, gaussian = state['rng_state']
        policy.rng.setstate((version, tuple(internal), gaussian))
        policy.weights = {tuple(keys): values.copy() for keys, values in state['weights']}
        policy.updates = state['updates']
        policy.capacity_skips = state['capacity_skips']
        return policy


class RewardChoiceGraph:
    """Discover combinations that predict whether an executed choice succeeds.

    Each choice has its own hierarchy. Training observes only the terminal
    reward of the selected choice. Promotion, confirmation and retirement
    use the existing developmental hierarchy instead of a fixed joint state.
    This policy is limited to complete-cue, one-decision room episodes.
    """

    def __init__(self, seed=0, exploration=.3):
        self.actions = ('left', 'right')
        self.rng = random.Random(seed)
        self.exploration = exploration
        self.models = {action: Hierarchy(minimum=8, gain=1.5, limit=64, seed=seed + i)
                       for i, action in enumerate(self.actions)}
        self.disabled = False
        self.traces = {}

    def values(self, state):
        return {action: graph.predict(state, disabled=frozenset(graph.definitions)
                                      if self.disabled else frozenset())[0]
                for action, graph in self.models.items()}

    def choose(self, state, learn=True):
        return select_action(self.actions, self.values(state), self.rng, self.exploration, learn)

    def update(self, state, action, reward, next_state=None, next_action=None):
        if next_state is not None:
            raise ValueError('reward hierarchy requires a terminal choice')
        graph = self.models[action]
        error = float(reward > 0) - graph.predict(state)[0]
        graph.learn(state, int(reward > 0))
        return error

    def snapshot(self):
        return {'kind': 'reward_hierarchy', 'exploration': self.exploration,
                'rng_state': self.rng.getstate(),
                'models': {name: graph.snapshot() for name, graph in self.models.items()}}

    @classmethod
    def restore(cls, state):
        policy = cls(exploration=state['exploration'])
        version, internal, gaussian = state['rng_state']
        policy.rng.setstate((version, tuple(internal), gaussian))
        policy.models = {name: Hierarchy.restore(data) for name, data in state['models'].items()}
        return policy


class RoomAgent:
    """Connect the existing developmental sensory graph to room action values.

    The room has a known sensor layout: two glyph regions and one position
    reading. This adapter picks the center patch IDs of those regions and
    retains the most recent text activations for the bounded episode. It does
    not receive the evaluator's target identity or the hidden control mapping.
    """

    def __init__(self, db, actions, seed=0, representation='joint'):
        self.db = db
        self.sensory = SensoryLab(db)
        self.policy = (RewardChoiceGraph(seed) if representation == 'hierarchy'
                       else ActionValues(actions, seed, representation))
        self.episodes = 0
        self.memory = ()
        self.state = None
        db.execute('CREATE TABLE IF NOT EXISTS room_policy (id INTEGER PRIMARY KEY CHECK(id=1), state TEXT NOT NULL)')
        db.commit()

    def begin(self):
        self.memory = ()
        self.state = None
        self.sensory.temporal.reset_stream('room')
        self.policy.traces.clear()

    def observe(self, frames, *, learn=True, mask_cue=False):
        for frame in frames:
            # A masked cue is omitted from the sensory stream entirely.
            if mask_cue and frame.text is not None and frame.image is None:
                continue
            result = self.sensory.observe(frame.image, frame.text, frame.sensors,
                                          stream='room', learn=learn, checkpoint=False)
            if frame.text is not None:
                self.memory = tuple(sorted({item['model_id'] for item in result['occurrences']
                                            if item['channel'] == 'text'}))[:8]
            if frame.image is None:
                continue
            vision = {tuple(item['region']): item['model_id'] for item in result['occurrences']
                      if item['channel'] == 'vision'}
            position = next((item['model_id'] for item in result['occurrences']
                             if item['channel'] == 'sensor' and item['region'] == [0]), 'unknown')
            self.state = tuple([
                'left:' + vision.get(MARK_CENTERS[0], 'unknown'),
                'right:' + vision.get(MARK_CENTERS[1], 'unknown'),
                'position:' + position,
                *('memory:' + name for name in self.memory),
            ])
        if self.state is None:
            raise ValueError('room has not presented a decision frame')
        return self.state

    def checkpoint(self, *, commit=True):
        state = {'version': 1, 'episodes': self.episodes,
                 'policy': self.policy.snapshot()}
        with (self.db if commit else nullcontext()):
            self.sensory.checkpoint()
            self.db.execute('INSERT INTO room_policy VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET state=excluded.state',
                            (json.dumps(state),))

    @classmethod
    def load(cls, db):
        row = db.execute('SELECT state FROM room_policy WHERE id=1').fetchone()
        if row is None:
            raise ValueError('no room checkpoint')
        state = json.loads(row[0])
        if state['version'] != 1:
            raise ValueError('unsupported room checkpoint')
        data = state['policy']
        if data['kind'] == 'reward_hierarchy':
            obj = cls(db, ('left', 'right'), representation='hierarchy')
            obj.policy = RewardChoiceGraph.restore(data)
        else:
            obj = cls(db, data['actions'])
            obj.policy = ActionValues.restore(data)
        obj.episodes = state['episodes']
        return obj


def run_episode(world, agent, condition, *, learn=True, mask_cue=False, trace=False):
    """Run a bounded episode, passing only observations and reward to the agent."""
    agent.begin()
    frames = world.reset(condition=condition)
    state = agent.observe(frames, learn=learn, mask_cue=mask_cue)
    decision = agent.policy.choose(state, learn=learn)
    total_reward = 0.
    counts = Counter()
    records = []
    while True:
        transition = world.step(decision.action)
        total_reward += transition.reward
        counts[decision.action] += 1
        if transition.done:
            next_state = next_decision = None
        else:
            next_state = agent.observe(transition.frames, learn=learn, mask_cue=mask_cue)
            next_decision = agent.policy.choose(next_state, learn=learn)
        error = None
        if learn:
            error = agent.policy.update(state, decision.action, transition.reward, next_state,
                                        next_decision.action if next_decision else None)
        if trace:
            records.append({'observations': [asdict(frame) for frame in frames
                                             if not (mask_cue and frame.text is not None)],
                            'state': state, 'action': decision.action,
                            'values': decision.values, 'probability': decision.probability,
                            'explored': decision.explored, 'reward': transition.reward,
                            'td_error': error, 'done': transition.done})
        if transition.done:
            if learn:
                agent.episodes += 1
            return {'success': transition.success, 'steps': world.steps,
                    'reward': round(total_reward, 6), 'actions': dict(counts), 'trace': records}
        state, decision = next_state, next_decision
        frames = transition.frames

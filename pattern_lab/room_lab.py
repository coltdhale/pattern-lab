"""Finite, persisted room batches for the local experiment panel."""
from contextlib import closing
import json
from pathlib import Path
import random
import sqlite3
import threading
from statistics import mean

from .policy import RoomAgent, RewardChoiceGraph, run_episode
from .world import RoomCondition, RoomWorld


class RoomLab:
    modes = ('choice', 'movement', 'hierarchy')
    max_batch = 20

    def __init__(self, db_path, seed=42):
        path = Path(db_path)
        self.directory = path.parent
        self.stem = path.stem
        self.seed = seed
        self.lock = threading.Lock()
        self.cancel_requested = threading.Event()

    def _path(self, mode):
        if mode not in self.modes:
            raise ValueError('unknown experiment mode')
        return self.directory / f'{self.stem}-room-{mode}.sqlite3'

    def _world(self, mode, reverse_controls=False):
        return RoomWorld(self.seed, 'choice' if mode == 'hierarchy' else mode, reverse_controls)

    def _agent(self, db, mode):
        table = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='room_policy'").fetchone()
        if table and db.execute('SELECT 1 FROM room_policy WHERE id=1').fetchone():
            return RoomAgent.load(db)
        return RoomAgent(db, self._world(mode).actions, self.seed,
                         representation='hierarchy' if mode == 'hierarchy' else 'joint')

    def _describe(self, agent):
        if isinstance(agent.policy, RewardChoiceGraph):
            models = [
                {'action': action, 'id': name, 'inputs': list(parts)}
                for action, graph in agent.policy.models.items()
                for name, parts in graph.definitions.items()
            ]
        else:
            models = [{'inputs': list(key), 'values': values} for key, values in agent.policy.weights.items()]
        return {'training_episodes': agent.episodes, 'sensory': agent.sensory.status(),
                'action_models': models, 'action_model_count': len(models)}

    def status(self, mode):
        path = self._path(mode)
        with self.lock:
            if not path.exists():
                return {'mode': mode, 'training_episodes': 0, 'action_models': [],
                        'action_model_count': 0, 'last_run': None}
            with closing(sqlite3.connect(path)) as db:
                agent = self._agent(db, mode)
                exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='room_last_run'").fetchone()
                row = db.execute('SELECT result FROM room_last_run WHERE id=1').fetchone() if exists else None
                return {'mode': mode, **self._describe(agent),
                        'last_run': json.loads(row[0]) if row else None}

    def cancel(self):
        """Stop an active batch at the next complete episode boundary."""
        self.cancel_requested.set()

    def run(self, mode, episodes, *, learn=True, reverse_controls=False, continue_running=None):
        path = self._path(mode)
        if not 1 <= episodes <= self.max_batch:
            raise ValueError(f'episodes must be 1..{self.max_batch}')
        if not self.lock.acquire(blocking=False):
            raise RuntimeError('a room batch is already running')
        try:
            self.cancel_requested.clear()
            with closing(sqlite3.connect(path)) as db:
                agent = self._agent(db, mode)
                world = self._world(mode, reverse_controls)
                results = []
                for offset in range(episodes):
                    if self.cancel_requested.is_set() or (continue_running and not continue_running()):
                        break
                    index = agent.episodes if learn else 100000 + offset
                    rng = random.Random(self.seed + index)
                    condition = RoomCondition(rng.randrange(2), rng.randrange(2),
                                              rng.randrange(1, 4) if mode == 'movement' else 2,
                                              mode == 'choice' and rng.random() < .25)
                    results.append(run_episode(world, agent, condition, learn=learn,
                                               trace=True))
                result = {
                    'requested_episodes': episodes, 'episodes': len(results),
                    'interrupted': len(results) < episodes,
                    'success': sum(row['success'] for row in results),
                    'mean_steps': round(mean(row['steps'] for row in results), 3) if results else None,
                    'mean_reward': round(mean(row['reward'] for row in results), 3) if results else None,
                    'learn': learn, 'reversed': reverse_controls,
                    'last_episode': results[-1] if results else None,
                }
                with db:
                    if learn and results:
                        agent.checkpoint(commit=False)
                    db.execute('CREATE TABLE IF NOT EXISTS room_last_run (id INTEGER PRIMARY KEY CHECK(id=1), result TEXT NOT NULL)')
                    db.execute('INSERT INTO room_last_run VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET result=excluded.result',
                               (json.dumps(result),))
                return {'mode': mode, **self._describe(agent), 'last_run': result}
        finally:
            self.lock.release()

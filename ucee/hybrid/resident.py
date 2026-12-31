"""Disposable replica. The central planner and its routing layer keep the decision."""
import sqlite3
from pattern_lab.live_world import LiveWorld
from pattern_lab.resident_worker import Student
from .adviser import Adviser


class JointPlanner(LiveWorld):
    def __init__(self, db, adviser):
        super().__init__(db)
        self.hybrid = adviser

    def plan(self, *args, research=None, **kwargs):
        hybrid = self.hybrid
        budget = kwargs.get('budget') or self.budget

        class Combined:
            def adjust(self, scores):
                if research:
                    research.adjust(scores)
                if hybrid.pending is not None:
                    hybrid.adjust(scores, budget)

        return super().plan(*args, research=Combined(), **kwargs)


class Replica:
    """One action in flight per synthetic decision stream. No resident data."""
    def __init__(self, candidate, mode, seed):
        self.db = sqlite3.connect(':memory:')
        self.student = Student(self.db, 'relational', discover=True, mixture='active')
        self.adviser = Adviser(candidate, mode)
        decisions = self.student.engine.decisions
        decisions.rng.seed(seed)
        if mode != 'native':
            world = JointPlanner(self.db, self.adviser)
            decisions.world = world
            decisions.episodes.recall = world.recall
            decisions.episodes.skills = world.skill_credit
        self.action = None
        self.step = 0

    async def __aenter__(self):
        await self.student.engine.start()
        return self

    async def __aexit__(self, *exc):
        try:
            await self.student.engine.stop()
        finally:
            self.db.close()

    async def choose(self, x, options):
        self.adviser.prepare(x, options)
        symbols = [f'{label}/{i}/{v}' for label, values in [('input', x), *options.items()]
                   for i, v in enumerate(values)]
        observation = dict(stream='trial', symbols=symbols, actions=list(options), reset_context=True)
        self.step += 1
        answer = await self.student.decide(observation, (self.step, self.step))
        self.action = answer['action']
        if self.action not in options:
            raise RuntimeError('Invalid commitment')
        return self.action

    async def rate(self, success):
        if self.action is None or type(success) is not bool:
            raise ValueError('Expected a single success flag for the issued action')
        await self.student.rate(1. if success else -1., True, success)
        self.adviser.observe(self.action, success)
        self.action = None

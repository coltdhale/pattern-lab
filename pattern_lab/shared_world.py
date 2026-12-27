"""A small shared simulator with sealed observations and simultaneous actions.

This module contains world rules only. The caller owns the learners, their
memories, message generation and the clock.
"""
from copy import deepcopy


class SharedWorld:
    def __init__(self, state):
        self.state = state

    @classmethod
    def create(cls, width=5, height=5):
        if width < 2 or height < 1:
            raise ValueError('World needs at least two positions')
        return cls(dict(width=width, height=height, tick=0,
                        actors={'a': {'position': [0, 0], 'hand': None, 'inbox': []},
                                'b': {'position': [width-1, height-1], 'hand': None, 'inbox': []}},
                        objects={}))

    def snapshot(self):
        return deepcopy(self.state)

    def observe(self, actor):
        if actor not in self.state['actors']:
            raise ValueError('Unknown actor')
        me = self.state['actors'][actor]
        x, y = me['position']
        nearby = {name: list(info['position']) for name, info in self.state['actors'].items()
                  if name != actor and abs(info['position'][0]-x) + abs(info['position'][1]-y) <= 1}
        here = [name for name, position in self.state['objects'].items() if position == me['position']]
        return dict(tick=self.state['tick'], position=list(me['position']), hand=me['hand'],
                    nearby=nearby, here=sorted(here), inbox=deepcopy(me['inbox']))

    def step(self, actions):
        actors = self.state['actors']
        if set(actions) != set(actors):
            raise ValueError('Every actor must supply an action')
        options = {'north': (0,-1), 'south': (0,1), 'west': (-1,0), 'east': (1,0)}
        proposals, messages, interactions = {}, [], {}
        for name, action in actions.items():
            if not isinstance(action, dict) or set(action) - {'move', 'message', 'interact'}:
                raise ValueError('Invalid action')
            move = action.get('move', 'wait')
            message = action.get('message', '')
            interact = action.get('interact', '')
            if (move not in (*options, 'wait') or not isinstance(message, str) or len(message) > 256
                    or not isinstance(interact, str) or len(interact) > 256
                    or (interact and interact != 'drop' and not interact.startswith('take/'))):
                raise ValueError('Invalid move or message')
            interactions[name] = interact
            x, y = actors[name]['position']
            dx, dy = options.get(move, (0,0))
            nx, ny = x+dx, y+dy
            proposals[name] = [nx,ny] if 0 <= nx < self.state['width'] and 0 <= ny < self.state['height'] else [x,y]
            if message:
                messages.append((name, message))
        # A collision or swap leaves both participants in their old positions.
        names = sorted(actors)
        if len(names) == 2:
            a,b = names
            if proposals[a] == proposals[b] or (proposals[a] == actors[b]['position'] and proposals[b] == actors[a]['position']):
                proposals[a], proposals[b] = actors[a]['position'][:], actors[b]['position'][:]
        for name in names:
            actors[name]['position'] = proposals[name]
            actors[name]['inbox'] = [dict(sender=sender, text=text) for sender,text in messages if sender != name]
        # Interactions use the positions after movement, in deterministic order.
        for name in names:
            actor = actors[name]
            action = interactions[name]
            if action == 'drop' and actor['hand'] is not None:
                self.state['objects'][actor['hand']] = list(actor['position'])
                actor['hand'] = None
            elif action.startswith('take/') and actor['hand'] is None:
                item = action[5:]
                if self.state['objects'].get(item) == actor['position']:
                    actor['hand'] = item
                    del self.state['objects'][item]
        self.state['tick'] += 1

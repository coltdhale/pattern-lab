"""Drive two independent resident workers in a shared simulated world."""
from .resident import check_decision


class SharedResidence:
    def __init__(self, world, workers, messages='intact'):
        if set(workers) != set(world.state['actors']):
            raise ValueError('A separate worker is required for each actor')
        if len({id(worker) for worker in workers.values()}) != len(workers):
            raise ValueError('Workers must be independent')
        if messages not in ('intact', 'silent'):
            raise ValueError('Unknown message control')
        self.world, self.workers = world, workers
        self.message_control = messages

    def step(self, active, utc):
        before = {name: self.world.observe(name) for name in self.workers}
        chosen, messages, decisions = {}, {}, {}
        for name, view in before.items():
            # Both received text and visible object names are ordinary inputs.
            # The learner can remain silent or emit a learned reply.
            texts = [message['text'] for message in view['inbox']]
            if not texts and view['here']:
                texts = [' '.join(view['here'])]
            for text in texts:
                result = self.workers[name].call('observe', input=dict(
                    stream='shared-chat', text=text), stamp=[active, utc])
                spoken = check_decision(result, None)
                if spoken.startswith('say/') and len(spoken[4:]) <= 256:
                    messages[name] = spoken[4:]
        for name, worker in self.workers.items():
            view = before[name]
            width, height = self.world.state['width'], self.world.state['height']
            x, y = view['position']
            menu = ['north', 'east', 'south', 'west', 'wait']
            if view['hand'] is not None:
                menu.append('drop')
            else:
                menu.extend('take/'+item for item in view['here'])
            symbols = ['hand/'+(view['hand'] or 'empty')]
            symbols.extend('here/'+item for item in view['here'])
            symbols.extend('near/'+actor for actor in view['nearby'])
            item = dict(stream='playground', symbols=symbols,
                        sensors=[x/max(1,width-1), y/max(1,height-1)], actions=menu)
            decision = worker.call('observe', input=item, stamp=[active, utc])
            action = check_decision(decision, menu)
            chosen[name] = action
            decisions[name] = decision
        actions = {}
        for name, choice in chosen.items():
            entry = {'message': messages.get(name, '') if self.message_control == 'intact' else ''}
            if choice in ('north','east','south','west','wait'):
                entry['move'] = choice
            else:
                entry['interact'] = choice
            actions[name] = entry
        self.world.step(actions)
        result = {}
        for name, worker in self.workers.items():
            after = self.world.observe(name)
            effect = None
            if before[name]['position'] != after['position']:
                effect = ['position', *after['position']]
            elif before[name]['hand'] != after['hand']:
                effect = ['hand', after['hand']]
            feedback = worker.call('experience', effect=effect, task=False, success=None, consequence=None)
            result[name] = dict(before=before[name], decision=decisions[name],
                                after=after, feedback=feedback, sent=messages.get(name, ''),
                                delivered=actions[name]['message'])
        return result

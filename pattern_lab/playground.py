"""Persistent, local simulation. Only the supervisor owns the full map.

Positions are row-major. A door separates two adjacent floor tiles, so
moving through an open door costs the same as moving anywhere else.
"""
from collections import Counter
from .library import reading_actions
from . import farm, body

WIDTH, HEIGHT = 8, 6
ROOMS = ('Garden', 'Library', 'Studio', 'Courtyard')
DIRECTIONS = {'north': -WIDTH, 'east': 1, 'south': WIDTH, 'west': -1}
# A door on each of the four shared walls.
PASSAGES = ((11, 12), (17, 25), (22, 30), (35, 36))
STATIONS = {'read': 6, 'practice': 40, 'listen': 46}
ROUTES = {'Ada': [1, 2, 10, 9], 'Kit': [29, 30, 38, 37]}
HALF_DAY = 90
REQUEST_MOVES = WIDTH * HEIGHT


def room(tile):
    return ROOMS[2 * (tile // WIDTH >= HEIGHT // 2) + (tile % WIDTH >= WIDTH // 2)]


def create():
    return dict(width=WIDTH, height=HEIGHT, rooms=list(ROOMS), stations=STATIONS.copy(),
                doors=[dict(a=a, b=b, open=False) for a,b in PASSAGES],
                items={'rope': 11, 'drum': 15, 'bell': 33, 'box': 44},
                inhabitants={name:dict(tile=route[0], item=item, exchanges=0, chats=0)
                             for (name,route),item in zip(ROUTES.items(), ('harp','toy'))},
                tile=9, hand=None, steps=0, visited=[9], trail=[9], day=1, light=True,
                action=None, detail='', counts={}, last_chat=None, rooms_seen=[room(9)])


class Playground:
    def __init__(self, state, library=None):
        self.s = state
        self.library = library
        if library is not None:
            library.attach(state)

    def advance(self, seconds):
        """Advance the sky and inhabitants from accumulated awake time."""
        if 'body' in self.s:
            body.advance(self.s['body'], seconds)
        if 'farm' in self.s:
            farm.advance(self.s['farm'],seconds,HALF_DAY)
        phase = int(seconds // HALF_DAY)
        self.s.update(day=phase//2 + 1, light=phase%2 == 0)
        for name, actor in self.s['inhabitants'].items():
            route = ROUTES[name]
            actor['tile'] = route[int(seconds // 8) % len(route)] if self.s['light'] else route[0]

    def neighbor(self, direction):
        tile = self.s['tile']
        dst = tile + DIRECTIONS[direction]
        if not 0 <= dst < WIDTH * HEIGHT or abs(tile % WIDTH - dst % WIDTH) > 1:
            return None, None
        if room(tile) == room(dst):
            return dst, None
        for door in self.s['doors']:
            if {tile, dst} == {door['a'], door['b']}:
                return dst, door
        return None, None

    def at_hand(self):
        return next((key for key, pos in self.s['items'].items() if pos == self.s['tile']), None)

    def company(self):
        tile = self.s['tile']
        for name, actor in self.s['inhabitants'].items():
            pos = actor['tile']
            if room(tile) == room(pos) and (pos == tile or abs(pos-tile) in (1, WIDTH)):
                return name
        return None

    def menu(self):
        actions = []
        for direction in DIRECTIONS:
            destination, door = self.neighbor(direction)
            if destination is not None and (not door or door['open']):
                actions.append(direction)
            if door:
                actions.append(('close ' if door['open'] else 'open ') + direction)
        if self.s['hand'] and not self.at_hand():
            actions.append('drop')
        if not self.s['hand'] and self.at_hand():
            actions.append('take')
        if self.company():
            actions.append('talk')
            if self.s['hand']:
                actions.append('trade')
            elif not self.s.get('request') and self.s['items']:
                actions.append('request')
        actions.extend(key for key, tile in STATIONS.items() if tile == self.s['tile'])
        if self.library and room(self.s['tile']) == 'Library':
            actions.extend(reading_actions(self.s))
        if 'farm' in self.s:
            actions.extend(farm.actions(self.s['farm'],str(self.s['tile'])))
        if self.s.get('body', {}).get('mode') == 'garden':
            # Access to the shared store is local. An empty store or a full
            # digestive tract does not remove the opportunity to attempt it.
            if str(self.s['tile']) in self.s['farm']['beds']:
                actions.append('consume')
        elif 'body' in self.s and (self.s['hand'] is not None or
                                 'load_seed' in self.s['body'] and self.at_hand() is not None):
            actions.append('consume')
        return actions + ['review', 'wait']

    def observation(self, *, extended=True):
        s = self.s
        tile = s['tile']
        x, y = tile % WIDTH, tile // WIDTH
        # The local image marks objects and other inhabitants within this
        # room. It sees one tile in darkness and two during daylight.
        radius = 2 if s['light'] else 1
        grid = [['.']*5 for _ in range(5)]
        for pos in [*s['items'].values(), *STATIONS.values(),
                    *(a['tile'] for a in s['inhabitants'].values())]:
            dx, dy = pos % WIDTH - x, pos // WIDTH - y
            if room(pos) == room(tile) and max(abs(dx),abs(dy)) <= radius:
                grid[dy+2][dx+2] = '#'
        symbols = [room(tile), 'day' if s['light'] else 'night',
                   'hand/' + (s['hand'] or 'empty'), 'here/' + (self.at_hand() or 'empty')]
        if self.company():
            symbols.append('near/' + self.company())
        if 'farm' in s:
            symbols.extend(farm.symbols(s['farm'],str(tile)))
        if self.library and room(tile) == 'Library' and s['library']['current']:
            symbols.append('book/' + s['library']['current'])
        sensors = [x/(WIDTH-1),y/(HEIGHT-1),float(s['light'])]
        if 'body' in s:
            sensors.extend(body.readings(s['body'], extended))
        inputs = dict(stream='playground', sensors=sensors,
                      symbols=symbols, image='\n'.join(map(''.join, grid)), actions=self.menu())
        request = s.get('request')
        if request:
            symbols.extend(['recipient/'+request['name'], 'wanted/'+request['item']])
            inputs['goal'] = 'delivery'
        return inputs

    def act(self, action):
        """Return a visible effect for the learner to compare with past effects."""
        if action not in self.menu():
            raise ValueError('Impossible playground action')
        s = self.s
        tile = s['tile']
        name = self.company()
        effect = None
        request = s.get('request')
        s['delivery'] = None
        self.consequence = None
        physical = s.get('body')
        if physical and physical.get('effort') and physical['effort']['action'] != action:
            physical['effort'] = None
        if 'farm' in s and action in farm.actions(s['farm'],str(tile)):
            effect, detail, self.consequence = farm.interact(s['farm'],str(tile),action,s['steps']+1)
        elif (action in DIRECTIONS and physical and s['hand'] and
              not body.work(physical, action, s['hand'], carrying=True)):
            detail = 'Still moving the load'
        elif action in DIRECTIONS:
            pos, _ = self.neighbor(action)
            if 'farm' in s:
                plot = s['farm']['beds'].get(str(tile))
                if plot and plot['planted']:
                    plot['away'] = True
            s['tile'] = pos
            s['trail'] = (s['trail'] + [pos])[-12:]
            if pos not in s['visited']:
                s['visited'].append(pos)
            if room(pos) not in s['rooms_seen']:
                s['rooms_seen'].append(room(pos))
            effect = ['position', pos % WIDTH, pos // WIDTH]
            detail = f'{room(pos)} · tile {pos+1}'
        elif self.library and action in reading_actions(s):
            page = self.library.read(s, action)
            desk = s['library']
            book = desk['current']
            if page:
                effect = ['reading', book, desk['page']]
                detail = f"{desk['catalog'][book]['title']} · page {desk['page']}"
            else:
                detail = 'No match in this book'
        elif action.startswith(('open ', 'close ')):
            verb, direction = action.split()
            dst, door = self.neighbor(direction)
            door['open'] = verb == 'open'
            effect = ['door', door['a'], door['b'], door['open']]
            detail = f"Door to {room(dst)} " + ('opened' if door['open'] else 'closed')
        elif action == 'consume' and physical and physical.get('mode') == 'garden':
            consumed = body.ingest(s)
            effect = ['consume', 'portion'] if consumed else None
            detail = 'Consumed one portion' if consumed else 'No portion transferred'
        elif action == 'consume' and 'body' in s:
            material = s['hand'] or self.at_hand()
            consumed = body.consume(s['body'], material)
            effect = ['consume', material] if consumed else None
            detail = 'Consumed material' if consumed else 'Nothing available'
        elif action == 'take' and physical and not body.work(physical, action, self.at_hand()):
            detail = 'Still lifting' if physical.get('effort') else 'Attempted to lift; object stayed in place'
        elif action == 'take':
            item = self.at_hand()
            s['hand'] = item
            del s['items'][item]
            effect = ['holding',item]
            detail = f'Picked up the {item}'
        elif action == 'drop':
            item = s['hand']
            s['items'][item] = tile
            s['hand'] = None
            effect = ['placed',item,tile]
            detail = f'Left the {item} in the {room(tile)}'
        elif action == 'request':
            items = sorted(s['items'])
            item = items[s['steps'] % len(items)]
            s['request'] = dict(name=name, item=item, due=s['steps']+1+REQUEST_MOVES)
            effect = ['requested', name, item]
            detail = f'{name} asked for the {item}'
        elif action == 'trade':
            actor = s['inhabitants'][name]
            actor['item'], s['hand'] = s['hand'], actor['item']
            actor['exchanges'] += 1
            effect = ['exchange',name,actor['item'],s['hand']]
            detail = f"Gave {name} the {actor['item']} for the {s['hand']}"
        elif action == 'talk':
            actor = s['inhabitants'][name]
            actor['chats'] += 1
            effect = ['heard',name,actor['item']]
            detail = f'Approached {name}'
        elif action == 'wait':
            detail = 'Stayed in place'
        else:
            effect = ['activity',action]
            detail = 'Chose ' + action
        if physical and physical.get('mode') == 'garden' and (
                action == 'take' or action in DIRECTIONS and s['hand']):
            physical['attempts'] += 1
            physical['completed' if effect else 'delayed'] += 1
        counts = Counter(s['counts'])
        counts[action] += 1
        if request:
            delivered = action == 'trade' and name == request['name']
            if delivered or s['steps']+1 >= request['due']:
                success = delivered and s['inhabitants'][name]['item'] == request['item']
                s['delivery'] = success
                s['last_request'] = dict(request, success=success, ended=s['steps']+1)
                s['request'] = None
                detail += ' · ' + ('Delivered' if success else 'Wrong item' if delivered else 'Request expired')
        s.update(steps=s['steps']+1, action=action, detail=detail, counts=dict(counts))
        return effect

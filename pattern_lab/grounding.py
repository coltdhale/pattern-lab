"""Bounded online grounding of horizontally arranged binary objects."""
from collections import Counter
from dataclasses import dataclass, field, asdict
from functools import lru_cache
from .models import normalize_grid


def raster(image):
    return tuple(''.join('#' if p else '.' for p in row) for row in normalize_grid(image))


def crop(rows):
    points = [(x, y) for y, row in enumerate(rows) for x, pixel in enumerate(row) if pixel == '#']
    if not points:
        return ()
    xs, ys = zip(*points)
    return tuple(row[min(xs):max(xs)+1] for row in rows[min(ys):max(ys)+1])


@dataclass
class Grounding:
    rows: list = field(default_factory=list)
    shapes: list = field(default_factory=list)
    names: list = field(default_factory=list)
    conventions: dict = field(default_factory=dict)

    def snapshot(self):
        return asdict(self)

    def parse(self, image, disabled=()):
        grid = raster(image)
        width = len(grid[0])
        filled = {x for row in grid for x, p in enumerate(row) if p == '#'}
        variants = []
        for i, shape in enumerate(self.shapes):
            if f'g{i}' in disabled or any(f'r{r}' in disabled for r in shape):
                continue
            raw = [self.rows[r] for r in shape]
            for scale in (1, 2):
                variant = tuple(''.join(ch * scale for ch in row) for row in raw for _ in range(scale))
                variants.append((i, variant))

        @lru_cache(None)
        def slab(x, w):
            rows = tuple(row[x:x+w] for row in grid)
            active = [y for y, row in enumerate(rows) if '#' in row]
            return (rows[active[0]:active[-1]+1], active[0]) if active else ((), 0)

        @lru_cache(None)
        def match(x):
            while x < width and x not in filled:
                x += 1
            if x == width:
                return [()]
            solutions = []
            for i, variant in variants:
                w = len(variant[0])
                pixels, y = slab(x, w)
                if pixels == variant:
                    for tail in match(x+w):
                        solutions.append(((i, x, y, w),) + tail)
                        if len(solutions) == 2:
                            return solutions
            return solutions

        paths = match(0)
        return paths[0] if len(paths) == 1 else ()

    def word(self, i):
        top = Counter(self.names[i]).most_common(2)
        if top and (len(top) == 1 or top[0][1] > top[1][1]):
            return top[0][0]

    def decision(self, image, cue=None, disabled=()):
        path = self.parse(image, disabled)
        words = [self.word(i) for i, *_ in path]
        evidence = [{'shape': f'g{i}', 'rows': [f'r{r}' for r in self.shapes[i]],
                     'x': x, 'y': y, 'width': w} for i, x, y, w in path]
        result = {'action': 'wait', 'text': None, 'evidence': evidence}
        if not words or None in words:
            return result
        if cue is not None:
            if words.count(cue) == 1:
                result.update(action='select', x=path[words.index(cue)][1])
            return result
        if len(words) > 1:
            prefs = Counter(self.conventions).most_common(2)
            if not prefs or (len(prefs) == 2 and prefs[0][1] == prefs[1][1]):
                return result
            rule = prefs[0][0]
            if rule[0] == '-':
                words.reverse()
            message = rule[1:].join(words)
        else:
            message = words[0]
        result.update(action='emit', text=message)
        return result

    def teach(self, image, text):
        if not text or len(text) > 256:
            return
        path = self.parse(image)
        if len(path) == 2:
            words = [self.word(i) for i, *_ in path]
            if all(words) and words[0] != words[1]:
                for sign, (a, b) in zip('+-', (words, words[::-1])):
                    if len(text) >= len(a)+len(b) and text.startswith(a) and text.endswith(b):
                        key = sign + text[len(a):-len(b)]
                        if key in self.conventions or len(self.conventions) < 32:
                            self.conventions[key] = self.conventions.get(key, 0)+1
            return
        if len(path) > 2:
            return
        if path:
            i = path[0][0]
        else:
            pixels = crop(raster(image))
            if not pixels or len(pixels) > 12 or len(pixels[0]) > 12 or len(self.shapes) >= 64:
                return
            if len(set(self.rows) | set(pixels)) > 128:
                return
            for row in pixels:
                if row not in self.rows:
                    self.rows.append(row)
            i = len(self.shapes)
            self.shapes.append([self.rows.index(row) for row in pixels])
            self.names.append({})
        counts = self.names[i]
        if text in counts or len(counts) < 16:
            counts[text] = counts.get(text, 0)+1

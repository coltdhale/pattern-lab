"""Matched frozen comparator with the learned row references expanded to pixels."""
from functools import lru_cache
from pattern_lab.grounding import Grounding, raster


class FlatControl(Grounding):
    def __init__(self, graph):
        super().__init__(**graph.snapshot())
        self.templates = []
        for i, shape in enumerate(self.shapes):
            pixels = [self.rows[r] for r in shape]
            for scale in (1, 2):
                flat = tuple(''.join(c * scale for c in row) for row in pixels for _ in range(scale))
                self.templates.append((flat, i))

    def parse(self, image, disabled=()):
        grid = raster(image)
        width = len(grid[0])

        @lru_cache(None)
        def cover(x):
            if x == width:
                return [()]
            if all(row[x] == '.' for row in grid):
                return cover(x+1)
            options = []
            for template, i in self.templates:
                w = len(template[0])
                if x+w > width:
                    continue
                part = [row[x:x+w] for row in grid]
                ink = [y for y,row in enumerate(part) if '#' in row]
                if not ink or tuple(part[ink[0]:ink[-1]+1]) != template:
                    continue
                for tail in cover(x+w):
                    options.append(((i,x,ink[0],w),)+tail)
                    if len(options) == 2:
                        return options
            return options
        paths = cover(0)
        return paths[0] if len(paths) == 1 else ()

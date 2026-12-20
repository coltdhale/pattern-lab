"""Experimental grounded description using learned visual prototypes.

The adapter segments objects by blank columns and receives word boundaries from
whitespace. These assumptions are deliberately exposed for controlled trials.
"""
from collections import Counter, defaultdict
from .development import DevelopmentLab


def regions(image):
    rows = image.splitlines()
    if not rows or len({len(row) for row in rows}) != 1:
        raise ValueError('expected rectangular image')
    occupied = [any(row[x] == '#' for row in rows) for x in range(len(rows[0]))]
    spans, start = [], None
    for x, on in enumerate(occupied + [False]):
        if on and start is None:
            start = x
        elif not on and start is not None:
            spans.append((start, x))
            start = None
    result = []
    for left, right in spans:
        active_rows = [y for y, row in enumerate(rows) if '#' in row[left:right]]
        top, bottom = min(active_rows), max(active_rows) + 1
        cells = [int(c == '#') for row in rows[top:bottom] for c in row[left:right]]
        if len(cells) != 9:
            return []
        result.append((left, cells))
    return result


class GroundedDescriptions:
    def __init__(self):
        self.models = DevelopmentLab(threshold=1.0)
        self.links = defaultdict(Counter)
        self.orders = Counter()

    def observe(self, image, text):
        chunks = text.split()
        found = regions(image)
        if len(chunks) != len(found):
            return
        ids = [self.models.encode('vision', cells) for _, cells in found]
        if len(ids) == 1:
            self.links[ids[0]][chunks[0]] += 1
        else:
            # Update order evidence only when singleton links already identify both.
            named = [self.name(i) for i in ids]
            if all(named) and len(set(named)) == len(named):
                if chunks == named:
                    self.orders['forward'] += 1
                if chunks == list(reversed(named)):
                    self.orders['reverse'] += 1

    def name(self, model_id):
        counts = self.links.get(model_id)
        return counts.most_common(1)[0][0] if counts else None

    def predict(self, image, disabled=()):
        ids = [self.models.encode('vision', cells, learn=False) for _, cells in regions(image)]
        if not ids or any(i is None or i in disabled or self.name(i) is None for i in ids):
            return None
        if len(ids) > 1 and not self.orders:
            return None
        words = [self.name(i) for i in ids]
        if self.orders['reverse'] > self.orders['forward']:
            words.reverse()
        return ' '.join(words)

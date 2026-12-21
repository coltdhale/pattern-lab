"""An empirical generator for fixed-height glyphs, guided by a learned cue policy."""
from collections import Counter
from .grounding import crop, raster


class RowGenerator:
    def __init__(self):
        self.slots = []
        self.width = None

    def observe(self, image):
        rows = crop(raster(image))
        if not rows:
            raise ValueError('a glyph must contain ink')
        if not self.slots:
            self.slots = [Counter() for _ in rows]
            self.width = len(rows[0])
        if len(rows) != len(self.slots) or len(rows[0]) != self.width:
            raise ValueError('glyph dimensions changed')
        for vocabulary,row in zip(self.slots,rows):
            vocabulary[row] += 1

    def draw(self, rng):
        return '\n'.join(rng.choices(list(slot),weights=list(slot.values()))[0]
                         for slot in self.slots)

    def generate(self, cue, policy, rng, budget=8, *, accept_positive=False):
        if not self.slots or not 1 <= budget <= 64:
            raise ValueError('require observations and 1..64 samples')
        samples = [self.draw(rng) for _ in range(budget)]
        return self.select(cue, policy, samples, accept_positive=accept_positive)

    @staticmethod
    def select(cue, policy, samples, *, accept_positive=False):
        best, best_score = None, float('-inf')
        for image in samples:
            score = policy.value(cue, policy.encode(image))
            if accept_positive and score > 0:
                return image
            if score > best_score:
                best, best_score = image, score
        return best

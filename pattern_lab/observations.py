"""Located sensory observations for the developmental learner.

Adapters are data-only. The learner's existing prototype and pair definitions
remain the shared representation for simultaneous cross-channel activity.
"""
from .models import normalize_grid


def sensory_vectors(image=None, text=None, sensors=None):
    """Yield (channel, vector, location) triples with fixed dimensions.

    Byte vectors use eight bits. Visual vectors describe 3x3 patches, padded
    at the boundary. Sensors use one normalized scalar per position.
    """
    if image is not None:
        grid = normalize_grid(image)
        width = len(grid[0])
        height = len(grid)
        if not width:
            raise ValueError('image must have positive width')
        for y in range(height):
            for x in range(width):
                patch = [
                    grid[py][px] if 0 <= py < height and 0 <= px < width else 0
                    for py in range(y - 1, y + 2)
                    for px in range(x - 1, x + 2)
                ]
                yield 'vision', patch, [x, y]
    if text is not None:
        for offset, byte in enumerate(text.encode('utf-8')):
            yield 'text', [(byte >> bit) & 1 for bit in range(8)], [offset]
    if sensors is not None:
        for offset, value in enumerate(sensors):
            yield 'sensor', [value], [offset]

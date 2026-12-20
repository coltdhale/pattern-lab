"""Predict binary outcomes using learned row identities and their relative positions."""
from .grounding import crop, raster
from .hierarchy import Hierarchy


def row_signals(graph, image):
    pixels = crop(raster(image))
    index = {pixels: i for i, pixels in enumerate(graph.rows)}
    return [f'row:{y}:r{index[row]}' for y, row in enumerate(pixels) if row in index]


def outcome_step(graph, hierarchy, image, outcome=None, disabled=()):
    signals = row_signals(graph, image)
    probability, model, fired = hierarchy.predict(signals, disabled)
    if outcome is not None:
        hierarchy.learn(signals, outcome)
    return dict(action='predict', probability=probability, model=model,
                fired=fired, evidence=signals, text=None)

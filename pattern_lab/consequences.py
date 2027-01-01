"""Stable event encoding and marginal counts for simultaneous observations."""
import json
import math
from statistics import median


def quantize(value, samples=None):
    """Snap to a repeatable measurement before rounding an event bin.

    Values are in bins. Only small deviations from the recent median of
    the same channel and control count as jitter. A changed regime replaces
    the old window rather than stretching a bin across distinct outcomes.
    """
    if samples is not None:
        raw = value
        if samples:
            center = median(samples)
            error = abs(value-center)
            if error > .125:
                samples.clear()
            elif len(samples) >= 5:
                mad = median(abs(v-center) for v in samples)
                if error <= min(.05, 3*mad):
                    value = center
        samples.append(raw)
        del samples[:-15]
    half = round(value*2)/2
    return round(half if abs(value-half) <= 1e-5 else value)


def events(effect):
    if effect is None:
        return []
    if isinstance(effect, list) and effect[:1] == ['simultaneous']:
        return effect[1:]
    return [effect]


def encounter(db, effect):
    # Combinations of already familiar observations cannot reset novelty.
    counts = []
    for key in dict.fromkeys(json.dumps(e) for e in events(effect)):
        counts.append(db.execute("""INSERT INTO play_effects VALUES (?,1)
            ON CONFLICT(effect) DO UPDATE SET encounters=encounters+1
            RETURNING encounters""", (key,)).fetchone()[0])
    novelty = sum(1/math.sqrt(n) for n in counts)/max(1,len(counts))
    return max(counts, default=0), round(novelty-.1, 5)

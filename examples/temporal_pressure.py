"""Bounded timing benchmark for temporal pair admission."""
import json
import random
import time

from pattern_lab.temporal import TemporalStatistics


def run():
    rng = random.Random(9)
    symbols = [f'vision:{index}' for index in range(128)]
    frames = [rng.sample(symbols, 24) for _ in range(800)]
    stats = TemporalStatistics()
    start = time.perf_counter()
    for frame in frames:
        stats.observe('benchmark', frame)
    return {
        'seconds': round(time.perf_counter() - start, 3),
        'tracked_pairs': len(stats.context_joints),
        'pair_evictions': stats.stats['pair_evictions'],
        'probation_evictions': stats.stats['probation_evictions'],
    }


if __name__ == '__main__':
    print(json.dumps(run()))

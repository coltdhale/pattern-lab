"""Combine paired data. Independent observations are entire seeded worlds."""
import json
from math import sqrt
from pathlib import Path
from statistics import mean, stdev
from .worlds import MODES, SEEDS, PHASES, PILOT
from .rules import champion


def rate(values):
    return round(100 * mean(values), 2)


def metrics(trial):
    rows = trial['steps']
    if [r['phase'] for r in rows] != [p for p, count, *_ in PHASES for _ in range(count)]:
        raise ValueError('Incomplete lifetime')
    scores = {}
    for phase, *_ in PHASES:
        flags = [r['success'] for r in rows if r['phase'] == phase]
        scores[phase] = mean(flags)
        scores[phase+'First'] = int(flags[0])
        if phase in ('return', 'change'):
            scores[phase+'Early'] = mean(flags[:4])
    scores['structured'] = mean(r['success'] for r in rows if r['phase'] != 'random')
    return scores


def results(path, seeds, modes, candidate):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if 'plain' in modes:
        rows.extend(json.loads(line) for line in path.with_name('plain.jsonl').read_text().splitlines())
    inputs = {(row['seed'], row['mode']): row for row in rows}
    if len(inputs) != len(rows) or set(inputs) != {(s, m) for s in seeds for m in modes}:
        raise ValueError('Missing or duplicated trial')
    if {row['candidate'] for row in rows} != {candidate} or len({row['image'] for row in rows}) != 1:
        raise ValueError('Mismatched comparison')
    series = {mode: [metrics(inputs[s, mode]) for s in seeds] for mode in modes}
    report = {}
    for mode, samples in series.items():
        report[mode] = {key: rate([s[key] for s in samples]) for key in samples[0]}
        report[mode]['units'] = round(mean(inputs[s, mode]['units'] for s in seeds), 2)
    gaps = {}
    if seeds == SEEDS:
        if len(seeds) != 24:
            raise ValueError('Update the t critical value for the new world count')
        for a, b in [('adaptive','native'), ('adaptive','exclude'), ('adaptive','hybrid'),
                     ('exclude','rules'), ('hybrid','fixed'), ('hybrid','rules'), ('equation','native'),
                     ('adaptive', 'plain')]:
            paired = {}
            for field in ('structured', 'change', 'transfer', 'return', 'random'):
                deltas = [p[field]-q[field] for p, q in zip(series[a], series[b], strict=True)]
                half = 2.069 * stdev(deltas)/sqrt(len(deltas))
                gap = mean(deltas)
                paired[field] = dict(pp=round(100*gap, 2), low=round(100*(gap-half), 2),
                                     high=round(100*(gap+half), 2))
            gaps[a+'-'+b] = paired
    return dict(seeds=seeds, modes=report, differences=gaps, image=rows[0]['image'])


if __name__ == '__main__':
    raw = Path('results/hybrid')
    key = champion().identity
    pilot = results(raw/'worlds.jsonl', PILOT, MODES[:5], key)
    paired = results(raw/'paired.jsonl', SEEDS, (*MODES, 'plain'), key)
    tests = json.loads((raw/'programs.json').read_bytes())
    panel = json.loads((raw/'panel.json').read_bytes())
    assert key == panel['candidate'] == tests['candidate']
    summary = {}
    for n in (3, 4, 5):
        subset = [r for r in tests['rows'] if r['depth'] == n]
        assert len(subset) == 100
        summary[n] = {arm: rate([r[arm]['ok'] for r in subset]) for arm in ('beam','joined')}
    print(json.dumps(dict(candidate=key, pilot=pilot, paired=paired, programs=summary,
                          replay={split: {k: panel[split][k]['passed'] for k in ('original','joined')}
                                  for split in ('primary','shifted')}), indent=2))

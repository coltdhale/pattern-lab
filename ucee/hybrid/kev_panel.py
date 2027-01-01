"""Offline Kev transfer probe on all UCEE development IDs.

Run from ucee with PYTHONPATH=.. . Only anonymized, permitted offer vectors
reach Student.decide. The unchanged grader owns eligibility, labels, costs,
hidden results and ID aggregation. Symbolic synthesis uses the shared frozen
generator and scorer, so this hybrid score cannot establish unaided synthesis.
"""
import argparse
import asyncio
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
import hashlib
import json
from pathlib import Path
from random import Random
import sqlite3
from tempfile import TemporaryDirectory

from checks import catalog
from nextlab.grading import PRIMARY, Problem, Summary, compile_panel
from nextlab.search import version
from pattern_lab.isolation import MAX_MEMORY, MAX_REPORT, read_length, receive
from pattern_lab.offers import MODES, validate
from pattern_lab.resident_worker import Student
from .rules import champion


def copy_image(source, target):
    # Never open the resident as a writable database. One private copy per seed.
    with source.open('rb') as inp, target.open('xb') as out:
        metadata = json.loads(receive(inp, MAX_REPORT))
        remaining = read_length(inp, MAX_MEMORY)
        while remaining:
            block = inp.read(min(remaining, 2**20))
            if not block:
                raise EOFError('Incomplete snapshot')
            out.write(block)
            remaining -= len(block)
    return metadata['events']


def observation(offers):
    # Up to 16 * (13 features + work) symbols. Action aliases have no
    # relation to the original labels, ledger ordering or menu permissions.
    actions = [f'k{i}' for i in range(len(offers))]
    symbols = []
    for a, (work, vector) in zip(actions, offers, strict=True):
        symbols.append(f'{a}/work/{work}')
        symbols.extend(f'{a}/{i}/{v:.9g}' for i, v in enumerate(vector))
    return dict(stream='offers', symbols=symbols, actions=actions, reset_context=True)


class Uniform:
    """Same external eligibility and synthesis. Random choice among valid offers."""
    def __init__(self, formula, seed):
        self.generator, self.score = formula.generator, formula.score
        self.random = Random(seed)

    def rank(self, ledger):
        _,cost,name,_ = self.random.choice(ledger)
        return 0., cost, name


class Kev:
    def __init__(self, student, runner, formula, seed):
        self.student, self.runner = student, runner
        self.generator = formula.generator
        self.score = formula.score  # synthesis and post-choice grader diagnostics only
        self.random = Random(seed)
        self.calls = self.menus = 0

    def rank(self, ledger):
        self.menus += 1
        # The precomputed reference formula score is deliberately discarded.
        choices = [(cost, name, vector) for _, cost, name, vector in ledger]
        self.random.shuffle(choices)
        if not choices:
            raise ValueError('No eligible controls')
        while len(choices) > 1:
            winners = []
            for start in range(0, len(choices), 16):
                group = choices[start:start+16]
                if len(group) == 1:
                    winners.extend(group)
                    continue
                item = observation([(cost, vector) for cost, _, vector in group])
                self.calls += 1
                result = self.runner.run(self.student.decide(item, (self.calls, self.calls)))
                winners.append(group[item['actions'].index(result['action'])])
            choices = winners
        cost, name, _ = choices[0]
        return 0., cost, name


def run_seed(seed, image, root, mode, profile=None):
    rows, frozen = catalog(), champion()
    with TemporaryDirectory(dir=root) as folder, asyncio.Runner() as runner:
        filename = Path(folder)/'replica.db'
        events = copy_image(image, filename) if image else 0
        with closing(sqlite3.connect(filename)) as db:
            db.executescript('PRAGMA journal_mode=MEMORY; PRAGMA synchronous=OFF; PRAGMA temp_store=MEMORY;')
            student = Student(db, 'relational', discover=True, mixture='active')
            student.engine.decisions.rng.seed(seed)
            learner = student.engine.decisions.offers
            if profile:
                with db:
                    learner.install(profile)
            elif mode!='saved':
                learner.mode = mode
            before = learner.read()
            kev = Kev(student, runner, frozen, seed)
            native, control, chance = Summary(kev), Summary(frozen), Summary(Uniform(frozen,seed))
            forced = programs = 0
            common = []
            runner.run(student.engine.start())
            try:
                for i, case in enumerate(compile_panel(rows, seed), 1):
                    trials = case[3]
                    forced += sum(bool(getattr(t, 'forced', False)) for _, t in trials)
                    programs += sum(isinstance(t, Problem) for _, t in trials)
                    shared = [(name,t) for name,t in trials if isinstance(t,Problem) or t.forced]
                    if shared:
                        Summary(frozen).record(seed,*case[:3],shared,False,common)
                    native.record(seed, *case, False, None)
                    chance.record(seed, *case, False, None)
                    control.record(seed, *case, False, None)
                    if i in (1, 5, 20) or i % 50 == 0:
                        print(f'Seed {seed} · {i}/{len(rows)} IDs · {kev.calls} Kev decisions', flush=True)
            finally:
                runner.run(student.engine.stop())
            if learner.read()!=before or learner.calls!=(0 if mode=='off' else kev.calls):
                raise RuntimeError('Unexpected adaptation or bypass of the configured learner')
            return dict(seed=seed, events=events, menus=kev.menus, decisions=kev.calls,
                        structured=learner.calls, model=learner.mode,
                        profileDigest=digest(before) if learner.mode in MODES else None,
                        forced=forced, synthesis=programs, sharedPassed=sum(int(t['ok']) for t in common),
                        uniform=chance.finish(rows,[seed],False),
                        kev=native.finish(rows, [seed], False), formula=control.finish(rows, [seed], False))


def combined(results, key, rows):
    failed = set().union(*(r[key]['failed'] for r in results))
    hard = set().union(*(r[key]['hard'] for r in results))
    axes = {}
    for row in rows:
        count = axes.setdefault(row['axis'], dict(total=0, passed=0))
        count['total'] += 1
        count['passed'] += int(row['id'] not in failed)
    trials = [family for result in results for family in result[key]['families'].values()]
    chosen = sum(t['steps'] for t in trials)-sum(r['forced']+r['synthesis'] for r in results)
    successes = sum(t['successful'] for t in trials)-sum(r['sharedPassed'] for r in results)
    return dict(passed=len(rows)-len(failed), hard=sorted(hard), axes=axes,
                offerTrials=chosen, offerSuccesses=successes,
                perSeed=[r[key]['passed'] for r in results], failed=sorted(failed))


def digest(profile):
    return hashlib.sha256(json.dumps(profile,sort_keys=True).encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, help='Path to a frozen private .kev copy')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--scratch', type=Path)
    parser.add_argument('--jobs', type=int, default=1, choices=(1,2,3))
    parser.add_argument('--mode',choices=('off','prior','saved',*MODES),default='off')
    parser.add_argument('--profile',type=Path)
    parser.add_argument('--seeds',type=int,nargs=3,default=PRIMARY)
    args = parser.parse_args()
    if len(set(args.seeds))!=3:
        raise ValueError('Seeds must be distinct')
    if bool(args.profile)!=(args.mode in MODES):
        parser.error('Only learned modes require a profile')
    profile = json.loads(args.profile.read_text()) if args.profile else None
    if args.profile:
        validate(profile)
        if profile['mode']!=args.mode:
            parser.error('Profile and selected model differ')
    if args.output.exists():
        parser.error('Output already exists')
    rows = catalog()
    if len({r['id'] for r in rows}) != 644:
        raise ValueError('Expected all 644 development IDs')
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        runs = list(pool.map(run_seed, args.seeds, [args.image]*3, [args.scratch]*3,
                             [args.mode]*3, [profile]*3))
    if len({(r['events'],r['profileDigest']) for r in runs}) != 1:
        raise ValueError('Different initial snapshots')
    report = dict(mode=args.mode,suite=version(), formulaId=champion().identity, total=len(rows),
                  protocol='Anonymous offer menus, no grades returned, fresh replica per seed. '
                           'Forced outcomes and symbolic synthesis shared with frozen formula.',
                  kev=combined(runs,'kev',rows), uniform=combined(runs,'uniform',rows),
                  formula=combined(runs,'formula',rows), runs=runs)
    with args.output.open('x') as out:
        json.dump(report, out, indent=2, sort_keys=True)
    for key in ('kev','uniform','formula'):
        print(key, report[key]['passed'], len(report[key]['hard']))


if __name__ == '__main__':
    main()

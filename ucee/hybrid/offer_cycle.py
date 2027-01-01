"""A bounded offline Kev iteration. Leave all input images and old scores intact."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
from shutil import copyfileobj
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from nextlab.grading import PRIMARY
from nextlab.search import version
from pattern_lab.isolation import MAX_MEMORY, MAX_REPORT, receive, send, send_length
from pattern_lab.offers import MODES, OfferLearner, validate
from .kev_panel import champion, combined, copy_image, digest, catalog
from .practice import PRACTICE

SHIFT = (1800201,1800202,1800203)
ROUNDS = {'prior':'prior',**{m:m for m in MODES},'unique':'calibrated'}


def fork(source, checkpoint, model, scratch):
    """Put weights into a new private image without running a benchmark in it."""
    validate(model)
    if checkpoint.exists():
        raise FileExistsError(checkpoint)
    with TemporaryDirectory(dir=scratch) as temp:
        database = Path(temp)/'copy.db'
        events = copy_image(source,database)
        with closing(sqlite3.connect(database)) as db, db:
            OfferLearner(db).install(model)
        with closing(sqlite3.connect(database)) as db:
            if OfferLearner(db).read()!=model:
                raise ValueError('Offer weights did not survive reopening')
        length = database.stat().st_size
        if length>MAX_MEMORY:
            raise ValueError('Checkpoint exceeds resident limit')
        with source.open('rb') as inp:
            meta = receive(inp, MAX_REPORT)
        if json.loads(meta)['events']!=events:
            raise ValueError('Source image changed during copy')
        with TemporaryDirectory(dir=checkpoint.parent) as output:
            path = Path(output)/'snapshot'
            with path.open('xb') as out, database.open('rb') as inp:
                os.fchmod(out.fileno(),0o600)
                send(out,meta)
                send_length(out,length)
                copyfileobj(inp,out,2**20)
                out.flush()
                os.fsync(out.fileno())
            # Atomic creation, never replace any existing resident or archive.
            os.link(path,checkpoint)


def check(report,seeds,events):
    runs = report['runs']
    if (report['suite']!=version() or report['formulaId']!=champion().identity
            or report['total']!=644 or tuple(r['seed'] for r in runs)!=tuple(seeds)
            or any(r['events']!=events for r in runs)
            or report['kev']!=combined(runs,'kev',catalog())):
        raise ValueError('Mismatched panel, starting lifetime or grade')
    for run in runs:
        if (run['kev']['total']!=644 or run['kev']['passed']+len(run['kev']['failed'])!=644
                or run['structured']!=run['decisions'] or not run['decisions']):
            raise ValueError('Incomplete run')


def choose(reports):
    # Primary strict ID count is the objective. A hard miss excludes a model.
    eligible = [k for k,r in reports.items() if not r['kev']['hard']]
    if not eligible:
        return None
    return max(eligible,key=lambda k:(reports[k]['kev']['passed'],reports[k]['kev']['offerSuccesses']))


def select(folder,source,scratch):
    with source.open('rb') as inp:
        events = json.loads(receive(inp,MAX_REPORT))['events']
    reports = {}
    for name,mode in ROUNDS.items():
        report = json.loads((folder/f'{name}.json').read_text())
        check(report,PRIMARY,events)
        if report['mode']!=mode:
            raise ValueError('Wrong run for '+name)
        reports[name] = report
    best = choose(reports)
    if not best or best=='prior':
        raise ValueError('No eligible learned improvement over the prior')
    profile = json.loads((folder/f'{best}-profile.json').read_text())
    if profile['mode']!=ROUNDS[best] or any(r['profileDigest']!=digest(profile) for r in reports[best]['runs']):
        raise ValueError('Weights differ from those evaluated')
    fork(source,folder/'candidate.kev',profile,scratch)
    return best


def run(module,*args):
    subprocess.run([sys.executable,'-m','hybrid.'+module,*map(str,args)],check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image',type=Path)
    parser.add_argument('folder',type=Path,help='A new private directory for this iteration')
    parser.add_argument('--jobs',type=int,choices=(1,2,3),default=1)
    parser.add_argument('--scratch',type=Path)
    parser.add_argument('--shift',type=int,nargs=3,default=SHIFT)
    args = parser.parse_args()
    if len(set(args.shift))!=3 or set(args.shift).intersection((*PRACTICE,*PRIMARY)):
        parser.error('Choose distinct, unused validation seeds')
    folder = args.folder
    folder.mkdir(mode=0o700)
    common = ['--jobs',args.jobs,'--scratch',args.scratch or folder]
    run('practice',folder)
    for name,mode in ROUNDS.items():
        params = []
        if mode in MODES:
            profile = folder/f'{name}-profile.json'
            run('fit_offers',folder,mode,profile,*(['--unique'] if name=='unique' else []))
            params = ['--profile',profile]
        run('kev_panel','--mode',mode,'--image',args.image,'--output',folder/f'{name}.json',
            *common,*params)
    winner = select(folder,args.image,args.scratch or folder)
    run('kev_panel','--mode','saved','--image',folder/'candidate.kev','--output',folder/'shift.json',
        '--seeds',*args.shift,*common)
    shifted = json.loads((folder/'shift.json').read_text())
    with args.image.open('rb') as inp:
        check(shifted,args.shift,json.loads(receive(inp,MAX_REPORT))['events'])
    profile = json.loads((folder/f'{winner}-profile.json').read_text())
    if any(r['profileDigest']!=digest(profile) for r in shifted['runs']):
        raise ValueError('Different model after restoring checkpoint')
    print('Offline candidate',winner,'shifted',shifted['kev']['passed'],'hard failures',len(shifted['kev']['hard']))


if __name__=='__main__':
    main()

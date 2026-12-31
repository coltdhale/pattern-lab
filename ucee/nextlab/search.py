"""Offline, restartable discovery. The final evaluator is intentionally absent."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from time import monotonic
import fcntl
import gzip
import json
import os
import re

from checks import catalog
from dimensions import NAMES
from engine import version as baseline_version
from evolve import digest, encode
from formula import Formula
from .evolution import (VARIANTS, eligible, propose, record_credit, retain,
                        update_library)
from .grading import PRIMARY, REPEAT, CHANGED, grade, evaluate
from .model import Candidate

BASE=Path('results/nextlab')
LIMIT=384*1024*1024
MAX_FILE=14*1024*1024
HERE=Path(__file__).resolve().parent


def version():
    # A scoring or proposal change always forks a new development archive.
    deps=['__init__.py','model.py','evolution.py','exercises.py','contrast.py','synthesis.py','grading.py','search.py']
    return digest([baseline_version(),[(n,(HERE/n).read_text()) for n in deps]])[:16]


def bounded_name(name):
    if not re.fullmatch('[A-Za-z0-9_-]{1,48}',name):
        raise ValueError('Invalid experiment name')
    return name


def folder(name):
    return BASE/bounded_name(name)/version()


def read(path):
    with path.open('rb') as stream:
        body=stream.read(MAX_FILE+1)
    if len(body)>MAX_FILE:
        raise ValueError('Oversized record')
    return json.loads(body)


def put(path,record,immutable=False):
    payload=encode(record).encode()
    if path.suffix=='.gz':
        payload=gzip.compress(payload,compresslevel=3,mtime=0)
    if len(payload)>MAX_FILE:
        raise ValueError('Record exceeded storage limit')
    if immutable and path.exists():
        if path.read_bytes()!=payload:
            raise ValueError('Immutable record mismatch')
        return
    pending=path.with_name(path.name+'.pending')
    with pending.open('wb') as out:
        out.write(payload)
        out.flush()
        os.fsync(out.fileno())
    pending.replace(path)


@contextmanager
def exclusive(root):
    root.mkdir(parents=True,exist_ok=True)
    with (root/'writer.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield


def imports(snapshot):
    """Rescore explicit exports. Old scores, samples and feedback never transfer."""
    pool=[Candidate(),Candidate(Formula(tuple(int(i==5) for i in range(11))))]
    if snapshot is not None:
        data=read(snapshot)
        if 'leader' in data:
            records=[data['leader'],*data.get('records',[]),*data.get('previous',[]),*data.get('top',[])]
        else:
            records=[data]
        for row in records:
            if 'candidate' in row and isinstance(row['candidate'],dict):
                c=Candidate.parse(row['candidate'])
                if row.get('id',c.identity)!=c.identity:
                    raise ValueError('Candidate fingerprint differs')
            else:
                spec=row.get('formula',row)
                c=Candidate.parse(spec)
                if 'id' in row and row['id']!=digest(asdict(c.base))[:20]:
                    raise ValueError('Archived equation fingerprint differs')
            pool.append(c)
    unique={c.identity:c for c in pool}
    if len(unique)>160:
        raise ValueError('Split large archives into independent runs')
    return list(unique.values())


def shard(specs,generation):
    return grade(catalog(),[Candidate.parse(s) for s in specs],generation)


def graded(candidates,generation,workers):
    if len({c.identity for c in candidates})!=len(candidates):
        raise ValueError('Duplicate proposals')
    if workers==1:
        results=grade(catalog(),candidates,generation)
    else:
        chunks=[[asdict(c) for c in candidates[i::workers]] for i in range(workers)]
        with ProcessPoolExecutor(max_workers=workers) as executor:
            tasks=[executor.submit(shard,chunk,generation) for chunk in chunks if chunk]
            results=[row for task in tasks for row in task.result()]
    found={r['id']:r for r in results}
    if len(found)!=len(candidates) or len(results)!=len(candidates):
        raise RuntimeError('Incomplete cohort')
    return [found[c.identity] for c in candidates]


def confirm_ties(pool):
    # Rerank if an entire primary tier fails a safety check on the other panels.
    while True:
        active=[r for r in pool if eligible(r)]
        if not active:
            raise RuntimeError('No safe contender')
        best=max(r['passed'] for r in active)
        todo=[r for r in active if r['passed']==best and 'repeat' not in r]
        if not todo:
            return
        cohort=[Candidate.parse(r['candidate']) for r in todo]
        for field,seeds in [('repeat',REPEAT),('shift',CHANGED)]:
            for r,score in zip(todo,evaluate(catalog(),cohort,seeds),strict=True):
                stable=644-len(set(r['failed'])|set(score['failed']))
                r[field]=dict(consistent=stable,**score)


def public(state):
    leader=state['population'][state['leader']]
    specialists={}
    for name,ids in state['pools'].items():
        specialists[name]=[dict(id=key,overall=state['population'][key]['passed'],
                                **state['population'][key]['axes'][name]) for key in ids]
    return dict(version=state['version'],variant=state['variant'],generation=state['generation'],evaluations=state['evaluations'],
                history=state['history'],leader=leader,specialists=specialists,
                feedback=state['feedback'],library=state['library'],frontier=state['frontier'],
                selectionOnly=True,records=state['records'],total=644)


def complete(root,state,new,plans,started):
    generation=state['generation']+1
    pool=[*state['population'].values(),*new]
    confirm_ties(pool)
    progress=[record_credit(state,r,p) for r,p in zip(new,plans,strict=True)] if plans else []
    update_library(state,new)
    previous=state.get('leader')
    state.update(retain(pool))
    best=state['population'][state['leader']]
    state['generation']=generation
    state['evaluations']+=len(new)
    state['recent']=(state['recent']+[r['id'] for r in new])[-2048:]
    state['history']=(state['history']+[dict(generation=generation,id=best['id'],
                        primary=best['passed'],shift=best['shift']['passed'],
                        consistent=best['repeat']['consistent'],candidateCount=len(new))])[-250:]
    if state['leader']!=previous:
        path=root/('winner-'+best['id']+'.json')
        # A record is immutable. If a past equation returns, its original
        # discovery generation and measurements remain on disk.
        if not path.exists():
            put(path,dict(version=state['version'],**best),immutable=True)
        state['records'].append(dict(id=best['id'],generation=generation,passed=best['passed']))
        state['records']=state['records'][-500:]
    # Write every proposal, including failures, before committing the checkpoint.
    # Resume replays the deterministic generation if the previous writer died.
    packet=dict(version=state['version'],variant=state['variant'],generation=generation,plans=plans,credit=progress,
                candidates=new,leader=state['leader'],specialists=state['pools'])
    put(root/f'round-{generation:07d}.json.gz',packet,immutable=True)
    state['seconds']=round(monotonic()-started,4)
    put(root/'state.json',state)
    put(root/'progress.json',dict(seconds=state['seconds'],**public(state)))
    print(f"Generation {generation} · {best['passed']}/644 · changed {best['shift']['passed']} · "
          f"consistent {best['repeat']['consistent']} · {state['seconds']}s",flush=True)


def run(name,rounds,workers,snapshot=None,variant=None):
    if variant is not None and variant not in VARIANTS:
        raise ValueError('Unknown development condition')
    if not 1<=workers<=4 or not 1<=rounds<=100:
        raise ValueError('Use 1–4 workers and 1–100 bounded rounds')
    root=folder(name)
    with exclusive(root):
        checkpoint=root/'state.json'
        if checkpoint.exists():
            if snapshot is not None:
                raise ValueError('An existing experiment cannot be reseeded')
            state=read(checkpoint)
            if variant is not None and state['variant']!=variant:
                raise ValueError('Use a different run name for each control')
            if state['version']!=version():
                raise ValueError('Stale development state')
            put(root/'progress.json',dict(seconds=state['seconds'],**public(state)))
        else:
            started=monotonic()
            protocol=root/'protocol.json'
            if protocol.exists() and variant is None:
                variant=read(protocol)['variant']
            variant=variant or 'guided'
            put(protocol,dict(version=version(),variant=variant,primary=PRIMARY,repeat=REPEAT,
                              shifted=CHANGED),immutable=True)
            state=dict(generation=-1,version=version(),variant=variant,population={},feedback={},history=[],
                       records=[],evaluations=0,recent=[],library={})
            saved=root/'initial.json'
            if saved.exists() and snapshot is None:
                initial=[Candidate.parse(spec) for spec in read(saved)]
            else:
                initial=imports(snapshot)
            if variant=='fixed-generator' and any(c.generator!=Candidate().generator for c in initial):
                raise ValueError('Fixed control requires the default generator')
            if variant=='no-reuse' and any(c.generator.macros for c in initial):
                raise ValueError('No-reuse control cannot receive prepared macros')
            put(root/'initial.json',[asdict(c) for c in initial],immutable=True)
            complete(root,state,graded(initial,0,workers),[],started)
        for _ in range(rounds):
            if sum(f.stat().st_size for f in root.iterdir() if f.is_file())>LIMIT-4*MAX_FILE:
                raise RuntimeError('Archive full. Stopped at a complete checkpoint.')
            started=monotonic()
            plans=propose(state,state['generation']+1)
            candidates=[Candidate.parse(p['candidate']) for p in plans]
            new=graded(candidates,state['generation']+1,workers)
            complete(root,state,new,plans,started)


def freeze(name):
    root=folder(name)
    # One-way export. Search has no path to audit data.
    with exclusive(root):
        state=read(root/'state.json')
        r=state['population'][state['leader']]
        if not eligible(r):
            raise ValueError('Ineligible champion')
        export=dict(id=r['id'],candidate=r['candidate'],version=state['version'],variant=state['variant'],
                    generation=state['generation'],primary=r['passed'],
                    consistent=r['repeat']['consistent'],changed=r['shift']['passed'])
        path=root/f"frozen-{r['id']}.json"
        if not path.exists():
            put(path,export,immutable=True)
        print(path)


def replay(name,identity,ids,seeds):
    if not re.fullmatch('[a-f0-9]{24}',identity):
        raise ValueError('Invalid winner ID')
    root=folder(name)
    r=read(root/f'winner-{identity}.json')
    c=Candidate.parse(r['candidate'])
    if c.identity!=identity or r['version']!=version():
        raise ValueError('Mismatched candidate or suite')
    selected=set(ids)
    rows=[row for row in catalog() if row['id'] in selected]
    if len(rows)!=len(selected) or not 1<=len(rows)<=12 or not 1<=len(seeds)<=16:
        raise ValueError('Select 1–12 known IDs and 1–16 seeds')
    if not set(seeds)<=set(PRIMARY+REPEAT+CHANGED):
        raise ValueError('Replay accepts development seeds only')
    trace=[]
    result=evaluate(rows,[c],seeds,trace=trace)[0]
    print(encode(dict(summary=result,trace=trace)))

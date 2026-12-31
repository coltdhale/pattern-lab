"""Import late leaders and finalists after a live overlap. No generation renumbering."""
from copy import deepcopy
import json
from pathlib import Path
from time import monotonic,sleep

from engine import serialize
from evolve import digest
from .evolution import retain,update_library
from .live import NAME,IMPORT,PUBLIC,old_records
from .model import Candidate
from .search import folder,read,put,version,imports,graded,exclusive,public


def prepare(final):
    source=read(final)
    original=read(IMPORT)
    if source['version']!=original['version'] or source['generation']<original['generation']:
        raise ValueError('Expected a later export of the original search')
    previous={c.identity for c in imports(IMPORT)}
    additional=[c for c in imports(final) if c.identity not in previous]
    grades=graded(additional,0,2) if additional else []
    leader=Candidate.parse(source['leader']['formula'])
    prior={r['id'] for r in old_records(original)}
    return dict(version=version(),sourceSuite=source['version'],generation=source['generation'],
                sourceDigest=digest(source),evaluationCount=source['evaluations']-original['evaluations'],
                leader=leader.identity,priorId=source['leader']['id'],priorScore=source['leader']['passed'],
                history=[r for r in old_records(source) if r['id'] not in prior],
                identifiers={serialize(c.base)['id']:c.identity for c in additional},candidates=grades)


def merge(data):
    root=folder(NAME)
    if data['version']!=version() or data['sourceSuite']!=read(IMPORT)['version']:
        raise ValueError('Incompatible grades')
    name='overlap-'+data['sourceDigest'][:16]
    deadline=monotonic()+410
    while monotonic()<deadline:
        try:
            with exclusive(root):
                state=read(root/'state.json')
                if name in state.get('imports',{}):
                    return
                if state.get('imports'):
                    raise ValueError('The final export has already been merged')
                if read(PUBLIC)['generation']!=state['generation']:
                    # Let publication finish before committing the new parent pool.
                    pass
                else:
                    incoming=deepcopy(data['candidates'])
                    for row in incoming:
                        row['generation']=state['generation']
                    prior=state['leader']
                    pool=list(state['population'].values())+incoming
                    # A new record must complete the same confirmation panels.
                    # Do not hold the live writer lock for a long re-evaluation.
                    if incoming and max(r['passed'] for r in incoming)>=state['population'][prior]['passed']:
                        raise RuntimeError('Requires tie confirmation in a separate generation')
                    update_library(state,incoming)
                    state.update(retain(pool))
                    if state['leader']!=prior:
                        raise RuntimeError('Unexpected change in confirmed leader')
                    state['recent']=(state['recent']+[r['id'] for r in incoming])[-2048:]
                    state['evaluations']+=len(incoming)
                    state.setdefault('imports',{})[name]=dict(at=state['generation'],count=len(incoming),
                          source=data['generation'],accepted=[r['id'] for r in incoming if r['id'] in state['population']])
                    put(root/(name+'.json.gz'),data,immutable=True)
                    put(root/'state.json',state)
                    put(root/'progress.json',dict(seconds=state['seconds'],**public(state)))
                    print('Merged',state['imports'][name],flush=True)
                    return
        except BlockingIOError:
            pass
        sleep(.5)
    raise RuntimeError('No safe gap in the writer schedule')


if __name__=='__main__':
    import sys
    if sys.argv[1]=='prepare':
        print(json.dumps(prepare(Path('/final.json')),sort_keys=True,allow_nan=False))
    elif sys.argv[1]=='merge':
        merge(read(Path('/grades.json')))
    else:
        raise SystemExit('Unknown operation')

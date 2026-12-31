"""Replay reference equations or the full migration on one process."""
import gzip
import json
import sys
from pathlib import Path
from checks import catalog
from engine import serialize
from evolve import digest
from .grading import grade
from .live import packet
from .model import Candidate
from .search import imports, read, version


def verify(snapshot,root,final=None):
    source=read(snapshot)
    initial=imports(snapshot)
    archive=packet(root,0)
    if archive['version']!=version():
        raise ValueError('Archive and grader differ')
    scores={item['id']:item for item in archive['candidates']}
    if set(scores)!={c.identity for c in initial} or len(scores)!=len(initial):
        raise ValueError('Incomplete regrading')
    first=Candidate.parse(source['leader']['formula'])
    winner=Candidate.parse(scores[archive['leader']]['candidate'])
    test=list(dict.fromkeys([first,winner,Candidate()]))
    replay=test
    if final is not None:
        data=read(final)
        fingerprint=digest(data)
        name='overlap-'+fingerprint[:16]
        with gzip.open(root/(name+'.json.gz'),'rt') as stream:
            supplement=json.load(stream)
        state=read(root/'state.json')
        if (name not in state['imports'] or supplement['sourceDigest']!=fingerprint
                or supplement['version']!=version()):
            raise ValueError('Unexpected final archive')
        replay=list(dict.fromkeys(initial+imports(final)))
        for item in supplement['candidates']:
            if item['id'] in scores:
                raise ValueError('Duplicate import')
            scores[item['id']]=item
        if set(scores)!={c.identity for c in replay}:
            raise ValueError('Missing final equations')
        test.append(Candidate.parse(data['leader']['formula']))
    for key,item in scores.items():
        if item['total']!=644 or item['passed']!=644-len(item['failed']):
            raise ValueError(f'Invalid results for {key}')
    for result in grade(catalog(),replay,0):
        saved=scores[result['id']]
        for k in ('passed','failed','axes','hard','directions','perSeed','families','discoveries'):
            if saved[k]!=result[k]:
                raise ValueError((result['id'],k))
    print(f"All {len(scores)} distinct inputs received 644 grades")
    print(f"Serial replay matched {len(replay)} candidates")
    for c in test:
        print(serialize(c.base)['id'],c.identity,scores[c.identity]['passed'])


if __name__=='__main__':
    verify(*(Path(arg) for arg in sys.argv[1:]))

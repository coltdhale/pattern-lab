"""Matched, offline checks of discrimination and answer availability. No selection."""
import json
from pathlib import Path
from time import monotonic
from checks import compile_suite,catalog
from dimensions import breakdown
from formula import Formula
from engine import version,serialize

def report(snapshot,extra=None,later=None):
    started=monotonic()
    rows=catalog()
    policies={'v7':Formula(), 'previous':Formula.parse(snapshot['leader']['formula']),
              'goal-only':Formula(tuple(int(i==5) for i in range(11))),
              'cost-only':Formula(tuple(int(i==8) for i in range(11)))}
    if extra is not None:
        if extra['version']!=version():
            raise ValueError('Snapshot uses a different benchmark revision')
        policies['new']=Formula.parse(extra['leader']['formula'])
    if later is not None:
        if later['version']!=version():
            raise ValueError('Follow-up uses a different benchmark revision')
        policies['later']=Formula.parse(later['leader']['formula'])
    data=[]
    for seed in (731,732,733,*range(90100001,90100016)):
        panel=compile_suite(rows,seed)
        unreachable=[k for k,steps in panel.items() if any(
                not set(step.expected)&({r[2] for r in step.ledger}|{step.forced}) for step in steps)]
        if unreachable:
            raise ValueError((seed,unreachable))
        results=dict(seed=seed,methods={})
        for label,f in policies.items():
            failed=[]
            original=[]
            hard=[]
            verify=[]
            for k,steps in panel.items():
                if not all(s.evaluate(f) for s in steps if not s.challenge):
                    original.append(k)
                if not all(s.evaluate(f) for s in steps if s.followup):
                    verify.append(k)
                if not all(s.evaluate(f) for s in steps if s.challenge and not s.followup):
                    hard.append(k)
                if k in original or k in hard or k in verify:
                    failed.append(k)
            results['methods'][label]=dict(passed=644-len(failed),failed=failed,
                                          legacyFailures=original,challengeFailures=hard,purchaseFailures=verify)
        data.append(results)
    summary={}
    for label in policies:
        train=data[:3]
        missed=set(k for row in train for k in row['methods'][label]['failed'])
        legacy=set(k for row in train for k in row['methods'][label]['legacyFailures'])
        fresh=[644-len({k for row in data[i:i+3] for k in row['methods'][label]['failed']})
               for i in range(3,len(data),3)]
        observed={'new':extra,'later':later}.get(label)
        if observed and missed!=set(observed['leader']['failed']):
            raise ValueError('Live and replayed failures differ')
        summary[label]=dict(primary=644-len(missed),original=644-len(legacy),
                            shifted=fresh,mean=sum(fresh)/len(fresh))
        print(label,summary[label])
        if label in ('new','later','previous'):
            print(' '.join(f"{s['id'][-2:]}.{s['passed']}/{s['total']}" for s in breakdown(rows,missed)))
    return dict(runs=data,summary=summary,version=version(),
                formulas={label:serialize(f) for label,f in policies.items()},seconds=round(monotonic()-started,3))

if __name__=='__main__':
    path=Path('results')
    new=path/'challenge-snapshot.json'
    later=path/'current-transfer.json'
    results=report(json.loads((path/'before-transfer.json').read_text()),
                   json.loads(new.read_text()) if new.exists() else None,
                   json.loads(later.read_text()) if later.exists() else None)
    (path/'benchmark-results.json').write_text(json.dumps(results))

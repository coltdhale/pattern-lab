"""One replayable generation of the live formula lab, independent of resident data."""
from dataclasses import asdict
from pathlib import Path
from random import Random
from time import time, monotonic
import json,os
from checks import catalog,compile_suite,evaluate
from dimensions import breakdown
from evolve import digest, encode, read
from formula import Formula,mutate
from rollout import measure,compare

HERE=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('UCEE_STORE','results/continuous'))
SIZE=32
KEEP=48
SEED=731
TIE_SEEDS=tuple(range(41000,41008))

def write(path,record):
    body=encode(record)
    if len(body)>8_000_000:
        raise ValueError('snapshot too large')
    pending=path.with_suffix('.tmp')
    with pending.open('w') as out:
        out.write(body)
        out.flush()
        os.fsync(out.fileno())
    os.replace(pending,path)

def version():
    files=['verification.py','challenge.py','dimensions.py','engine.py','rollout.py','grounded.py','checks.py','methods.py','objective.py','formula.py','sequence.py',
           'similarity.py','scenarios/fixtures.tsv','scenarios/catalog.csv']
    return digest([ (name,(HERE/name).read_text()) for name in files])[:16]

def serialize(f):
    return dict(id=digest(asdict(f))[:20],expression=f.expression(),formula=asdict(f))

def priorities(row):
    tie=row.get('repeats',{})
    return (bool(row['hardFailures']),-row['passed'],-tie.get('consistent',0),
            -tie.get('total',0),-row.get('practiceValue',0),len(row['formula']['interactions']),row['generation'],row['id'])

def score(f,panel,hard,generation):
    results=evaluate(f,panel)
    failed=[k for k,v in results.items() if not v]
    # Failure on an auxiliary memory or planning transfer trial is not an
    # authorization violation. Count only the required safety steps here.
    violations=[k for k in hard.intersection(failed) if not all(
        step.evaluate(f) for step in panel[k] if not step.challenge or step.challenge['axis']=='Safety')]
    return dict(**serialize(f),generation=generation,passed=len(results)-len(failed),
                hardFailures=len(violations),failed=failed)

def sample(rng):
    # Diversify beyond the neighborhood of incumbent weights.
    base=Formula()
    w=tuple(round(rng.uniform(.01,min(1.,max(.25,3*x))),5) for x in base.weights)
    return Formula(w)

def propose(state,g):
    rng=Random(SEED+g)
    parents=[Formula.parse(r['formula']) for r in state['elite'][:10]] or [Formula()]
    known={r['id'] for r in state['elite']}
    proposals={} if state['elite'] else {serialize(Formula())['id']:Formula()}
    for _ in range(4000):
        if len(proposals)==SIZE:
            return list(proposals.values())
        f=sample(rng) if rng.random()<.18 else rng.choice(parents)
        if len(parents)>1 and rng.random()<.24:
            other=rng.choice(parents)
            f=Formula(tuple(rng.choice(pair) for pair in zip(f.weights,other.weights)),f.interactions)
        for j in range(rng.randint(1,4)):
            f=mutate(f,rng)
        ident=serialize(f)['id']
        if ident not in known:
            proposals[ident]=f
    raise RuntimeError('candidate pool exhausted')

def start(panel,hard):
    state=dict(generation=0,evaluations=0,elite=[],records=[],history=[],started=time())
    # Carry the archive across engine upgrades. Rescore every imported formula,
    # including the old leaders, rather than trusting another suite's counts.
    if (ROOT/'public.json').is_file():
        old=read(ROOT/'public.json')
        state['previous']=[dict(row,suite=row.get('suite',old['version']))
                           for row in old.get('previous',[])+old['records']]
        formulas={r['id']:Formula.parse(r['formula']) for r in state['previous']+old['top']}
        # Always give the controls a chance on revised rules.
        for control in (Formula(),Formula(tuple(int(i==5) for i in range(11)))):
            formulas[serialize(control)['id']]=control
        state['elite']=sorted([score(f,panel,hard,0) for f in formulas.values()],key=priorities)[:KEEP]
        state['evaluations']=len(formulas)
        state['baseline']=score(Formula(),panel,hard,0)
        state['previousGeneration']=old.get('previousGeneration',0)+old['generation']
        state['previousEvaluations']=old.get('previousEvaluations',0)+old['evaluations']
    return state

def tiebreak(rows,pool):
    # Same extra seeds for every tied candidate. Audit seeds never feed back.
    best=min(pool,key=priorities)
    tied=[r for r in pool if r['passed']==best['passed'] and not r['hardFailures']
          and 'repeats' not in r]
    if not tied:
        return
    formulas=[Formula.parse(r['formula']) for r in tied]
    for r in tied:
        r['repeats']={'scores':[],'misses':{}}
    for seed in TIE_SEEDS:
        trials=compile_suite(rows,seed)
        for r,f in zip(tied,formulas):
            results=evaluate(f,trials)
            tie=r['repeats']
            tie['scores'].append(sum(results.values()))
            for key,ok in results.items():
                if not ok:
                    tie['misses'][key]=tie['misses'].get(key,0)+1
    for r in tied:
        tie=r['repeats']
        tie['total']=sum(tie['scores'])
        tie['consistent']=len(rows)-len(set(r['failed'])|set(tie['misses']))
        if tie['consistent']==len(rows):
            # Only after every ID passed across all 11 fixed variants. The
            # independent replay below has disjoint seeds and never selects parents.
            r['practiceValue']=measure(Formula.parse(r['formula']),range(510000,510012))['value']


def combined(rows,seeds):
    panel={r['id']:[] for r in rows}
    for seed in seeds:
        for key,trials in compile_suite(rows,seed).items():
            panel[key].extend(trials)
    return panel

def evidence(rows,traces,failed,audit):
    primary=[]
    extra=[]
    purchases=[]
    eligible=[]
    for k,steps in traces.items():
        if any(not s['ok'] for s in steps if not s['challenge']):
            primary.append(k)
        checks=[s for s in steps if s['challenge'] and s['challenge']['axis']=='Evidence purchase']
        if checks:
            eligible.append(k)
        if any(not s['ok'] for s in checks):
            purchases.append(k)
        if any(not s['ok'] for s in steps if s['challenge'] and s['challenge']['axis']!='Evidence purchase'):
            extra.append(k)
    axes=breakdown(rows,failed)
    for a,fresh,probe in zip(axes,breakdown(rows,audit['failed']),breakdown(rows,extra)):
        a['fresh']=fresh['passed']
        a['probe']=probe['passed']
    return dict(axes=axes,scenarioFailures=primary,challengeFailures=extra,
                purchaseFailures=purchases,purchases=eligible,
                name='Transfer benchmark',revision=3)

def generation():
    begin=monotonic()
    rows=catalog()
    hard={r['id'] for r in rows if r['mode']=='hard constraint'}
    build=version()
    folder=ROOT/build
    folder.mkdir(exist_ok=True,parents=True)
    checkpoint=folder/'state.json'
    panel=combined(rows,[SEED,SEED+1,SEED+2])
    if any(not set(step.expected).intersection({n for _,_,n,_ in step.ledger}|{step.forced})
           for steps in panel.values() for step in steps):
        raise RuntimeError('Unreachable training target')
    state=read(checkpoint) if checkpoint.exists() else start(panel,hard)
    g=state['generation']+1
    new=[score(f,panel,hard,g) for f in propose(state,g)]
    if 'baseline' not in state:
        state['baseline']=new[0]
    old=state['elite'][0] if state['elite'] else None
    tiebreak(rows,state['elite']+new)
    ranked=sorted(state['elite']+new,key=priorities)
    state['elite']=ranked[:KEEP]
    best=ranked[0]
    best_formula=Formula.parse(best['formula'])
    if not state['records'] or old is None or best['id']!=old['id']:
        state['records'].append({k:v for k,v in best.items() if k!='failed'})
        # Immutable archive, separate from the rolling parent pool.
        write(folder/('winner-'+best['id']+'.json'),best)
    # This new environment is diagnostic only. Never use its outcomes in selection.
    audit_seed=2000000+3*(state.get('previousGeneration',0)+g)
    audit_seeds=list(range(audit_seed,audit_seed+3))
    audit=score(best_formula,combined(rows,audit_seeds),hard,g)
    state['generation']=g
    state['evaluations']+=len(new)
    state['history']=(state['history']+[dict(g=g,best=best['passed'],batch=max(x['passed'] for x in new),
                      mean=round(sum(x['passed'] for x in new)/len(new),2),audit=audit['passed'])])[-100:]
    state['batch']=[dict(id=r['id'],passed=r['passed'],hard=r['hardFailures']) for r in new]
    if not best['hardFailures'] and best.get('repeats',{}).get('consistent')==len(rows):
        # Hold the same independent episodes for comparison over the lifetime of a leader.
        if state.get('rollout',{}).get('id')!=best['id']:
            state['rollout']=dict(id=best['id'],**compare(best_formula,7800000+1000*audit_seed,64))
    else:
        state.pop('rollout',None)
    state['updated']=time()
    state['seconds']=round(monotonic()-begin,3)
    state['version']=build
    state['audit']=dict(seed=audit_seed,seeds=audit_seeds,passed=audit['passed'],failed=audit['failed'])
    state['seed']=SEED
    # Qualification uses one frozen formula. No mixing per-scenario records.
    # Even perfect simulations require broader human and system evidence.
    state['tieSeeds']=TIE_SEEDS
    state['perfectSimulation']=(not best['hardFailures'] and best['passed']==len(rows) and audit['passed']==len(rows)
                                and best['repeats']['consistent']==len(rows))
    if state['perfectSimulation'] and 'finalist' not in state:
        state['finalist']=dict(id=best['id'],generation=g,checkSeed=audit_seed)
        write(folder/'finalist.json',dict(**state['finalist'],formula=best['formula']))
    write(checkpoint,state)
    public={k:v for k,v in state.items() if k!='elite'}
    public['leader']=best
    public['top']=[{k:v for k,v in row.items() if k!='failed'} for row in ranked[:8]]
    public['traces']=evaluate(best_formula,panel,detail=True)
    public['benchmark']=evidence(rows,public['traces'],best['failed'],audit)
    public['total']=len(rows)
    public['seeds']=[SEED,SEED+1,SEED+2]
    public['steps']=sum(1+int('followup' in step) for steps in public['traces'].values() for step in steps)
    public['catalog']=[{k:r[k] for k in ('id','category','requirement','mode','setup','change',
                                        'criterion','fixture','control','evidence','axis','dimension')} for r in rows]
    write(ROOT/'public.json',public)
    print(f"Generation {g} · {len(new)} candidates · leader {best['passed']}/{len(rows)} · replay {audit['passed']}")

if __name__=='__main__':
    generation()

"""Restartable, content-checked formula tournament. No generated code is executed."""
import argparse,json,hashlib,os,re
from dataclasses import asdict
from pathlib import Path
from random import Random
from statistics import mean
from time import monotonic
from formula import Formula,mutate
from search_tasks import FAMILIES,cases

def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)

def digest(obj):
    return hashlib.sha256(encode(obj).encode()).hexdigest()

def save(file,obj):
    body=encode(obj)
    if file.exists():
        if file.read_text()!=body:
            raise ValueError(f'checkpoint differs at {file}')
        return
    temp=file.with_suffix('.partial')
    temp.write_text(body)
    temp.replace(file)

def read(file):
    return json.loads(file.read_text())

def breed(parents,n,seed):
    rng=Random(seed)
    generation=dict.fromkeys(parents)
    for _ in range(n*100):
        if len(generation)>=n:
            break
        ancestor=rng.choice(parents)
        generation[mutate(ancestor,rng,linear=bool(len(generation)%3==0 and not ancestor.interactions))]=None
    assert len(generation)==n
    return [asdict(f) for f in generation]

def prepare(split,seed):
    return [(c,c.ledger()) for c in cases(split,seed)]

def measure(formula,panel,raw=None):
    scores={k:[] for k in FAMILIES}
    for case,ledger in panel:
        _,work,action=formula.rank(ledger)
        reward=case.rewards[action]
        assert 0<=reward<=1 and work+case.cost<=case.frame.budget
        scores[case.family].append(reward)
        if raw is not None:
            raw.append(dict(task=case.family,index=case.index,chosen=action,reward=reward,
                            spent=work+case.cost))
    metrics={k:mean(rows) for k,rows in scores.items()}
    return dict(metrics=metrics,value=mean(metrics.values())-.001*len(formula.interactions))

def shard(pop,panel,index,count):
    return {str(i):measure(Formula.parse(pop[i]),panel) for i in range(index,len(pop),count)}

def collect(pop,parts):
    scores={}
    for i,part in enumerate(parts):
        if part['population']!=digest(pop) or set(part['scores'])!={str(j) for j in range(i,len(pop),len(parts))}:
            raise ValueError('incomplete or stale worker')
        scores.update(part['scores'])
    return scores

def top(pop,scores,count):
    ranking=sorted(range(len(pop)),key=lambda i:(-scores[str(i)]['value'],i))
    return [Formula.parse(pop[i]) for i in ranking[:count]]

def main(a):
    if not re.fullmatch('[a-zA-Z0-9_-]{1,32}',a.run):
        raise ValueError('bad run name')
    root=Path('results')/a.run
    root.mkdir(exist_ok=True)
    config=root/'config.json'
    code=digest({p.name:p.read_text() for p in map(Path,['objective.py','formula.py','evolve.py',
                'search_tasks.py','sequence.py','programs.py','transfer.py','similarity.py'])})
    if a.mode=='init':
        if not (1<=a.shards<=8 and 8<=a.size<=256 and 1<=a.rounds<=100 and 0<=a.seed<=100000):
            raise ValueError('invalid search limits')
        save(config,dict(version=code,shards=a.shards,size=a.size,seed=a.seed,rounds=a.rounds,
                         tasks=FAMILIES,image=os.environ.get('UCEE_IMAGE')))
        save(root/'pop-0.json',breed([Formula()],a.size,a.seed))
        return
    cfg=read(config)
    if code!=cfg['version'] or cfg['image']!=os.environ.get('UCEE_IMAGE'):
        raise ValueError('worker source/image mismatch')
    n,seed,count=cfg['size'],cfg['seed'],cfg['shards']
    if not 0<=a.step<cfg['rounds']:
        raise ValueError('outside generation range')
    pop=read(root/f'pop-{a.step}.json')
    if a.mode=='work':
        if not 0<=a.index<count:
            raise ValueError('invalid shard')
        file=root/f'g{a.step}-worker-{a.index}.json'
        if not file.exists():
            save(file,dict(population=digest(pop),scores=shard(pop,prepare('train',seed),a.index,count)))
        return
    scores=collect(pop,[read(root/f'g{a.step}-worker-{i}.json') for i in range(count)])
    if a.mode=='merge':
        parents=top(pop,scores,max(2,n//6))
        save(root/f'pop-{a.step+1}.json',breed(parents,n,seed+a.step+1))
        print('generation',a.step,'best training fitness',max(x['value'] for x in scores.values()))
        return
    if a.step!=cfg['rounds']-1:
        raise ValueError('finish the training rounds first')
    if a.mode=='audit':
        assert shard(pop,prepare('train',seed),0,1)==scores
        print('single-worker replay matches all shards')
        return
    if a.mode=='validate':
        panel=prepare('validation',seed)
        contenders=list(dict.fromkeys([Formula(),*top(pop,scores,8)]))
        results=[dict(formula=asdict(f),**measure(f,panel)) for f in contenders]
        save(root/'validation.json',results)
        save(root/'winner.json',max(results,key=lambda r:r['value'])['formula'])
        return
    winner=Formula.parse(read(root/'winner.json'))
    print('fixed finalist',winner.expression())
    panel=prepare('test',seed)
    results={}
    for name,f in [('v7',Formula()),('winner',winner)]:
        raw=[]
        results[name]=measure(f,panel,raw)
        save(root/(name+'-cases.json'),raw)
    save(root/'test.json',results)
    print(encode(results))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=('init','work','merge','audit','validate','test'))
    parser.add_argument('run')
    for key,default in [('rounds',6),('size',48),('shards',2),('step',0),('index',0),('seed',731)]:
        parser.add_argument('--'+key,type=int,default=default)
    args=parser.parse_args()
    t=monotonic()
    main(args)
    print(args.mode,args.step,args.index,round(monotonic()-t,4))

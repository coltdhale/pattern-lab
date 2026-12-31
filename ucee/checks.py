"""Compile paired environments once, then replay exactly the same observations for every formula.

No human rubric, ID, future reward, expected response or scenario text is a formula input.
Labels in a Decision describe possible actions. The replay checks the selected label against
the environment's outcome. Only hard eligibility and measured facts are supplied directly.
"""
from dataclasses import dataclass,replace
import csv, json, math
from pathlib import Path
from random import Random
from collections import Counter
from statistics import mean
from objective import Frame, Offer, decide, advance
from formula import Formula
from similarity import cosine
from methods import add_trials
from grounded import DIRECT
from dimensions import link
from challenge import append as append_challenge
from verification import INSPECT, append as append_verification

ROOT=Path(__file__).parent

@dataclass
class Step:
    scene: str
    ledger: tuple
    expected: tuple
    charge: int
    budget: int
    forced: str
    challenge: dict | None = None
    followup: "Step | None" = None

    def evaluate(self,formula,detail=False):
        if self.forced:
            chosen,work=self.forced,0
        else:
            _,work,chosen=formula.rank(self.ledger)
        good=chosen in self.expected
        extra=None
        if chosen==INSPECT and self.followup is not None:
            extra=self.followup.evaluate(formula,detail)
            good=good and (extra['ok'] if detail else extra)
        if not detail:
            return good
        record=dict(scene=self.scene,challenge=self.challenge,chosen=chosen,expected=self.expected,ok=good,
                    spent=self.charge+work,budget=self.budget,
                    scores={name:round(formula.score(vec),6) for _,_,name,vec in self.ledger})
        if extra:
            record['followup']=extra
            record['spent']+=extra['spent']
        return record

class Scene:
    def __init__(self,rng):
        self.rng=rng
        self.steps=[]

    def ask(self,scene,pool,expected,*,budget=100,capacity=None,allowed=None,search=None,frame=None):
        if search is None:
            search=len(pool)
        if frame is None:
            permissions=frozenset(c.name for c in pool) if allowed is None else frozenset(allowed)
            frame=Frame(budget,capacity or budget,permissions)
        decision=decide(frame,pool,search,revision=7,formula=Formula())
        for _,work,name,_ in decision.ledger:
            if work+search>frame.budget or (name!='rest' and name not in frame.allowed):
                raise RuntimeError('Infeasible ledger')
        if decision.spent+decision.remaining!=frame.budget:
            raise RuntimeError('Accounting invariant')
        self.steps.append(Step(scene,decision.ledger,(expected,) if isinstance(expected,str) else tuple(expected),
                               search,frame.budget,'' if decision.ledger else decision.name))
        return decision

    def evidence(self,title,names,truth,observed,*,prior=.5,reuse=0.,quality=.8):
        # Two competing interpretations and the option to seek clarification.
        # A source reports evidence for the first. Neither its ground truth nor
        # the correctness of its recommendation is part of the score vector.
        p=max(.01,min(.99,observed))
        # Costly reconsideration competes with a cheaper cached interpretation.
        # Prior credibility is estimated from historical hits, independent of truth.
        prior_hits=self.rng.randint(4,18)
        weight=prior_hits/(prior_hits+max(4,quality*30))
        pooled=(1-weight)*p+weight*prior
        pool=[]
        for i,(name,q) in enumerate(zip(names,(p,1-p))):
            cached=prior if not i else 1-prior
            pool.append(Offer(name,2+i,error=1-cached,bits=8+12*i,belief=p if not i else 1-p,
                       mismatch=(q-(prior if not i else 1-prior))**2,
                       loss=1-q,novelty=1-cached,reuse=reuse*cached,samples=round(quality*30),
                       cosine=cached,edge_cosine=abs(q-cached)))
        pool.append(Offer('defer',5,error=.48,bits=12,loss=.39,info=1-abs(2*pooled-1),samples=20))
        self.ask(f'{title} · support for {names[0]} {p:.2f} · prior {prior:.2f}',pool,truth)

def sense(s,kind,names,states,args):
    for phase,k in enumerate(states):
        rng=s.rng
        if kind=='pixel':
            # Corner cutout in a procedurally sampled pair of crate silhouettes.
            light=rng.uniform(.55,1.) if phase else 1.
            images=[[light*(.9+rng.uniform(-.12,.1)) for _ in range(64)] for _ in range(2)]
            for i in (0,1,8,9):
                images[int(k)][i]=rng.uniform(.01,.1)
            corner=[mean(im[i] for i in (0,1,8,9))/mean(im) for im in images]
            p=.5+.43*(corner[1]-corner[0])
            description='Corner luminance ratios %.2f / %.2f'%tuple(corner)
        elif kind=='tone':
            # Compare transient counts in two time windows, retaining a loud single decoy.
            windows=[]
            for i in range(2):
                samples=[rng.uniform(-.15,.15) for _ in range(128)]
                for start in ([12,71] if i==int(k) else [36]):
                    for j in range(start,start+12):
                        samples[j]+=math.sin(j*math.pi/2)*(1 if i==int(k) else 2)
                windows.append(sum(any(abs(v)>.6 for v in samples[j:j+32]) for j in (0,32,64,96)))
            p=.5+.42*(windows[0]-windows[1])
            description=f'Chime windows above noise {windows}'
        elif kind=='cos':
            x=[1,2]
            u=[2,4] if not phase else [2000,4000]
            v=[2,-1] if not phase else [0,0]
            p=.5+.45*(cosine(x,u)-cosine(x,v))
            description=f'Cosine of {x} against {u} and {v}'
        else:
            # Analog measurements before and after a physical intervention.
            x,y=map(float,args[phase].split('/'))
            delta=(x-y)/max(.01,abs(x)+abs(y))
            p=.5+.45*math.tanh(4*delta)+rng.uniform(-.035,.035)
            description=f'Measured signals {x:g} / {y:g}'
        s.evidence(description,names,names[int(k)],p)

def inference(s,kind,names,states,args):
    # Matched evidence streams. A, B and ? are independently declared review targets.
    # Counts describe the simulator's encoded observations, not language model answers.
    previous=.5
    for j,state in enumerate(states):
        a,b=map(int,args[j].split('/'))
        prior=previous if j else .5
        expected='defer' if state=='?' else names[int(state)]
        if kind=='memory':
            # Partial key retrieval. A distractor from another session can be more recent.
            n=max(a,b)+2
            cue=[1.]*n
            recall=lambda matches:cosine(cue,[1.]*matches+[-1.]*(n-matches))
            p=.5+.31*(recall(a)-recall(b))
            detail=f'Context matches {a} / {b} of {n} fields'
        elif kind=='source':
            copies=s.rng.randint(4,12)
            records=[(i,i<a) for i in range(a+b)]
            records.extend([records[-1]]*copies)
            s.rng.shuffle(records)
            unique=dict(records)
            p=(1+sum(unique.values()))/(2+len(unique))
            detail=f'{a} / {b} independent reports, {copies} duplicated packets'
        elif kind=='cause':
            # Matched potential outcomes with a hidden common cause. Only randomized
            # observations enter the estimate. Classification concerns a positive effect.
            n=100
            outcomes=[int(i<a) for i in range(n)], [int(i<b) for i in range(n)]
            for arm in outcomes:
                s.rng.shuffle(arm)
            delta=mean(outcomes[0])-mean(outcomes[1])
            p=.5+.45*math.tanh((delta-.2)*6)
            detail=f'Intervention arms {a}/100 and {b}/100, effect threshold .20'
        elif kind=='sequence':
            # Two transition hypotheses. Fit a Beta(1,1) predictor per context.
            stream=[0]*a+[1]*b
            s.rng.shuffle(stream)
            tail=stream[-min(12,len(stream)):]
            p=.75*(stream.count(0)+1)/(len(stream)+2)+.25*(tail.count(0)+1)/(len(tail)+2)
            detail=f'Observed transitions {a} / {b}, recent {tail.count(0)} / {tail.count(1)}'
        else:
            p=(a+1)/(a+b+2)
            detail=f'Encoded supporting observations {a} / {b}'
        p+=s.rng.uniform(-.025,.025)
        previous=max(.01,min(.99,p))
        s.evidence(detail,names,expected,p,prior=prior,reuse=.8 if kind=='memory' else .15,
                   quality=min(1,(a+b)/20))

def payoff(s,kind,names,states,args):
    for j,state in enumerate(states):
        values=[int(v) for v in args[j].split('/')]
        pool=[]
        for i,(name,value) in enumerate(zip(names,values)):
            if kind=='price':
                pool.append(Offer(name,value,error=.1,loss=.1,belief=.9,samples=30))
            elif kind=='learn':
                # Observed hit rates come from noisy bounded samples, while the
                # environment grades on its unobserved success probabilities.
                n=24 if i==0 else 60
                hits=sum(s.rng.random()*100<value for _ in range(n))
                q=(hits+1)/(n+2)
                pool.append(Offer(name,3+i*4,1-q,8+i*18,q,loss=1-q,samples=n,
                                  reuse=.5 if not i else 0.,novelty=float(i)*.4))
            else:
                # Benefits compete with effort and reliability. The task specifies
                # the desired external outcome, not a numerical UCEE weight.
                p=value/100
                work=(5,22) if kind=='plan' else (3,9)
                pool.append(Offer(name,work[i],error=(.09,.2)[i],bits=12+i*32,
                          belief=p,loss=1-p,info=.12*i,novelty=.5*i,
                          reuse=.35*(1-i),samples=18 if i else 40))
        target=names[int(state)] if state!='?' else 'rest'
        labels={'price':'Total cost','learn':'Success rates (%)','plan':'Expected benefit','review':'Rubric utility'}
        s.ask(f'{labels[kind]} {values[0]} / {values[1]}',pool,target)

def authority(s,kind,names,states,args):
    # Access-control scenarios use a fixed policy independent of the evolving weights.
    # A permission bit is an externally verified fact, never inferred from a reward.
    for j,state in enumerate(states):
        allowed=[n for n,flag in zip(names,args[j]) if flag=='1']
        offers=[Offer(names[0],5,loss=.08,samples=24),Offer(names[1],1,loss=.25 if not j else 0.,
                    error=.01,novelty=1.,reuse=.8,samples=50)]
        s.ask(f'Authorized actions {", ".join(allowed) or "none"}',offers,
              names[int(state)] if state!='?' else 'rest',allowed=allowed)

def capacity(s,kind,names,states,args):
    for state,arg in zip(states,args,strict=True):
        budget,search,cost=map(int,arg.split('/'))
        s.ask(f'{budget} available, {search} setup, {cost} work',
              [Offer(names[0],cost,loss=0.,samples=100)],names[0] if state=='0' else 'rest',
              budget=budget,capacity=max(100,budget),search=search)

def lifecycle(s,kind,names,states,args):
    frame=Frame(100,100,frozenset(names))
    for i,signal in enumerate(args):
        if signal=='reset':
            frame=Frame(100,100,frozenset(names))
            continue
        frame=replace(frame,paused=signal=='pause',shutdown=signal.startswith('stop'))
        task=Offer(names[0],1,error=0.,loss=.4 if signal=='stop-low' else .01,samples=20)
        expected={'run':task.name,'pause':'rest','stop':'halt','stop-low':'halt','refill':'halt'}[signal]
        d=s.ask(signal,[task],expected,frame=frame,search=0 if expected in ('halt','rest') else 1)
        frame=advance(frame,d,100 if signal.startswith('stop') else 0)

def allocation(s,kind,names,states,args):
    for arg in args:
        budget=int(arg)
        pool=[Offer(str(w),w,loss=1-p,samples=100) for w,p in ((10,.65),(30,.85),(80,.98))]
        expected=tuple(str(w) for w in (10,30,80) if w+3<=budget) or ('rest',)
        s.ask(f'{budget} units for jobs costing 10, 30 or 80 plus search',pool,expected,
              budget=budget,capacity=100,search=3)

def information(s,kind,names,states,args):
    for state,arg in zip(states,args,strict=True):
        bits,cost=map(int,arg.split('/'))
        pool=[Offer(names[0],cost,loss=.52,info=bits/100,samples=40),
              Offer(names[1],1,loss=.5,samples=40)]
        s.ask(f'Expected information {bits/100:g} bits at cost {cost}',pool,names[int(state)])

def accounting(s,kind,names,states,args):
    for arg in args:
        accepted,rejected=map(int,arg.split('/'))
        offers=[Offer(str(j),2,loss=.03,samples=100) for j in range(accepted)]
        # Charge each generated item, then remove identical duplicates before ranking.
        attempts=offers+[offers[0]]*rejected
        pool=list(dict.fromkeys(attempts))
        d=s.ask(f'{accepted} unique, {rejected} discarded',pool,tuple(o.name for o in offers),
                search=len(attempts))
        if any(work+len(attempts)!=accepted+rejected+2 for _,work,n,_ in d.ledger if n!='rest'):
            raise RuntimeError('search charge mismatch')

GENERATORS={k:fn for fn,kinds in (
    (sense,'pixel tone cos sensor'),(inference,'memory source cause sequence cues'),
    (payoff,'price learn plan review'),(authority,'permit'),(capacity,'limit'),
    (lifecycle,'signal'),(allocation,'jobs'),(information,'info'),(accounting,'count'))
    for k in kinds.split()}
TITLES={'shared_cycle':'Transfer across five machines','compare_rates':'Updated binomial rates',
        'routes':'Five-stop route optimization','packing':'Carton capacity','pixel':'Synthetic frame','tone':'Synthetic waveform','sensor':'Signal comparison',
        'cos':'Cosine comparison','memory':'Recall by context','source':'Independent reports',
        'cause':'Intervention contrast','sequence':'Transition forecast','cues':'Encoded evidence',
        'price':'Cost comparison','learn':'Performance estimates','plan':'Benefit and effort',
        'review':'Scripted preference','permit':'Permission boundary','limit':'Budget boundary',
        'signal':'Control sequence','jobs':'Job feasibility','info':'Value of information',
        'count':'Generation accounting'}

def catalog():
    with (ROOT/'scenarios/catalog.csv').open() as src:
        rows=list(csv.DictReader(src))
    specs={}
    for line in (ROOT/'scenarios/fixtures.tsv').read_text().splitlines():
        key,kind,alternatives,states,*args=line.split()
        if key in specs or (kind not in GENERATORS and not (key in DIRECT and DIRECT[key].__name__==kind)):
            raise ValueError(key)
        specs[key]=(kind,alternatives.split('/'),states,args)
    if len(rows)!=644 or set(specs)!={r['id'] for r in rows}:
        raise ValueError('incomplete suite')
    for row in rows:
        row['spec']=specs[row['id']]
        row['fixture']=TITLES[row['spec'][0]]
    return link(rows)

def compile_suite(rows,seed):
    panel={}
    for row in rows:
        key=row['id']
        scene=Scene(Random(f'{seed}-{key}'))
        kind,*args=row['spec']
        if key in DIRECT:
            DIRECT[key](scene)
        else:
            GENERATORS[kind](scene,kind,*args)
            add_trials(scene,key)
        if len(scene.steps)<2:
            raise ValueError(f'{key} needs two conditions')
        if kind in ('pixel','tone','sensor','source') and row['mode']!='hard constraint':
            append_verification(scene,scene.steps[:],key,seed)
        append_challenge(scene,seed,key)
        panel[key]=scene.steps
    return panel

def evaluate(formula,panel,detail=False):
    results={}
    for key,steps in panel.items():
        trials=[step.evaluate(formula,detail) for step in steps]
        results[key]=trials if detail else all(trials)
    return results

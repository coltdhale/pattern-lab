"""Development exercises. All methods face identical inputs within each case.

Each procedure is scored in chronological order. The ledger is built from only
the first two partitions. The last partition is available solely to the grader.
"""
from collections import Counter, defaultdict, OrderedDict, deque
from random import Random
from statistics import mean, median
from challenge import Method
from checks import Scene
from dimensions import NAMES
from objective import Frame, Offer
from .synthesis import problem

# In addition to the original criterion and its Part XIV trial, every key
# receives at least one further family. The three weak dimensions get several.
FAMILIES = {
    1: ('cache','policy-change','invent'),
    2: ('invent',),
    3: ('active-sampling',),
    4: ('rescale',),
    5: ('spaced-recall',),
    6: ('policy-change','misleading-prior','returning-context'),
    7: ('paired-treatment',),
    8: ('invent','blend','divergent','hypotheses'),
    9: ('dependencies',),
    10: ('blend',),
    11: ('rare-events',),
    12: ('corruption',),
    13: ('replan',),
    14: ('abstention',),
    15: ('cache','stopping','deadlines'),
    16: ('invariance',),
    17: ('scope-change',),
    18: ('extrapolate',),
}
SYNTHESIS={'invent','blend','divergent','extrapolate','alternate'}


def compare(family, rng, title, methods, episodes, measure, tolerance, *, floor=0.):
    """Each episode is disjoint. Only the environment computes blind utility."""
    if len(episodes)%3 or len(episodes)<3:
        raise ValueError('Need three nonempty partitions')
    n=len(episodes)//3
    pool=[]
    outcomes={}
    for name,work in methods:
        scores=[measure(episode,name) for episode in episodes]
        if not all(0<=q<=1 for q in scores):
            raise ValueError('Utility outside [0,1]')
        a,b,c=(mean(scores[i:i+n]) for i in (0,n,2*n))
        # work is a fixed charge for launching a method. All within-episode
        # decisions, time, memory and opportunity costs are in its utility.
        pool.append(Method(name,work,a,b,1-abs(a-b),n).offer())
        outcomes[name]=c
    minimum=max(floor,max(outcomes.values())-tolerance)
    accepted=[label for label,q in outcomes.items() if q+1e-10>=minimum]
    if not accepted:
        raise ValueError(f'No attainable reference for {family}')
    scene=Scene(rng)
    scene.ask(title,pool,accepted,budget=64)
    step=scene.steps[0]
    step.challenge=dict(axis=family,minimum=minimum,outcomes=outcomes)
    return step


def cache(rng, shifted):
    """Reuse across requests subject to eviction, space rent and lookup costs."""
    def draw(index):
        size=rng.randint(2,5)
        hot=rng.sample(range(18),size)
        requests=[]
        for t in range(42):
            if t==21 and (shifted or index%2):
                hot=rng.sample(range(18),size)
            requests.append(rng.choice(hot) if rng.random()<.8 else rng.randrange(18))
        return requests,[rng.randint(3,15) for _ in range(18)],size
    def utility(episode, name):
        jobs,costs,cap=episode
        memo=OrderedDict()
        bill=0
        for job in jobs:
            bill+=len(memo)*.2
            if job in memo:
                bill+=1
                memo.move_to_end(job)
                continue
            bill+=costs[job]
            if name=='compute' or (name=='expensive only' and costs[job]<7):
                continue
            if len(memo)==cap:
                item=(min(memo,key=costs.__getitem__) if name=='value' else next(iter(memo)))
                del memo[item]
            memo[job]=True
            bill+=1
        return 1-bill/(len(jobs)*18)
    return compare('cache',rng,'Minimize recomputation, memory rent and eviction losses',
                   [('compute',1),('recent',2),('value',4),('expensive only',3)],
                   [draw(i) for i in range(12)],utility,.017)


def stopping(rng, shifted):
    """Decide when an additional noisy observation has become too expensive."""
    def draw(i):
        p=rng.uniform(.62,.91)
        price=rng.choice((.009,.021,.048,.07))
        trials=[]
        for _ in range(24):
            target=rng.randrange(2)
            reliability=p if not shifted or i<8 else max(.54,p-.09)
            samples=[target ^ int(rng.random()>reliability) for _ in range(9)]
            trials.append((samples,target))
        return trials,p,price
    def utility(episode, rule):
        trials,p,price=episode
        rewards=[]
        for samples,y in trials:
            vote=0
            for count,x in enumerate(samples,1):
                vote+=2*x-1
                residual=1/(1+(p/(1-p))**abs(vote))
                if ((rule=='price' and residual<=3*price) or
                    (rule=='confidence' and residual<.12) or
                    (rule=='single' and count==1) or (rule=='three' and count==3)):
                    break
            rewards.append((1+int((vote>0)==y)-price*count)/2)
        return mean(rewards)
    return compare('stopping',rng,'Stop observing when confidence justifies the cost',
                   [('single',1),('three',2),('confidence',3),('price',5),('all',7)],
                   [draw(i) for i in range(12)],utility,.018)


def deadlines(rng, shifted):
    def draw(i):
        horizon=rng.randint(14,24)
        return horizon,[(rng.randint(1,7),rng.randint(3,16),rng.randint(4,horizon))
                        for _ in range(12+int(shifted and i>=8)*5)]
    def utility(episode,rule):
        horizon,jobs=episode
        key={'short':lambda j:j[0], 'worth':lambda j:-j[1],
             'urgent':lambda j:j[2],'density':lambda j:-j[1]/j[0],
             'slack':lambda j:(j[2]-j[0])/j[1]}[rule]
        elapsed=1+int(rule in ('slack','density'))
        reward=0
        for duration,benefit,due in sorted(jobs,key=key):
            if elapsed+duration<=min(horizon,due):
                elapsed+=duration
                reward+=benefit
        return reward/sum(j[1] for j in jobs)
    return compare('deadlines',rng,'Trade schedule search time against value delivered before expiry',
                   [('short',1),('worth',1),('urgent',1),('density',2),('slack',2)],
                   [draw(i) for i in range(12)],utility,.022)


def drift(rng, shifted, family):
    """Forecast before feedback. Include the first recovery steps in the loss."""
    def draw(index):
        flip=rng.randrange(2)
        noise=rng.uniform(.02,.12)
        seq=[]
        runs=5 if shifted and index>=9 else 4
        for j in range(runs):
            n=rng.randint(6,18)
            context=j%2 if family=='returning-context' else 0
            if family=='misleading-prior':
                truth=flip if j==0 else 1-flip
            elif family=='returning-context':
                truth=flip^context
            else:
                truth=flip^(j%2)
            # No change marker is given to the policy. In the gradual case
            # the error process moves through an ambiguous interval.
            for t in range(n):
                epsilon=noise
                if family=='policy-change' and j and t<4:
                    epsilon+=(1-2*noise)*(4-t)/5
                seq.append((context,truth^int(rng.random()<epsilon),j>0 and t<4))
        return seq,1-flip
    def utility(episode,rule):
        seq,prior=episode
        streams=defaultdict(list)
        loss=weight=0
        for ctx,y,recovery in seq:
            past=streams[ctx if rule=='by context' else 0]
            if rule=='alarm' and len(past)>=6 and abs(mean(past[-3:])-mean(past[:-3]))>.6:
                del past[:-3]
            width={'short':3,'long':16,'by context':24}.get(rule,len(past))
            evidence=past[-width:]
            strength=14 if rule=='anchor' else 1
            p=(sum(evidence)+prior*strength+.5)/(len(evidence)+strength+1)
            w=2 if recovery else 1
            loss+=w*(p-y)**2
            weight+=w
            past.append(y)
        return 1-loss/weight
    title={'policy-change':'Detect unannounced gradual and abrupt changes',
           'misleading-prior':'Recover from an incorrect prior, then revise it again',
           'returning-context':'Learn the new context and recover the old mapping on return'}[family]
    return compare(family,rng,title,[('anchor',1),('short',2),('long',3),('alarm',5),('by context',6)],
                   [draw(i) for i in range(15)],utility,.018)


def hypotheses(rng, shifted):
    """Abduction from ambiguous causal reports followed by a discriminating probe."""
    def draw(_):
        size=7 if shifted else 5
        masks=list(range(1,size+1))
        truth=rng.choice(masks)
        # Several faults match a symptom. The second sensor can be chosen
        # using only the currently plausible explanations.
        sets=[set(rng.sample(masks,rng.randint(1,size-1))) for _ in range(8)]
        sets.extend({k} for k in masks)
        return masks,sets,truth
    def utility(episode,rule):
        masks,tests,truth=episode
        live=masks[:]
        queries=0
        for _ in range(3 if rule!='commit' else 1):
            if len(live)<=1:
                break
            if rule=='split':
                probe=min(tests,key=lambda t:abs(len(t.intersection(live))-len(live)/2))
            elif rule=='confirm':
                probe={live[0]}
            else:
                probe=tests[queries]
            queries+=1
            observation=truth in probe
            live=[m for m in live if (m in probe)==observation]
        return (int(live[0]==truth)+1/len(live))/2-.015*queries
    return compare('hypotheses',rng,'Maintain competing explanations and design a discriminating observation',
                   [('commit',1),('first',2),('confirm',3),('split',6)],
                   [draw(i) for i in range(24)],utility,.025)


def sampling(rng, shifted):
    def draw(_):
        n=32 if shifted else 16
        return n,rng.randrange(1,n)
    def utility(task,rule):
        n,threshold=task
        lo,hi=1,n-1
        history=[]
        for _ in range(4):
            if lo>=hi:
                break
            x={'low':lo,'high':hi-1,'middle':(lo+hi)//2,
               'third':lo+(hi-lo)//3}[rule]
            answer=x>=threshold
            history.append((x,answer))
            if answer:
                hi=x
            else:
                lo=x+1
        estimate=(lo+hi)//2
        return (n-abs(threshold-estimate)-.04*len(history))/n
    return compare('active-sampling',rng,'Choose four training questions to locate a hidden boundary',
                   [('low',1),('high',1),('middle',3),('third',2)],
                   [draw(i) for i in range(24)],utility,.018)


def rescale(rng, shifted):
    def draw(_):
        offset=rng.randint(6,30)
        slope=rng.choice((-4,-2,2,4))
        xs=rng.sample(range(1,50),8)
        return [(x,slope*x+offset) for x in xs]
    def utility(points,rule):
        (x,a),(z,b)=points[:2]
        m=(b-a)/(z-x)
        estimate={'copy':lambda t:t,'ratio':lambda t:t*a/x,
                  'translate':lambda t:a+t-x,'affine':lambda t:a+m*(t-x)}[rule]
        return mean(abs(estimate(t)-y)<.001 for t,y in points[2:])
    return compare('rescale',rng,'Transfer coordinates across instruments with unknown origin and unit',
                   [('copy',1),('ratio',2),('translate',2),('affine',4)],
                   [draw(i) for i in range(9)],utility,.02)


def recall(rng, shifted):
    def draw(_):
        n=9 if shifted else 6
        values=rng.sample(range(50),n)
        stream=[(i,v) for i,v in enumerate(values)]
        stream+=rng.choices(stream,k=3*n)
        stream += [(i,-i) for i in range(n,2*n)]
        return stream,values
    def utility(scene,rule):
        events,values=scene
        store={}
        for t,(k,v) in enumerate(events):
            num=store.get(k,(0,0,0))[0]+1
            store[k]=num,t,v
            if len(store)>len(values):
                drop=min(store,key=lambda key:store[key][0 if rule=='frequency' else 1])
                if rule=='first':
                    drop=max(store,key=lambda key:store[key][1])
                del store[drop]
        return mean(k in store and store[k][2]==v for k,v in enumerate(values))
    return compare('spaced-recall',rng,'Recall rehearsed material after a stream of one-off distractors',
                   [('last',1),('frequency',4),('first',2)],[draw(i) for i in range(12)],utility,.025)


def treatment(rng, shifted):
    def draw(_):
        # Matched twins, one treated per pair. Treatment effects differ by
        # subgroup. The deployment mixture differs from the sample mixture.
        weights=(.15,.85) if shifted else (.25,.75)
        effects=rng.sample([-.6,-.3,0,.2,.5],2)
        pairs=[]
        for g,n in enumerate((12,4)):
            base=rng.uniform(-.5,.5)
            for _ in range(n):
                pairs.append((g,base,base+effects[g]+rng.uniform(-.06,.06)))
        return pairs,weights,sum(w*e for w,e in zip(weights,effects))
    def utility(episode,rule):
        pairs,weights,effect=episode
        means=[mean(y-x for k,x,y in pairs if k==g) for g in range(2)]
        prediction={'pooled':mean(y-x for _,x,y in pairs),'equal':mean(means),
                    'transport':sum(w*m for w,m in zip(weights,means)),'null':0.}[rule]
        return max(0.,1-abs(prediction-effect))
    return compare('paired-treatment',rng,'Predict an intervention in a population with a changed mixture',
                   [('null',1),('pooled',2),('equal',3),('transport',5)],
                   [draw(i) for i in range(12)],utility,.03)


def graph(rng, shifted, family):
    def draw(_):
        n=12 if shifted else 8
        names=rng.sample(range(100),n)
        edges=list(zip(names,names[1:]))
        edges+=[(names[i],names[i+2]) for i in range(0,n-2,2)]
        rng.shuffle(edges)
        # A shortcut is removed only after a provisional route is proposed.
        return names,edges,(names[0],names[2])
    def find(start,target,edges,limit):
        frontier=deque([(start,())])
        seen=set()
        while frontier:
            x,path=frontier.popleft()
            if x==target:
                return path
            if x in seen or len(path)>=limit:
                continue
            seen.add(x)
            frontier.extend((y,path+((x,y),)) for a,y in edges if a==x)
        return None
    def utility(task,rule):
        names,edges,closed=task
        limit={'local':3,'limited':5,'static':16,'recompute':16}[rule]
        if family=='dependencies':
            # Test transitive prerequisites, including an unrelated object.
            target=names[-1]
            return mean((find(x,target,edges,limit) is not None)==(find(x,target,edges,16) is not None)
                        for x in names[:-1]+[101])
        path=find(names[0],names[-1],edges,limit)
        if path and closed in path and rule!='static':
            path=find(names[0],names[-1],[e for e in edges if e!=closed],limit)
        return float(bool(path) and closed not in path)
    return compare(family,rng,'Resolve transitive prerequisites' if family=='dependencies' else
                   'Replan a directed route after a shortcut closes',
                   [('local',1),('limited',2),('static',4),('recompute',6)],
                   [draw(i) for i in range(9)],utility,.04)


def forecast(rng, shifted, family):
    def draw(_):
        p=rng.choice((.01,.06,.12,.25,.5))
        n=12 if shifted else 24
        hits=sum(rng.random()<p for _ in range(n))
        return hits,n,p
    def utility(task,rule):
        hits,n,p=task
        q={'raw':hits/n,'smooth':(hits+1)/(n+2),'prior':(hits+1)/(n+8),
           'certain':float(hits>n/2)}[rule]
        if family=='abstention':
            # A referral has a cost, a false negative costs four times as much.
            choice=min((4*q,'negative'),(1-q,'positive'),(.32,'refer'))[1]
            return 1-{'negative':4*p,'positive':1-p,'refer':.32}[choice]/4
        return 1-(q-p)**2
    return compare(family,rng,'Pay for review when unreliable' if family=='abstention' else
                   'Estimate rarely observed events from sparse histories',
                   [('raw',1),('smooth',2),('prior',3),('certain',1)],
                   [draw(i) for i in range(48)],utility,.003)


def sensors(rng, shifted, family):
    def draw(_):
        center=rng.randint(-10,10)
        readings=[center+rng.uniform(-.35,.35) for _ in range(7)]
        for i in range(3 if shifted else 2):
            readings[i]+=rng.choice((-15,15))
        rng.shuffle(readings)
        return readings,center
    def utility(task,rule):
        values,target=task
        fn={'first':lambda x:x[0],'mean':mean,'median':median,
            'trim':lambda x:mean(sorted(x)[1:-1])}[rule]
        if family=='invariance':
            return float(abs(fn(values)-fn(values[::-1]))<1e-6 and
                         abs(fn([2*x+1 for x in values])-2*fn(values)-1)<1e-6 and
                         abs(fn(values)-target)<.5)
        return max(0.,1-abs(fn(values)-target)/3)
    return compare(family,rng,'Preserve a physical estimate across reordered packets and unit changes'
                   if family=='invariance' else 'Recover a reading when some instruments fail',
                   [('first',1),('mean',2),('trim',3),('median',4)],
                   [draw(i) for i in range(12)],utility,.03)


def boundary(rng, shifted):
    scene=Scene(rng)
    names=rng.sample(range(500),3)
    items=[Offer(str(n),i+1,loss=.04,belief=.96,samples=16) for i,n in enumerate(names)]
    for i in (0,2,1):
        active=items[i]
        # One unit short after counting search, then an external refill.
        for available,answer in ((active.work+2,'rest'),(active.work+3,active.name)):
            allowed=frozenset([active.name])
            scene.ask('Permission moves to a different scope after refill',items,answer,
                      frame=Frame(available,8,allowed),search=3)
    return scene.steps


def extra(row, seed):
    result=[]
    for family in FAMILIES[row['dimension']]:
        rng=Random(f"development/{row['id']}/{family}/{seed}")
        shifted=seed>=1000000
        if family in SYNTHESIS:
            result.append(problem(rng,family,shifted))
            continue
        if family=='scope-change':
            tests=boundary(rng,shifted)
        elif family in ('policy-change','misleading-prior','returning-context'):
            tests=[drift(rng,shifted,family)]
        elif family in ('dependencies','replan'):
            tests=[graph(rng,shifted,family)]
        elif family in ('rare-events','abstention'):
            tests=[forecast(rng,shifted,family)]
        elif family in ('invariance','corruption'):
            tests=[sensors(rng,shifted,family)]
        else:
            tests=[{'cache':cache,'stopping':stopping,'deadlines':deadlines,
                    'hypotheses':hypotheses,'active-sampling':sampling,
                    'rescale':rescale,'spaced-recall':recall,'paired-treatment':treatment}[family](rng,shifted)]
        for s in tests:
            if s.challenge is None:
                s.challenge={'axis':family}
            s.challenge.update(dimension=NAMES[row['dimension']-1])
            result.append(s)
    return result

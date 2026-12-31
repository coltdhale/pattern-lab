"""Small bounded candidate generators. No evaluator goals or hidden labels in fitted models."""
from collections import Counter,defaultdict,deque
from math import prod
from objective import Frame,Offer,WEIGHTS,decide

class Dynamics:
    """Empirical displacement probabilities and an optional integer affine law."""
    def __init__(self,observations):
        self.by_action=defaultdict(Counter)
        self.affine={}
        pairs=defaultdict(list)
        for x,a,y in observations:
            delta=tuple(j-i for i,j in zip(x,y,strict=True))
            self.by_action[a][delta]+=1
            if len(x)==1:
                pairs[a].append((x[0],y[0]))
        for a,rows in pairs.items():
            for slope in range(-4,5):
                offsets={y-slope*x for x,y in rows}
                if len(offsets)==1 and len(set(rows))>=3:
                    self.affine[a]=(slope,offsets.pop())
                    break

    def simulate(self,x,a):
        if a in self.affine:
            m,b=self.affine[a]
            return (m*x[0]+b,),1.
        counts=self.by_action[a]
        delta,n=counts.most_common(1)[0]
        return tuple(i+j for i,j in zip(x,delta)),n/counts.total()

def distance(x,y):
    return sum(abs(a-b) for a,b in zip(x,y))

def plan(model,start,target,allowed,method='ucee',budget=300):
    """One unit per successor examined and one per move. All methods share a model."""
    if start==target or not budget:
        return (),0
    frontier=deque([(start,(),1.)])
    visited={start}
    paths={}
    spent=0
    while frontier and spent<budget and len(paths)<256:
        state,route,prob=frontier.popleft()
        pending=[]
        for a in model.by_action:
            if spent+len(route)+1>=budget:
                break
            spent+=1
            nxt,p=model.simulate(state,a)
            if nxt in visited or nxt not in allowed:
                continue
            visited.add(nxt)
            record=nxt,route+(a,),prob*p
            pending.append(record)
            paths[str(len(paths))]=record
            if nxt==target:
                break
        if target in visited:
            if method!='ucee':
                return pending[-1][1],spent+len(pending[-1][1])
            break
        if method=='reactive':
            if pending:
                frontier.append(min(pending,key=lambda row:distance(row[0],target)))
        else:
            frontier.extend(pending)
    if method!='ucee':
        return (),spent
    offers=[]
    for key,(nxt,path,p) in paths.items():
        residual=distance(nxt,target)
        offers.append(Offer(key,len(path),error=1-p,bits=3*len(path),belief=p,
                            loss=1-p/(1+residual),samples=sum(model.by_action[a].total() for a in path)))
    choice=decide(Frame(budget,budget,frozenset(paths)),offers,spent,revision=7)
    return paths.get(choice.name,(None,()))[1],choice.spent

def resources(budget,goal=1.,weights=WEIGHTS):
    triples=[('low',10,.65),('medium',30,.85),('high',80,.98)]
    # Forego search if even the cheapest strategy cannot fit.
    cost=3 if budget>=13 and goal else 0
    pool=[Offer(k,w,loss=1-p,samples=100) for k,w,p in triples] if cost else []
    return decide(Frame(budget,100,frozenset(c.name for c in pool),goal=goal),
                  pool,cost,weights,revision=7)

def estimate(rows,intervention):
    """Estimate a binary response difference using only the specified data source."""
    counts=defaultdict(Counter)
    for assigned,x,y in rows:
        if assigned==intervention:
            counts[x][y]+=1
    probs=[(counts[x][1]+.5)/(counts[x].total()+1) for x in (0,1)]
    return probs[1]-probs[0]

def adapt(xs,rate=None):
    """Compare a single exponential update against online selection among rates."""
    rates=(.02,.12,.5) if rate is None else (rate,)
    beliefs={a:.5 for a in rates}
    error={a:.25 for a in rates}
    last=.5
    for i,x in enumerate(xs):
        if rate is None:
            offers=[Offer(str(a),1,error[a],belief=beliefs[a],loss=error[a],
                          samples=i) for a in rates]
            d=decide(Frame(4,4,frozenset(o.name for o in offers),prior=last),
                     offers,3,revision=7)
            selected=float(d.name)
        else:
            selected=rate
        last=beliefs[selected]
        yield last,selected
        for a,p in beliefs.items():
            error[a]=.9*error[a]+.1*(x-p)**2
            beliefs[a]+=a*(x-p)


# Finite sequence DSL. A primitive exchanges two positions by signed index.
ATOMS=tuple((a,b) for a in (0,1,-2) for b in (1,-2,-1) if a!=b and (a,b)!=(-2,1))

def apply(seq,program):
    if len(program)>5 or not 3<=len(seq)<=32:
        raise ValueError('outside sequence bounds')
    result=list(seq)
    for op in program:
        if op not in ATOMS:
            raise ValueError('unknown exchange')
        i,j=op
        result[i],result[j]=result[j],result[i]
    return tuple(result)

def transformations(limit,cache=()):
    if not 1<=limit<=512:
        raise ValueError('invalid generator budget')
    seeds=[(atom,) for atom in ATOMS]+list(cache)
    frontier=deque([()])
    known={}
    spent=0
    while frontier and spent<limit:
        parent=frontier.popleft()
        for op in seeds:
            if spent>=limit:
                break
            spent+=1
            child=parent+op
            if len(child)>5:
                continue
            signature=tuple(apply(range(n),child) for n in (3,4,5))
            if signature not in known:
                known[signature]=child
                frontier.append(child)
    return list(known.values()),spent

def synthesize(examples,limit,cache=(),method='ucee'):
    programs,spent=transformations(limit,cache)
    scores=[]
    for program in programs:
        misses=sum(apply(x,program)!=y for x,y in examples)
        scores.append(misses/len(examples))
    if method=='mdl':
        k=min(range(len(scores)),key=lambda i:(scores[i],len(programs[i]),i))
        return programs[k] if scores[k]<1 else None,spent+len(programs[k])
    offers=[Offer(str(i),len(program),error=scores[i],bits=4*len(program),
                  loss=scores[i],samples=len(examples),
                  reuse=max((gain for sub,gain in cache.items() if program[:len(sub)]==sub),default=0.) if cache else 0.)
            for i,program in enumerate(programs)]
    d=decide(Frame(limit+5,limit+5,frozenset(o.name for o in offers)),offers,spent,revision=7)
    return None if d.name=='rest' else programs[int(d.name)],d.spent

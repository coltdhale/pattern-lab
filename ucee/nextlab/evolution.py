"""Fitness, specialist populations and feedback-driven structural search."""
from dataclasses import asdict, replace
from math import sqrt, log, fsum
from random import Random
from dimensions import NAMES
from engine import sample
from formula import FEATURES
from objective import TERMS
from .model import Candidate, BINARY, WIDTHS, MAX_TERMS, tree

SIZE=32
SPECIALISTS=3
GLOBAL=32
STEP=.075
VARIANTS=('guided','random','pooled','fixed-generator','no-reuse')


def fraction(row,name):
    a=row['axes'][name]
    return a['passed']/a['total']


def fitness(row,name):
    # One ID, one vote for the leader. Fractional progress on multi-step cases
    # informs the mutation policy even before the first complete pass.
    return .8*fraction(row,name)+.2*row['axes'][name]['rate']


def eligible(row):
    return not row['hard'] and not any(row.get(k,{}).get('hard') for k in ('repeat','shift'))


def rank(row):
    repeat=row.get('repeat',{})
    robust=row.get('shift',{})
    return (not eligible(row),-row['passed'],-robust.get('passed',-1),
            -repeat.get('consistent',-1),-sum(repeat.get('perSeed',())),
            -min(fraction(row,k) for k in NAMES),row['complexity'],row['generation'],row['id'])


def pareto(rows):
    """Keep tradeoffs across the 18 abilities, effort and overall accuracy."""
    vectors={r['id']:tuple(fitness(r,n) for n in NAMES)+(r['passed'],-r['complexity']) for r in rows}
    def dominates(a,b):
        return a!=b and all(x>=y for x,y in zip(a,b))
    return [r for r in rows if not any(dominates(v,vectors[r['id']]) for v in vectors.values())]


def crowding(front):
    distance={r['id']:0. for r in front}
    for name in NAMES:
        order=sorted(front,key=lambda r:(fitness(r,name),r['id']))
        values=[fitness(r,name) for r in order]
        spread=values[-1]-values[0]
        if spread==0:
            continue
        distance[order[0]['id']]+=2.
        distance[order[-1]['id']]+=2.
        for i in range(1,len(order)-1):
            distance[order[i]['id']]+=(values[i+1]-values[i-1])/spread
    return sorted(front,key=lambda r:(-distance[r['id']],rank(r)))


def retain(pool):
    safe=sorted((r for r in pool if eligible(r)),key=rank)
    if not safe:
        raise RuntimeError('No eligible equation. Preserve the last complete state.')
    pools={}
    kept={r['id']:r for r in safe[:GLOBAL//2]}
    front=crowding(pareto(safe))
    for r in front+safe:
        if len(kept)>=GLOBAL:
            break
        kept[r['id']]=r
    parents=list(kept)
    for name in NAMES:
        top=sorted(safe,key=lambda r:(-fitness(r,name),rank(r)))[:SPECIALISTS]
        pools[name]=[r['id'] for r in top]
        kept.update((r['id'],r) for r in top)
    return dict(population=kept,parents=parents,pools=pools,
                frontier=[r['id'] for r in front if r['id'] in kept],leader=safe[0]['id'])


def record_credit(state,child,plan):
    """Paired TRAIN differences. Multi-parent edits receive joint credit only."""
    parent=state['population'][plan['parent']]
    gains={}
    for name in NAMES:
        gains[name]=round(fitness(child,name)-fitness(parent,name),6)
    regress=sum(max(0.,-x) for x in gains.values())/len(NAMES)
    for name,delta in gains.items():
        table=state['feedback'].setdefault(name,{})
        cell=table.setdefault(plan['operator'],dict(uses=0,mean=0.,recent=0.,wins=0,regressions=0))
        value=delta-.5*regress if eligible(child) else -1.
        cell['uses']+=1
        cell['mean']+= (value-cell['mean'])/cell['uses']
        cell['recent']=.82*cell['recent']+.18*value
        cell['wins']+=int(delta>0 and eligible(child))
        cell['regressions']+=int(delta<0 or not eligible(child))
    return dict(parent=parent['id'],operator=plan['operator'],target=plan['target'],
                child=child['id'],other=plan.get('other'),gains=gains,
                differences=child['passed']-parent['passed'],
                gained=sorted(set(parent['failed'])-set(child['failed'])),
                lost=sorted(set(child['failed'])-set(parent['failed'])),
                disqualified=not eligible(child))


def update_library(state,rows):
    # Keep provenance for reproducibility. Multiple formulas seeing the same
    # example are one source, regardless of how often that example reappears.
    library=state['library']
    for row in rows:
        if not eligible(row):
            continue
        for hint in row['discoveries']:
            word=hint['program']
            entry=library.setdefault(word,{})
            key=hint['key']
            if key not in entry or entry[key]['gain']<hint['gain']:
                entry[key]=dict(gain=hint['gain'],seed=hint['seed'],source=row['id'])
            if len(entry)>8:
                del entry[min(entry,key=lambda k:(entry[k]['gain'],k))]
    def priority(w):
        return (-len(library[w]),-fsum(v['gain'] for v in library[w].values()),len(w),w)
    state['library']={w:library[w] for w in sorted(library,key=priority)[:48]}


def advice(state,parent,axis,rng):
    directions=parent['directions'].get(axis,[])
    ops=['insert','prune','replace','nest','coefficient','cross','generator','sample']
    if any(len(sources)>=2 for sources in state['library'].values()):
        ops.append('reuse')
    weights=parent['candidate']['base']['weights']
    for i,w in enumerate(weights):
        if w<1:
            ops.append('raise/'+TERMS[i])
        if w>0:
            ops.append('lower/'+TERMS[i])
    if state.get('variant')=='random' or rng.random()<.18:
        return rng.choice(ops)
    history=state['feedback'].get(axis,{})
    def score(op):
        cell=history.get(op,{})
        n=cell.get('uses',0)
        ucb=.055*sqrt(log(2+state['generation'])/(1+n))
        gradient=0.
        if '/' in op and directions:
            verb,term=op.split('/')
            gradient=directions[TERMS.index(term)]*(1 if verb=='raise' else -1)
        bias=.04 if op in ('generator','reuse') and axis in ('Creativity','Novelty','Compositionality') else 0.
        return (.45*cell.get('mean',0)+.55*cell.get('recent',0)+ucb+
                .16*gradient+bias+rng.random()*.018)
    return max(ops,key=score)


def random_term(rng,depth=2):
    if depth==0 or (depth<2 and rng.random()<.65):
        return rng.randrange(len(FEATURES))
    return tree((rng.choice(tuple(BINARY)),random_term(rng,depth-1),random_term(rng,depth-1)))


def edit(c,op,rng,other,library):
    if op=='sample':
        return Candidate(sample(rng))
    if '/' in op:
        verb,name=op.split('/')
        i=TERMS.index(name)
        weights=list(c.base.weights)
        x=weights[i]+rng.choice((.2,.5,1.,2.))*STEP*(1 if verb=='raise' else -1)
        weights[i]=min(1.,max(0.,round(x,6)))
        return replace(c,base=replace(c.base,weights=tuple(weights)))
    if op=='cross':
        w=tuple(rng.choice(pair) for pair in zip(c.base.weights,other.base.weights))
        inherited={t:k for k,t in c.terms}
        inherited.update({t:k for k,t in other.terms if rng.random()<.65})
        terms=list((v,t) for t,v in inherited.items())
        rng.shuffle(terms)
        base=replace(rng.choice((c.base,other.base)),weights=w)
        g=replace(c.generator,order=other.generator.order,
                  width=rng.choice((c.generator.width,other.generator.width)),
                  macros=tuple(dict.fromkeys(c.generator.macros+other.generator.macros))[:6])
        return Candidate(base,terms[:MAX_TERMS],g)
    if op=='generator':
        g=c.generator
        change=rng.randrange(4)
        if change==0:
            g=replace(g,width=rng.choice(WIDTHS))
        elif change==1:
            g=replace(g,depth=rng.randint(2,6))
        elif change==2 and g.macros:
            g=replace(g,macros=g.macros[:-1])
        else:
            seq=list(g.order)
            i,j=rng.sample(range(len(seq)),2)
            seq[i],seq[j]=seq[j],seq[i]
            g=replace(g,order=''.join(seq))
        return replace(c,generator=g)
    if op=='reuse':
        src=sorted(w for w,v in library.items() if len(v)>=2 and w not in c.generator.macros)
        if not src:
            return c
        return replace(c,generator=replace(c.generator,macros=(rng.choice(src),)+c.generator.macros[:5]))
    terms=list(c.terms)
    if op=='insert':
        if len(terms)>=MAX_TERMS:
            return c
        terms.append((rng.choice((.05,-.05,.15,-.15)),random_term(rng)))
    elif terms:
        i=rng.randrange(len(terms))
        k,t=terms[i]
        if op=='prune':
            del terms[i]
        elif op=='nest':
            terms[i]=(k,tree((rng.choice(tuple(BINARY)),t,random_term(rng,1))))
        elif op=='replace':
            terms[i]=(k,random_term(rng))
        elif op=='coefficient':
            terms[i]=(round(max(-.5,min(.5,k*rng.choice((.5,1.5,-1)))),6),t)
        else:
            raise ValueError('Unknown structural edit')
    return replace(c,terms=terms)


def propose(state,generation):
    rng=Random(f'nextlab/propose/{generation}')
    population=state['population']
    variant=state.get('variant','guided')
    leader=population[state['leader']]
    weights=[.025+(1-fitness(leader,name))**2 for name in NAMES]
    if variant=='random':
        weights=[1.]*len(NAMES)
    seen=set(population)|set(state.get('recent',()))
    plans=[]
    # Guarantee one independent descendant per dimension. Remaining slots
    # concentrate on weak dimensions and exchange successful structures.
    for slot in range(SIZE):
        axis=NAMES[slot] if slot<len(NAMES) else rng.choices(NAMES,weights)[0]
        for attempt in range(200):
            ids=state['pools'][axis] if slot<len(NAMES) else state['parents'][:10]
            if variant=='pooled':
                ids=state['parents'][:10]
            parent=population[rng.choice(ids)]
            c=Candidate.parse(parent['candidate'])
            partners=state['parents'][:10] if variant=='pooled' else state['pools'][rng.choice(NAMES)]
            other=population[rng.choice(partners)]
            op=advice(state,parent,axis,rng)
            if slot in (SIZE-1,SIZE-2) or attempt>40:
                op='sample'
            elif slot in (SIZE-3,SIZE-4) and attempt<6:
                op='cross'
            elif not c.terms and op in ('prune','replace','nest','coefficient'):
                op='insert'
            elif len(c.terms)==MAX_TERMS and op=='insert':
                op='replace'
            if (variant=='fixed-generator' and op in ('generator','reuse') or
                    variant=='no-reuse' and op=='reuse'):
                continue
            try:
                candidate=edit(c,op,rng,Candidate.parse(other['candidate']),state['library'])
            except ValueError:
                # An over-depth graft or duplicate expression is outside the grammar.
                continue
            ident=candidate.identity
            if ident in seen:
                continue
            seen.add(ident)
            plans.append(dict(target=axis,parent=parent['id'],operator=op,
                              other=other['id'] if op=='cross' else None,
                              id=ident,candidate=asdict(candidate)))
            break
        else:
            raise RuntimeError('Could not generate a distinct bounded program')
    return plans

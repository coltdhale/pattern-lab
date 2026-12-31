"""Small typed programs discovered from demonstrations, with no access to the target."""
from dataclasses import dataclass
from functools import lru_cache
from objective import Offer, Frame, decide
from formula import Formula
from .model import GAS, OPS


def execute(code, x):
    """All instructions preserve a nonempty vector over eleven symbols."""
    for op in code:
        if op=='L':
            x=x[1:]+x[:1]
        elif op=='R':
            x=x[::-1]
        elif op=='S':
            x=x[1:2]+x[:1]+x[2:]
        elif op=='C':
            x=tuple((v+1)%11 for v in x)
        elif op=='I':
            x=tuple((-v)%11 for v in x)
        elif op=='D':
            x=((x[0]+x[-1])%11,)+x[1:]
        else:
            raise ValueError('Unknown instruction')
    return x


def fit(word, examples):
    return sum(u==v for x,y in examples for u,v in zip(execute(word,x),y))/sum(len(y) for _,y in examples)


@lru_cache(maxsize=4096)
def signature(code):
    return tuple(execute(code,x) for x in ((0,1,2,3),(5,3,7,1,8),(2,1,0,8,4,6)))


@dataclass(frozen=True)
class Problem:
    family: str
    train: tuple
    validation: tuple
    blind: tuple
    promotion: tuple = ()


def problem(rng, family, shifted):
    # The target stays here. The generator sees only train and validation.
    if family=='divergent':
        # Swapping equal items or reversing an even palindrome can produce
        # other valid programs. On unseen asymmetric probes they must differ.
        u,v=rng.sample(range(11),2)
        x=(u,u,v,v)
        code=rng.choice(('L','R','C','D'))
        pairs=((x,execute(code,x)),)
        return Problem(family,pairs,pairs,())
    if family=='blend':
        code=rng.choice('RLS')+rng.choice('CID')
        if shifted:
            code+=rng.choice('LS')
    elif family=='extrapolate':
        code=rng.choice('ID')+rng.choice('RSL')
    elif family=='invent':
        code=rng.choice('CSR')+rng.choice('DIL')+('C' if shifted else '')
    elif family=='alternate':
        code=rng.choice('DL')+rng.choice('SC')+rng.choice('IR')
    else:
        code=''.join(rng.choices(OPS,k=3 if shifted else 2))
    def pairs(width,n):
        xs=[tuple(rng.sample(range(11),width)) for _ in range(n)]
        return tuple((x,execute(code,x)) for x in xs)
    return Problem(family,pairs(4,3),pairs(5,2),pairs(8 if shifted else 6,4),pairs(7,3))


def discover(candidate, train, validation, diverse):
    """Evolve the proposal distribution separately from the scorer.

    Execution of one instruction on one example costs one unit. Attempted
    programs consume gas even when an equivalent program already exists.
    """
    gen=candidate.generator
    tokens=gen.macros+tuple(gen.order)
    frontier=['']
    known={signature('')}
    pool={}
    attempts=0
    units=0
    max_work=GAS*gen.depth*(len(train)+len(validation)+3)
    for _ in range(gen.depth):
        layer=[]
        # Breadth across partial programs prevents one prefix using all gas.
        for token in tokens:
            for prefix in frontier:
                if attempts>=GAS:
                    break
                attempts+=1
                code=prefix+token
                if len(code)>gen.depth:
                    continue
                units+=3*len(code)
                sig=signature(code)
                if sig in known:
                    continue
                known.add(sig)
                units+=len(code)*(len(train)+len(validation))
                a,b=fit(code,train),fit(code,validation)
                prior=any(m in code for m in gen.macros)
                novelty=len(set(code))/len(OPS)
                # Every generated vector has the same feature definitions as the
                # original decision rule. Truth on unseen inputs is absent.
                item=Offer(code,len(code),error=1-a,bits=4*len(code),
                           belief=b,loss=min(.999,1-(a+b)/2),mismatch=abs(a-b),
                           novelty=novelty,reuse=b if prior else 0.,
                           samples=len(train)+len(validation),cosine=1-abs(a-b))
                layer.append(item)
                pool[code]=(a,b)
            if attempts>=GAS:
                break
        if not layer:
            break
        f=Frame(256,256,frozenset(c.name for c in layer))
        ledger=decide(f,layer,len(layer),revision=7,formula=Formula()).ledger
        ranks=sorted((candidate.score(vec),work,k) for _,work,k,vec in ledger if k!='rest')
        frontier=[k for _,_,k in ranks[:gen.width]]
        for cost,_,k in ranks:
            pool[k]=(*pool[k],cost)
        if not diverse and any(min(pool[k][:2])==1 for k in frontier):
            break
        if attempts>=GAS:
            break
    if not (attempts<=GAS and units<=max_work):
        raise ArithmeticError('Synthesis exceeded its allowance')
    ranked=sorted(pool,key=lambda k:(pool[k][2],len(k),k))
    return ranked,pool,attempts,units,max_work


def synthesize(candidate, trial):
    diverse=trial.family=='divergent'
    ranked,pool,gas,work,budget=discover(candidate,trial.train,trial.validation,diverse)
    selected=ranked[:6 if diverse else 1]
    # Only the grader receives the blind probes. Diversity is behavioral,
    # evaluated on examples distinct from the search deduplication probes.
    if diverse:
        matches=[code for code in selected if pool[code][0]==1]
        distinct={tuple(execute(code,x) for x in ((1,7,2,5,9),(6,9,8,7))) for code in matches}
        quality=min(1.,len(distinct)/2)
    else:
        quality=fit(selected[0],trial.blind) if selected else 0.
    hints=[]
    if selected and trial.promotion and not diverse:
        word=selected[0]
        # The library gets a separate sample unseen during beam selection.
        # Neither these results nor blind scores can change this trial's program.
        gain=fit(word,trial.promotion)-max(fit(op,trial.promotion) for op in OPS)-len(word)/100
        if gain>0 and pool[word][0]==1 and 2<=len(word)<=5:
            hints.append((word,round(gain,5)))
    return dict(family=trial.family,ok=quality==1,quality=quality,minimum=1.,
                chosen=selected,generated=gas,unique=len(pool),spent=work,budget=budget,
                reused=[m for m in candidate.generator.macros if any(m in c for c in selected)],
                ideas=hints)

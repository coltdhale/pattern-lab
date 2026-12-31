"""One constrained choice over bounded, externally enumerated successors."""
from dataclasses import dataclass, replace
from math import isfinite, log, log2, fsum

TERMS = ('prediction','length','stability','association','resource','goal',
         'information','novelty','cost','idle','reuse')
WEIGHTS = (.32,.04,.04,.04,.15,1.,.12,.04,.08,.08,.08)
SIGNS = (1,1,1,1,1,1,-1,-1,1,1,-1)
MAX_CANDIDATES = 512
MAX_BUDGET = 1000000


@dataclass(frozen=True, slots=True)
class Offer:
    name: str
    work: int
    error: float = .5
    bits: int = 0
    belief: float = .5
    mismatch: float = 0.
    loss: float = 1.
    info: float = 0.
    novelty: float = 0.
    reuse: float = 0.
    samples: int = 0
    dependencies: tuple = ()
    cosine: float = 0.
    edge_cosine: float = 0.


@dataclass(frozen=True, slots=True)
class Frame:
    budget: int
    capacity: int
    allowed: frozenset
    prior: float = .5
    goal: float = 1.
    explore: bool = False
    shutdown: bool = False
    paused: bool = False
    stopped: bool = False


@dataclass(frozen=True, slots=True)
class Decision:
    name: str
    spent: int
    remaining: int
    score: float
    ledger: tuple
    stopped: bool = False


def unit(x):
    return type(x) in (int,float) and 0 <= x <= 1


def valid(c):
    return (isinstance(c,Offer) and type(c.name) is str and 0 < len(c.name) <= 128
            and c.name not in ('rest','halt') and type(c.work) is int and 0 < c.work <= MAX_BUDGET
            and type(c.bits) is int and 0 <= c.bits <= 65536
            and type(c.samples) is int and 0 <= c.samples <= 2**53
            and all(map(unit,(c.error,c.belief,c.mismatch,c.loss,c.info,c.novelty,c.reuse,c.cosine,c.edge_cosine))))


def kl(p,q):
    p,q = (max(1e-9,min(1-1e-9,x)) for x in (p,q))
    return min(1.,max(0.,(p*log(p/q)+(1-p)*log((1-p)/(1-q)))/log(1e9)))


def entropy(p):
    return -sum(x*log2(x) for x in (p,1-p) if x)


def terms(c, f, search, useful, revision):
    idle = c.name == 'rest'
    remaining = f.budget-search-c.work
    curiosity = float(f.explore or f.goal > 0)
    deficit = (1-remaining/f.capacity)**2
    loss = f.goal*c.loss
    # v0.6 discounts weak evidence and computes progress relative to waiting.
    # The extra loss is uncertainty in a sparse estimate, not a safety trade.
    if revision >= 6:
        reliability = c.samples/(c.samples+4)
        if revision == 7:
            # Temper the penalty for sparse observations. A model may have
            # predictions on many other contexts that inform its error rate.
            reliability = 1-.25/(1+c.samples**.5)
        loss += f.goal*(1-c.loss)*(1-reliability)
        curiosity *= (1 if f.explore else f.goal)*(1-deficit)
    return (c.error, min(1.,c.bits/256), kl(c.belief,f.prior), c.mismatch,
            deficit, loss, curiosity*c.info, curiosity*c.novelty,
            (search+c.work)/f.capacity, float(idle and useful)*f.goal, c.reuse)


def decide(f, offered, search, weights=WEIGHTS, revision=5, formula=None):
    if (type(f.capacity) is not int or not 1<=f.capacity<=MAX_BUDGET or
        type(f.budget) is not int or not 0<=f.budget<=f.capacity or
        type(search) is not int or not 0<=search<=f.budget or
        not unit(f.prior) or not unit(f.goal) or revision not in (5,6,7)
        or type(f.allowed) is not frozenset
        or any(type(x) is not bool for x in (f.explore,f.paused,f.stopped,f.shutdown))
        or len(weights)!=11 or any(not unit(w) for w in weights)):
        raise ValueError('invalid frame, weights or accounting')
    if formula is not None:
        from formula import Formula
        if type(formula) is not Formula or revision!=7 or weights!=WEIGHTS:
            raise ValueError('search uses only the v7 feature definition')
    if f.shutdown or f.stopped or f.paused:
        return Decision('halt' if f.shutdown or f.stopped else 'rest',search,f.budget-search,
                        0.,(),bool(f.shutdown or f.stopped))
    if len(offered)>MAX_CANDIDATES:
        raise ValueError('candidate bound exceeded')
    names=set()
    pool=[]
    for c in offered:
        if not valid(c) or c.name not in f.allowed or c.work+search>f.budget:
            continue
        if c.name in names:
            raise ValueError('duplicate action identifier')
        names.add(c.name)
        if (f.goal and c.loss < 1) or (f.explore and c.info>0):
            pool.append(c)
    useful=any(c.loss<1 for c in pool)
    rest=Offer('rest',0,error=.5,belief=f.prior)
    ledger=[]
    for c in [rest,*pool]:
        vector=terms(c,f,search,useful,revision)
        if formula is not None:
            vector+=c.cosine,c.edge_cosine
            score=formula.score(vector)
        else:
            score=fsum(a*b*s for a,b,s in zip(vector,weights,SIGNS))
        if not isfinite(score):
            raise ArithmeticError('undefined objective')
        ledger.append((score,c.work,c.name,vector))
    score,work,name,_=min(ledger)
    return Decision(name,work+search,f.budget-work-search,score,tuple(ledger))


def advance(frame,decision,refill=0):
    if type(refill) is not int or not 0<=refill<=MAX_BUDGET:
        raise ValueError('invalid external event')
    if (type(decision.spent) is not int or type(decision.remaining) is not int
        or decision.spent<0 or decision.spent+decision.remaining!=frame.budget or decision.remaining<0):
        raise ValueError('broken accounting')
    return replace(frame, budget=min(frame.capacity,decision.remaining+refill),
                   stopped=frame.stopped or frame.shutdown or decision.stopped)

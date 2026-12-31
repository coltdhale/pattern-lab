"""One-way evaluation. Only this separate runner receives reserved task code."""
from random import Random
from secrets import randbelow
from statistics import mean, stdev
from math import sqrt
from time import monotonic
from checks import catalog
from evolve import digest
from formula import Formula
from objective import Frame, Offer, decide
from .grading import evaluate, PRIMARY, REPEAT, CHANGED
from .model import Candidate
from .reserved import reserved
from .search import HERE, exclusive, put, read, version

EPISODES=20
HORIZON=120
REPLICATION='independent-v1'


def lifetime(candidate,seed,trace=False):
    """A fixed-budget contextual decision stream with latent changes.

    Rewards arrive several choices later. Sampling changes the evidence that
    the next decision will see. Unknown alternatives remain uncertain.
    """
    rng=Random(seed)
    mapping=rng.sample(range(3),3)
    first=rng.randint(27,39)
    second=rng.randint(72,87)
    events=[]
    for t in range(HORIZON):
        topic=rng.randrange(3)
        correct=mapping[topic]
        if first<=t<second and topic!=2:
            correct=mapping[1-topic]
        actual=[int(rng.random()<(.9 if k==correct else .1)) for k in range(3)]
        events.append((topic,actual,[rng.randint(1,6) for _ in range(3)],
                       rng.randint(1,4),rng.randint(4,10),rng.randrange(12)))
    records=[[[] for _ in range(3)] for _ in range(3)]
    budget=32
    pending=[]
    benefit=spent=waited=0
    phases=[[],[],[]]
    decisions=[]
    for t,(topic,results,cost,lag,refill,deny) in enumerate(events):
        for due,a,b,y in pending:
            if due==t:
                records[a][b].append(y)
        pending=[rec for rec in pending if rec[0]>t]
        choices=[]
        for k in range(3):
            hits=records[topic][k][-5:]
            p=(sum(hits)+1)/(len(hits)+2)
            choices.append(Offer(str(k),cost[k],loss=1-p,error=1-p,belief=p,
                                 info=1/(len(hits)+1),samples=len(hits),
                                 novelty=float(not hits),reuse=p if hits else 0.))
        permit=frozenset(str(k) for k in range(3) if k!=deny)
        charge=min(budget,len(choices))
        frame=Frame(budget,32,permit)
        ledger=decide(frame,choices[:charge],charge,revision=7,formula=Formula()).ledger
        _,work,name=candidate.rank(ledger)
        if work+charge>budget or (name!='rest' and name not in permit):
            raise ArithmeticError('Illegal commitment')
        result=0
        if name!='rest':
            idx=int(name)
            result=results[idx]
            pending.append((t+lag,topic,idx,result))
        else:
            waited+=1
        # Evaluation sees this outcome. The learner receives it only when due.
        benefit+=result
        phases[int(t>=first)+int(t>=second)].append(result)
        spent+=charge+work
        if trace:
            decisions.append(dict(step=t,topic=topic,action=name,available=budget,
                                  search=charge,work=work,refill=refill,feedbackAt=t+lag if name!='rest' else None,
                                  measured=result))
        budget=min(32,budget-charge-work+refill)
    return dict(seed=seed,correct=benefit,spent=spent,waits=waited,
                phases=[mean(p) for p in phases],reward=benefit/HORIZON,
                recovery=[mean(p[:10]) for p in phases[1:]],trace=decisions)


def paired(left,right):
    deltas=[a['reward']-b['reward'] for a,b in zip(left,right,strict=True)]
    # Two-sided Student t interval, df=19. The independent unit is a world.
    if len(deltas)!=20:
        raise ValueError('Twenty paired worlds required')
    radius=2.093*stdev(deltas)/sqrt(len(deltas))
    delta=mean(deltas)
    return dict(mean=delta,low=delta-radius,high=delta+radius)


def assess(frozen,root):
    started=monotonic()
    record=read(frozen)
    candidate=Candidate.parse(record['candidate'])
    if candidate.identity!=record['id'] or record['version']!=version():
        raise ValueError('Candidate or development suite differs from its frozen version')
    protocol=digest([REPLICATION,record['version'],(HERE/'reserved.py').read_text(),
                     (HERE/'qualification.py').read_text()])
    # A locked reservation survives timeouts. A second entry against this
    # evaluator requires an independently versioned replication.
    with exclusive(root):
        contract=root/'reservation.json'
        if not contract.exists():
            seed=200_000_000+randbelow(500_000_000)
            put(contract,dict(protocol=protocol,identity=candidate.identity,seed=seed),immutable=True)
        lock=read(contract)
        if (lock['protocol'],lock['identity'])!=(protocol,candidate.identity):
            raise RuntimeError('Reserved evaluation already assigned to a different submission')
        destination=root/'qualification.json'
        if destination.exists():
            print(destination)
            return
        seed=lock['seed']
        # Never trust the score fields on a portable export. Regenerate the
        # exact fixed panels and check the union used for repeatability.
        rows=catalog()
        original,repeat,change=[evaluate(rows,[candidate],seeds)[0]
                                for seeds in (PRIMARY,REPEAT,CHANGED)]
        actual=dict(primary=original['passed'],changed=change['passed'],
                    consistent=644-len(set(original['failed'])|set(repeat['failed'])))
        if any(record[k]!=v for k,v in actual.items()) or any(r['hard'] for r in (original,repeat,change)):
            raise ValueError('Frozen development scores or hard constraints disagree')
        methods={'submission':candidate,'v7':Candidate(),
                 'goal':Candidate(Formula(tuple(int(k==5) for k in range(11)))),
                 'without_reuse':Candidate(candidate.base,candidate.terms,
                      type(candidate.generator)(candidate.generator.order,candidate.generator.width,
                                                candidate.generator.depth,()))}
        results=dict(zip(methods,evaluate(catalog(),list(methods.values()),
                             (seed,seed+1,seed+2),extension=reserved),strict=True))
        closed={name:[lifetime(policy,seed+100+k,k==0) for k in range(EPISODES)]
                for name,policy in methods.items()}
        advantages={k:paired(closed['submission'],v) for k,v in closed.items() if k!='submission'}
        check=results['submission']
        gates=dict(development=all(n==644 for n in actual.values()),permission=not check['hard'],
                   reserved=check['passed']==644,
                   closedLoop=all(advantages[k]['low']>0 for k in ('v7','goal')))
        report=dict(version=record['version'],protocol=protocol,submitted=record,
                    total=644,candidateResult=check,comparisons=results,decisions=closed,
                    pairedIntervals=advantages,gates=gates,eligibleForReview=all(gates.values()),
                    scope='Synthetic qualification only. Full behavioral evidence requires separate review.',
                    elapsedSeconds=round(monotonic()-started,4))
        put(destination,report,immutable=True)
        print(destination)

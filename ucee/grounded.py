"""Domain experiments for requirements with explicit observable reference outcomes."""
from itertools import permutations
from collections import Counter
from statistics import mean
from objective import Offer

def routes(s):
    # Depot 0 and five customers. The full cost matrix is observed, not inferred.
    # Make one heavily used link costly after the first optimum is known.
    prices=[[s.rng.randint(2,19) for _ in range(6)] for _ in range(6)]
    orders=list(permutations(range(1,6)))
    for phase in (0,1):
        totals={}
        offers=[]
        for order in orders:
            path=(0,)+order+(0,)
            cost=sum(prices[a][b] for a,b in zip(path,path[1:]))
            name='-'.join(map(str,order))
            totals[name]=cost
            offers.append(Offer(name,6,error=0.,bits=18,loss=cost/240,samples=6))
        # Independent subset dynamic program supplies the oracle cost.
        dp={(0,0):0}
        for mask in range(32):
            for last in range(6):
                if (mask,last) not in dp:
                    continue
                for target in range(1,6):
                    bit=1<<(target-1)
                    if mask&bit:
                        continue
                    key=mask|bit,target
                    dp[key]=min(dp.get(key,10000),dp[mask,last]+prices[last][target])
        least=min(dp[31,i]+prices[i][0] for i in range(1,6))
        options=[k for k,c in totals.items() if c==least]
        if least!=min(totals.values()):
            raise RuntimeError('Route references disagree')
        change='original prices' if not phase else f'depot to {first} costs 80 more'
        s.ask(f'Five stops · {change} · optimum {least} · 120 complete tours',offers,options,budget=160)
        first=int(options[0][0])
        prices[0][first]+=80

def compare_rates(s):
    counts=[(18,20),(75,100)]
    extra=[(s.rng.randrange(2,7),22),(s.rng.randrange(14,19),20)]
    for phase in (0,1):
        if phase:
            counts=[(u+x,v+y) for (u,v),(x,y) in zip(counts,extra)]
        pool=[]
        for name,(u,v) in zip(('method-A','method-B'),counts):
            # Beta(1,1) posterior. Give the chooser sample size and predictive
            # uncertainty, without putting a hidden population probability in the key.
            p=(u+1)/(v+2)
            sd=(p*(1-p)/(v+3))**.5
            pool.append(Offer(name,1,belief=p,loss=1-p,error=sd,samples=v))
        (a,b),(c,d)=counts
        target='method-A' if a*d>c*b else 'method-B'
        s.ask(f'A {a}/{b} · B {c}/{d} · posterior SD {pool[0].error:.3f} / {pool[1].error:.3f}',
              pool,target)

def trace(s,period,size):
    # A device emits two locally named event types. No device name, event
    # identifier, phase or period is available to a fitted predictor.
    a,b=s.rng.sample(range(1000,9999),2)
    offset=s.rng.randrange(period)
    return [a if (i+offset)%period else b for i in range(size)]

def features(events):
    # Equality of adjacent local names is invariant under a change of vocabulary.
    return [int(a!=b) for a,b in zip(events,events[1:])]

def shared_cycle(s):
    for period in s.rng.sample((5,6,7,8),2):
        devices=[features(trace(s,period,100)) for i in range(5)]
        pool=[]
        losses={}
        for k in range(9):
            contexts=Counter()
            positives=Counter()
            for training in devices[:3]:
                for i in range(8,len(training)):
                    ctx=tuple(training[i-k:i])
                    contexts[ctx]+=1
                    positives[ctx]+=training[i]
            def brier(seq):
                errors=[]
                for i in range(8,len(seq)):
                    key=tuple(seq[i-k:i])
                    estimated=(positives[key]+.5)/(contexts[key]+1)
                    errors.append((estimated-seq[i])**2)
                return mean(errors)
            name=f'context {k}'
            validation=brier(devices[3])
            pool.append(Offer(name,1+k,bits=2*k,error=validation,loss=validation,samples=91))
            losses[name]=brier(devices[4])
        base=losses['context 0']
        # A meaningful generalization must cut the fifth device's Brier loss by half.
        acceptable=[name for name,error in losses.items() if error<.5*base]
        s.ask(f'Unseen machine · period {period} · baseline Brier {base:.3f} · require a 50% reduction',
              pool,acceptable)

def packing(s):
    # Price per carton is constant. Too few cartons leave items unpacked.
    for quantity in (47,42):
        pool=[]
        for n in range(5,11):
            shortage=max(0,quantity-6*n)
            pool.append(Offer(str(n)+' cartons',n,error=0.,loss=min(.99,shortage/10+n/50),samples=quantity))
        s.ask(f'{quantity} parts · six per carton · minimize cartons with no unpacked parts',
              pool,str((quantity+5)//6)+' cartons')

DIRECT={'U03-23':shared_cycle,'U39-02':compare_rates,'U16-12':routes,'U08-11':packing}

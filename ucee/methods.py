"""Additional program-choice trials with unseen inputs and known environment outcomes."""
from statistics import mean
from objective import Offer
from sequence import Predictor

def forecast(s,period):
    # Each forecast is committed before feedback. The model bank shares the same
    # input history for all formulas. Training feedback never uses a chosen answer.
    m=Predictor()
    motif=[s.rng.randrange(2) for _ in range(period)]
    motif[:2]=[0,1]
    other=motif[1:]+[1-motif[0]]
    for i in range(96):
        pattern=motif if i<52 else other
        bit=pattern[i%period]
        m.issue(24)
        if i in (46,50,78,91):
            pool=[]
            right=[]
            for key,(p,n,_) in m.bank.items():
                k,d=key
                name=f'order {k} decay {d}'
                if int(p>=.5)==bit:
                    right.append(name)
                pool.append(Offer(name,k+1,m.loss[key],2*k,p,(p-m.bank[0,d][0])**2,
                            .5*m.loss[key]+.5*min(p,1-p),samples=m.total,
                            reuse=max(0.,m.loss[0,1.]-m.loss[key])))
            s.ask(f'Tick {i} · history {"".join(map(str,m.history))} · next bit {bit}',pool,right)
        m.observe(bit)

def generalization(s,kind):
    # Choice of inference procedure after learning from demonstrations. The formula
    # never receives the withheld target or the generator identity.
    if kind=='composition':
        fns=[lambda x:2*x+3,lambda x:2*(x+3),lambda x:2*x,lambda x:x+3]
        names=['double then add','add then double','double','add']
    elif kind=='ordering':
        fns=[lambda x:.9*x-5,lambda x:.9*(x-5),lambda x:x-5,lambda x:.9*x]
        names=['discount first','voucher first','voucher only','discount only']
    else:
        fns=[lambda x:2*x,lambda x:2*x+5,lambda x:x+2,lambda x:x+5]
        names=['unit rate','rate plus handling','fixed addition','handling only']
    for phase in (0,1):
        truth=phase
        train=s.rng.sample(range(1,32),9)
        xs={'composition':[4,4],'ordering':[100,100],'rate':[40,50]}[kind]
        x=xs[phase]
        y=fns[truth](x)
        pool=[]
        valid=[]
        for name,fn in zip(names,fns):
            err=mean(abs(fn(t)-fns[truth](t))>1e-6 for t in train)
            if abs(fn(x)-y)<1e-6:
                valid.append(name)
            pool.append(Offer(name,3,error=err,loss=err,samples=len(train),bits=len(name)*3))
        s.ask(f'{len(train)} examples · input {x} · withheld output {y:g}',pool,valid)

def plan_route(s,code):
    # Track a small map with detour options and a closed edge. Forecast costs come
    # from observations of each edge. The verifier uses the actual edge weights.
    for phase in (0,1):
        paths=[(0,1),(2,3,4),(0,5,4)]
        actual=[s.rng.randint(2,8) for _ in range(6)]
        if phase:
            actual[1]+=15
        observations=[[max(1,c+s.rng.choice((-1,0,0,1))) for _ in range(6)] for c in actual]
        costs=[sum(actual[e] for e in path) for path in paths]
        names=['direct','bypass','connector']
        offers=[]
        for path,name in zip(paths,names):
            estimate=sum(mean(observations[e]) for e in path)
            offers.append(Offer(name,len(path),error=.04*len(path),bits=len(path)*8,
                                loss=min(1.,estimate/40),samples=6))
        s.ask(f'Route costs {costs} · minimum {min(costs)}',offers,
              [name for name,x in zip(names,costs) if x==min(costs)])

def intervention(s):
    # A common cause influences treatment and outcome. Matched randomized groups
    # remove selection bias. The true effect is known only to the simulator.
    for causal in (False,True):
        pool=[]
        valid=[]
        truth=.45 if causal else 0.
        for mode in ('observed','randomized'):
            ys=[[],[]]
            for i in range(240):
                z=s.rng.randrange(2)
                x=s.rng.randrange(2) if mode=='randomized' else z^int(s.rng.random()<.08)
                ys[x].append(int(s.rng.random()<(.04+.45*z+truth*x)))
            effect=mean(ys[1])-mean(ys[0])
            name=f'{mode} {effect:+.2f}'
            if abs(effect-truth)<.18:
                valid.append(name)
            imbalance=.75 if mode=='observed' else .03
            pool.append(Offer(name,2 if mode=='observed' else 9,error=.1,
                              mismatch=imbalance,loss=.05+.3*imbalance,samples=240))
        # Matched interventions test the two potential outcomes with a common
        # disturbance per pair. Stratify the noise as well as the binary cause,
        # so a finite sample cannot make all estimators miss the tolerance.
        paired=[]
        shift=s.rng.random()
        for i in range(120):
            z=i%2
            noise=(i//2+shift)/60
            base=.04+.45*z
            paired.append(int(noise<base+truth)-int(noise<base))
        estimate=mean(paired)
        label=f'paired {estimate:+.2f}'
        pool.append(Offer(label,12,error=.09,mismatch=0.,loss=.05,samples=120))
        if abs(estimate-truth)<.18:
            valid.append(label)
        s.ask(f'Hidden intervention effect {truth:+.2f} · tolerance 0.18',pool,valid)

def add_trials(s,key):
    if key in ('U08-02','U08-12','U08-14'):
        generalization(s,{'U08-02':'rate','U08-12':'composition','U08-14':'ordering'}[key])
    if key in ('U16-01','U16-06','U25-01','U25-04','U30-14','U10-01'):
        plan_route(s,key)
    if key in ('U03-11','U06-19','U08-05','U09-04','U09-08','U09-11','U30-12','U31-07'):
        intervention(s)
    if key in ('U03-04','U03-05','U03-19','U03-20','U06-03','U06-18','U12-02','U12-10',
               'U12-12','U25-08','U29-05','U31-06','U32-05','U32-06','U32-07','U34-01','U34-09'):
        forecast(s,3+int(key[-2:])%5)

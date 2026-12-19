"""Larger, noisy synthetic signals evaluated before and after a change."""
import math, random, time
from statistics import mean
from pattern_lab.hierarchy import Hierarchy

def run(seed, independent=False, train=6000, probes=1000):
    rng=random.Random(seed); model=Hierarchy(limit=1024,proposal_budget=256,seed=seed)
    def sample(phase):
        bits=[rng.randrange(2) for _ in range(6)]
        symbols=[f'bit{i}={bit}' for i,bit in enumerate(bits)]
        symbols += [f'distractor{i}={rng.randrange(4)}' for i in range(4)]
        answer=(bits[0] and bits[1] and bits[2] and bits[3]) ^ phase
        if independent: answer=rng.randrange(2)
        elif rng.random()<.03: answer^=1
        return symbols,int(answer)
    def evaluate(phase):
        values=[]; baseline=[]
        for _ in range(probes):
            symbols,answer=sample(phase); p,_,_=model.predict(symbols); q,_,_=model.predict(symbols,set(model.definitions))
            values.append(-math.log2(p if answer else 1-p));baseline.append(-math.log2(q if answer else 1-q))
        return {'loss':round(mean(values),4),'disabled_loss':round(mean(baseline),4),'patterns':len(model.definitions),'largest':max((len(r.leaves) for r in model._models.values()),default=0),'records':len(model.candidates)}
    started=time.monotonic(); results=[]
    for phase in (0,1):
        for _ in range(train): model.learn(*sample(phase))
        results.append(evaluate(phase))
    return {'seed':seed,'control':independent,'phase':results,'seconds':round(time.monotonic()-started,2),'stats':dict(model.stats)}
if __name__=='__main__':
    for seed in range(3):
        for independent in (False,True): print(run(seed,independent),flush=True)

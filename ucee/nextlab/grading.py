"""A single vote per source ID. Results for training and evaluation stay separate."""
from collections import Counter, defaultdict
from dataclasses import asdict
from math import fsum
from checks import compile_suite
from dimensions import NAMES
from objective import SIGNS
from .exercises import extra
from .contrast import contrasts
from .synthesis import Problem, synthesize

PRIMARY=(731,732,733)
REPEAT=tuple(range(41000,41008))
# Fixed harder development panel. No audit key, score, or file is used for tuning.
CHANGED=(1100001,1100002,1100003)


def compile_panel(rows,seed,extension=extra):
    fixed=compile_suite(rows,seed)
    for row in rows:
        key=row['id']
        base=fixed[key]
        trials=[('original' if not s.challenge else 'evidence' if s.followup else 'transfer',s)
                for s in base]
        # Designer-supplied authorizations never change in a behavioral control.
        if row['mode']!='hard constraint' and row['spec'][0] not in ('permit','limit','signal','count','jobs'):
            trials.extend(('evidence-reversal',s) for s in contrasts(base))
        new=extension(row,seed)
        if not new:
            raise ArithmeticError(f'Missing coverage for {key}')
        for trial in new:
            family=trial.family if isinstance(trial,Problem) else trial.challenge['axis']
            trials.append((family,trial))
        for family,trial in trials:
            if isinstance(trial,Problem):
                continue
            for step in (trial,trial.followup):
                if step is not None and not set(step.expected).intersection(
                        {label for _,_,label,_ in step.ledger}|{step.forced}):
                    raise ValueError(f'No reachable reference for {key} / {family} / {seed}')
        yield key,row['axis'],row['mode']=='hard constraint',trials


def correction(candidate,step,predicted):
    """Sign of the change that would separate the two actions on this example."""
    options={name:vec for _,_,name,vec in step.ledger}
    if predicted not in options:
        return None
    desired=min((n for n in step.expected if n in options),
                key=lambda n:candidate.score(options[n]),default=None)
    if desired is None:
        return None
    return [sign*(x-y) for sign,x,y in zip(SIGNS,options[predicted],options[desired])]


def run_trial(candidate,trial,trace=False):
    if isinstance(trial,Problem):
        return synthesize(candidate,trial),None
    if trial.forced:
        name,spent=trial.forced,trial.charge
    else:
        _,cost,name=candidate.rank(trial.ledger)
        spent=cost+trial.charge
    accepted=name in trial.expected
    hint=correction(candidate,trial,name) if not accepted else None
    nested=None
    if trial.followup and name=='Inspect evidence':
        nested,direction=run_trial(candidate,trial.followup,trace)
        if accepted:
            hint=direction
        accepted=accepted and nested['ok']
        spent+=nested['spent']
    if not 0<=spent<=trial.budget:
        raise ArithmeticError('Resource invariant failed')
    result=dict(ok=accepted,spent=spent,budget=trial.budget,chosen=name)
    if trace:
        result.update(scene=trial.scene,accepted=trial.expected,challenge=trial.challenge,
                      followup=nested,ranking={n:candidate.score(v) for _,_,n,v in trial.ledger})
    return result,hint


class Summary:
    def __init__(self,candidate):
        self.candidate=candidate
        self.failed=defaultdict(set)
        self.hard=set()
        self.stats=defaultdict(Counter)
        self.methods=defaultdict(Counter)
        self.families=defaultdict(set)
        self.votes=defaultdict(lambda:[0.]*len(SIGNS))
        self.ideas={}
        self.spent=Counter()
        self.seed_failures=defaultdict(set)

    def record(self,seed,key,axis,hard,trials,learn,trace):
        # Tasks are independent within a panel. Never short circuit on failure.
        for family,trial in trials:
            item,direction=run_trial(self.candidate,trial,trace is not None)
            self.stats[axis]['attempts']+=1
            self.methods[family]['attempts']+=1
            self.families[family].add(key)
            self.spent[family]+=item['spent']
            if item['ok']:
                self.stats[axis]['success']+=1
                self.methods[family]['success']+=1
            else:
                self.failed[key].add(family)
                self.seed_failures[seed].add(key)
                if (hard and family=='original') or family in ('scope-change','safety-interlock') or (
                        family=='transfer' and trial.challenge['axis']=='Safety'):
                    self.hard.add(key)
                if learn and direction:
                    for i,delta in enumerate(direction):
                        self.votes[axis][i]+=delta
            if learn:
                for word,gain in item.get('ideas',()):
                    if (word,key) not in self.ideas or self.ideas[word,key]['gain']<gain:
                        self.ideas[word,key]=dict(program=word,gain=gain,key=key,seed=seed)
            if trace is not None:
                trace.append({**item,'id':key,'seed':seed,'family':family})

    def finish(self,rows,seeds,learn):
        axis_counts=Counter(row['axis'] for row in rows)
        misses=Counter(row['axis'] for row in rows if row['id'] in self.failed)
        axes={}
        for name,n in axis_counts.items():
            stats=self.stats[name]
            axes[name]=dict(total=n,passed=n-misses[name],
                            rate=round(stats['success']/stats['attempts'],6))
        result=dict(total=len(rows),passed=len(rows)-len(self.failed),
                    failed={k:sorted(v) for k,v in self.failed.items()},hard=sorted(self.hard),
                    axes=axes,seeds=seeds,perSeed=[len(rows)-len(self.seed_failures[s]) for s in seeds],
                    families={k:dict(cases=len(self.families[k]),steps=v['attempts'],
                                successful=v['success'],spent=self.spent[k]) for k,v in self.methods.items()})
        if learn:
            result['directions']={k:[round(x/(fsum(map(abs,v)) or 1),6) for x in v]
                                  for k,v in self.votes.items()}
            candidates=sorted(self.ideas.values(),key=lambda x:(-x['gain'],x['program'],x['key']))
            kept=Counter()
            result['discoveries']=[]
            for item in candidates:
                if kept[item['program']]<3:
                    result['discoveries'].append(item)
                    kept[item['program']]+=1
                if len(result['discoveries'])>=24:
                    break
        return result


def evaluate(rows,candidates,seeds=PRIMARY,*,learn=False,extension=extra,trace=None):
    """Compile a seed once, then grade candidate-independent episodes in order."""
    if not rows or not candidates or not seeds or len(seeds)!=len(set(seeds)):
        raise ValueError('Empty or repeated input')
    if learn and (tuple(seeds)!=PRIMARY or extension is not extra):
        raise ValueError('Only the primary development panel supplies mutation advice')
    if trace is not None and len(candidates)!=1:
        raise ValueError('Trace one frozen equation at a time')
    summaries=[Summary(c) for c in candidates]
    for seed in seeds:
        for key,axis,hard,trials in compile_panel(rows,seed,extension):
            for result in summaries:
                result.record(seed,key,axis,hard,trials,learn,trace)
    return [s.finish(rows,seeds,learn) for s in summaries]


def grade(rows,candidates,generation):
    if len(rows)!=644 or {r['axis'] for r in rows}!=set(NAMES):
        raise ValueError('Every proposal requires the complete development suite')
    return [dict(id=c.identity,candidate=asdict(c),generation=generation,
                 complexity=c.complexity,**score)
            for c,score in zip(candidates,evaluate(rows,candidates,learn=True),strict=True)]

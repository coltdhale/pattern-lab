"""Publish complete, replay-checked generations without loading the qualification suite."""
from statistics import mean
from time import time, monotonic, sleep
import gzip
import json
import os
import subprocess
import sys

from checks import catalog
from dimensions import breakdown
from .evolution import rank
from .grading import PRIMARY, REPEAT, evaluate
from .model import Candidate
from .search import BASE, folder, put, read, run, version, exclusive

NAME='migration'
PUBLIC=BASE/'public.json'
IMPORT=BASE/'founders.json'
WAIT=12
TIMEOUT=420


def summary(r):
    c=Candidate.parse(r['candidate'])
    if r['id']!=c.identity:
        raise ValueError('Saved candidate identity differs')
    item=dict(id=r['id'],expression=c.expression(),candidate=r['candidate'],
              passed=r['passed'],generation=r['generation'],hardFailures=len(r['hard']))
    if 'repeat' in r:
        item['repeats']=dict(consistent=r['repeat']['consistent'])
        item['shifted']=r['shift']['passed']
    return item


def packet(root,generation):
    with gzip.open(root/f'round-{generation:07d}.json.gz','rt') as stream:
        return json.load(stream)


def trace_snapshot(rows,candidate,best):
    records=[]
    result=evaluate(rows,[candidate],PRIMARY,trace=records)[0]
    if result['failed']!=best['failed'] or result['hard'] or result['passed']!=best['passed']:
        raise RuntimeError('Replay of the winning equation did not match the saved score')
    traces={row['id']:[] for row in rows}
    for step in records:
        key=step.pop('id')
        if 'generated' in step:
            step.update(scene='Generated programs · '+step['family'],scores={},expected=[],
                        challenge=dict(axis=step['family'],split='development'))
        else:
            step['scores']={k:round(v,7) for k,v in step.pop('ranking').items()}
            step['expected']=step.pop('accepted')
            if step['challenge']:
                step['challenge'].setdefault('split','development')
        traces[key].append(step)
    return traces


def breakdowns(rows,best,traces,diagnostic):
    tests={'scenarioFailures':{'original'},'challengeFailures':{'transfer'},
           'purchaseFailures':{'evidence'},'contrastFailures':{'evidence-reversal'}}
    groups={label:[k for k,v in best['failed'].items() if set(v)&families]
            for label,families in tests.items()}
    base=set.union(*tests.values())
    groups['extensionFailures']=[k for k,v in best['failed'].items() if set(v)-base]
    if set().union(*groups.values())!=set(best['failed']):
        raise ValueError('Unaccounted failure')
    axes=breakdown(rows,best['failed'])
    for item,replay,probe in zip(axes,breakdown(rows,diagnostic['failed']),
                                 breakdown(rows,groups['challengeFailures']),strict=True):
        item['fresh']=replay['passed']
        item['probe']=probe['passed']
    def ids(family):
        return [k for k,v in traces.items() if any(s['family']==family for s in v)]
    return dict(name='Guided search',revision=4,axes=axes,purchases=ids('evidence'),
                contrasts=ids('evidence-reversal'),**groups)


def old_records(snapshot):
    return [dict(id=r['id'],formula=r['formula'],expression=r['expression'],
                 suite=r.get('suite',snapshot['version']),generation=r['generation'],
                 passed=r['passed']) for r in snapshot.get('previous',[])+snapshot['records']]


def archive_history(root,state,prior,initial,migration):
    """Keep the original seed export immutable when the previous worker retires."""
    records=old_records(prior)
    evaluations=prior.get('previousEvaluations',0)+prior['evaluations']
    for name in state.get('imports',{}):
        with gzip.open(root/(name+'.json.gz'),'rt') as stream:
            packet=json.load(stream)
        if packet['version']!=state['version'] or packet['sourceSuite']!=prior['version']:
            raise ValueError('Incompatible archive history')
        records.extend(packet['history'])
        evaluations+=packet['evaluationCount']
        leader=next(r for r in packet['candidates']+initial if r['id']==packet['leader'])
        migration['followup']=dict(generation=packet['generation'],priorId=packet['priorId'],
                                   priorScore=packet['priorScore'],rescored=leader['passed'],
                                   additional=len(packet['candidates']))
    return records,evaluations


def publish(root,started):
    """The diagnostic replay is fresh every round. Its outcomes never enter search state."""
    state=read(root/'state.json')
    if state['version']!=version():
        raise RuntimeError('Stale checkpoint')
    g=state['generation']
    before=read(PUBLIC) if PUBLIC.is_file() else {}
    if before.get('version')!=state['version']:
        before={}
    best=state['population'][state['leader']]
    c=Candidate.parse(best['candidate'])
    rows=catalog()
    prior=read(IMPORT)
    if before.get('leader',{}).get('id')==c.identity:
        traces=before['traces']
    else:
        traces=trace_snapshot(rows,c,best)
    seeds=[30_000_000+3*g+i for i in range(3)]
    replay=evaluate(rows,[c],seeds)[0]
    if replay['hard']:
        raise RuntimeError('A hard constraint failed during replay')
    leader=summary(best)
    leader['failed']=list(best['failed'])
    leader['reasons']=best['failed']
    leader['repeats']['failed']=list(best['repeat']['failed'])
    current=packet(root,g)
    initial=packet(root,0)['candidates']
    reference=next(r for r in initial if r['id']==Candidate().identity)
    previous=Candidate.parse(prior['leader']['formula']).identity
    previous_result=next(r for r in initial if r['id']==previous)
    migration=dict(generation=prior['generation'],priorId=prior['leader']['id'],
                   priorScore=prior['leader']['passed'],rescored=previous_result['passed'],
                   founders=len(initial),priorSuite=prior['version'])
    earlier,previous_evaluations=archive_history(root,state,prior,initial,migration)
    archive={r['id']:r for r in before.get('records',[])}
    for record in state['records']:
        key=record['id']
        if key not in archive:
            archive[key]=summary(read(root/f'winner-{key}.json'))
    # A round can already have been committed by a sandbox job before the
    # first publication. Do not invent diagnostic scores for earlier rounds.
    history=[h for h in before.get('history',[]) if h['g']<g]
    history.append(dict(g=g,best=best['passed'],audit=replay['passed'],
                        mean=round(mean(r['passed'] for r in current['candidates']),2)))
    view=dict(version=state['version'],generation=g,updated=time(),total=len(rows),
              seed=PRIMARY[0],seeds=PRIMARY,tieSeeds=REPEAT,started=before.get('started',time()),
              audit=dict(seed=seeds[0],seeds=seeds,passed=replay['passed'],failed=list(replay['failed'])),
              leader=leader,top=[summary(r) for r in sorted(state['population'].values(),key=rank)[:8]],
              migration=migration,batch=[dict(id=r['id'],passed=r['passed'],hard=len(r['hard']))
                                         for r in current['candidates']],
              feedback=state['feedback'],specialists=state['pools'],library=state['library'],
              frontier=state['frontier'],families=best['families'],variant=state['variant'],
              previous=earlier,records=list(archive.values())[-500:],history=history[-100:],
              previousEvaluations=previous_evaluations,
              evaluations=state['evaluations'],baseline=summary(reference),
              steps=sum(1+int(bool(s.get('followup'))) for v in traces.values() for s in v),
              traces=traces,benchmark=breakdowns(rows,best,traces,replay),
              catalog=[{k:r[k] for k in ('id','category','requirement','mode','setup','change',
                       'criterion','fixture','control','evidence','axis','dimension')} for r in rows],
              seconds=round(monotonic()-started,3),searchSeconds=state['seconds'])
    put(PUBLIC,view)
    print(f"Published generation {g} · {best['passed']}/644 · fresh {replay['passed']} · "
          f"{view['seconds']}s",flush=True)


def once():
    started=monotonic()
    root=folder(NAME)
    checkpoint=root/'state.json'
    if checkpoint.exists():
        # Retry publishing an interrupted generation before advancing again.
        state=read(checkpoint)
        prior=read(PUBLIC) if PUBLIC.exists() else {}
        if prior.get('version')!=state['version'] or prior.get('generation')!=state['generation']:
            publish(root,started)
            return
    run(NAME,1,int(os.environ.get('UCEE_WORKERS','2')),None if checkpoint.exists() else IMPORT)
    publish(root,started)


def main():
    if sys.argv[1:]==['once']:
        once()
        return
    with exclusive(BASE):
        (BASE/'stopped').unlink(missing_ok=True)
        while True:
            try:
                subprocess.run([sys.executable,'-Bu','-m','nextlab.live','once'],check=True,timeout=TIMEOUT)
            except (OSError,subprocess.SubprocessError) as exc:
                print('Search stopped at last checkpoint',exc,flush=True)
                # Avoid restart loops or silently changing the configuration.
                (BASE/'stopped').write_text(str(exc))
                while True:
                    sleep(3600)
            sleep(WAIT)


if __name__=='__main__':
    main()

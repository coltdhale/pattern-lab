"""Run only in disposable resident containers with temporary data, feed and bridge."""
import base64
import json
from pathlib import Path
import os
import subprocess
import sys
import time
import kev_adapter
from pattern_lab.village import valid, senses, Tracks, MENU, ITEMS


def sample(tick=1, applied=0, stage=0):
    return dict(protocol=2, tick=tick, applied=applied,
                retina=base64.b64encode(bytes((x+tick)%256 for x in range(960))).decode(),
                ears=[.05]*6, sight=[.4,.12,.3], grounded=True, contact=False,
                front=12, left=9, right=18, energy=.8, flow=[0.,0.,0.],
                stage=stage, item=ITEMS[stage], deliveries=0, daylight=.6, rain=0.)


def live():
    return json.loads(Path('/feed/live.json').read_bytes())


def main():
    assert os.environ['KEV_VILLAGE']=='/bridge' and 'tmpfs /feed ' in Path('/proc/mounts').read_text()
    f=sample()
    assert valid(f) and not valid(dict(f,energy=float('nan')))
    tracks=Tracks()
    assert not tracks.update(f)
    tracks.update(dict(f,sight=[]))
    assert tracks.update(f)==1
    raw=senses(f)
    assert raw==senses(dict(f,goal='answer',bearing=42,range=4,stage=3,item='Seed',x=13,z=1))
    assert raw['actions']==list(MENU)
    bridge=Path('/bridge/resident.sock')
    kev_adapter.PATH=bridge
    process=subprocess.Popen([sys.executable,'-B','-m','pattern_lab.resident','run'])
    try:
        for _ in range(1200):
            if bridge.is_socket() and Path('/feed/live.json').exists() and live()['status']=='running':
                break
            assert process.poll() is None
            time.sleep(.05)
        else:
            raise TimeoutError('Disposable resident did not start')
        with kev_adapter.Pilot() as p:
            ack=0
            stage=0
            commands=0
            maximum=0
            flow=[0.,0.,0.]
            for i in range(1,361):
                state=sample(commands+1,ack,stage)
                state["tick"]=i
                state['front']=1+commands%20
                state['flow']=flow
                before=time.monotonic()
                a=p.act(state)
                maximum=max(maximum,time.monotonic()-before)
                if a['seq']:
                    commands+=1
                    assert a['seq']>ack
                    ack=a['seq']
                    flow=[0.,a['move']*.16,a['turn']*.15]
                    if a['use'] and stage==0:
                        stage=1
                if commands>=36:
                    break
                assert -1 <= a['move'] <= 1 and -1 <= a['turn'] <= 1
                assert process.poll() is None
                time.sleep(max(0.,.18-(time.monotonic()-before)))
        time.sleep(3.5)
        s=live()
        print('Replies',commands,'Max local ms',round(1000*maximum),'adopted',s['village']['adopted'])
        v=s['village']
        print({k:v.get(k) for k in ('issued','applied','attempts','advances','unconfirmed','remembered','latency')})
        assert v['adopted'] and v['applied']>5 and maximum<.20 and 'wiring' not in s
        assert not v['connected']
        print('Channels',v['motors'])
        assert sum(v['motors'].values())==v['applied']
        assert v['advances']==int(stage>0)
        assert v['unconfirmed']==v['issued']-v['applied']
        Path('/data/test-view.json').write_text(json.dumps(s))
        old=s['playground']['steps']
        time.sleep(1)
        assert live()['playground']['steps']==old
    finally:
        if process.poll() is None:
            process.terminate()
        code=process.wait(timeout=60)
        if code:
            for l in Path('/data/actions.jsonl').read_text().splitlines()[-2:]:
                print(l[:900])
            raise RuntimeError('Resident stopped unexpectedly')
    saved=live()
    assert saved['status']=='stopped'
    print('Stopped safely at',saved['events'])
    resume=subprocess.Popen([sys.executable,'-B','-m','pattern_lab.resident','run'])
    try:
        for _ in range(1200):
            if live()['status']=='running':
                break
            assert resume.poll() is None
            time.sleep(.05)
        else:
            raise TimeoutError('Resume timed out')
        time.sleep(1)
        restored=live()
        assert restored['events']==saved['events']
        assert restored['village']['adopted'] and not restored['village']['connected']
        assert restored['playground']['steps']==old
        print('Resumed and waiting for Unity')
    finally:
        if resume.poll() is None:
            resume.terminate()
        assert resume.wait(timeout=60)==0


if __name__=='__main__':
    main()

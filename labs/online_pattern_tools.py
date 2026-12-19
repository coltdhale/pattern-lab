#!/usr/bin/env python3
"""Small digit-by-digit pattern lab; no training batches or network access.

This is the reference implementation supplied in the project brief.
"""
import argparse, csv, random, time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

@dataclass
class Pattern:
    name: str
    digits: str
    parts: tuple
    status: str = 'active'
    hits: deque = field(default_factory=deque)
    last_seen: int = 0
    archived_at: int = -1000000

class PatternLab:
    def __init__(self, max_active=40, max_records=300, max_len=6, short=100, long=1000, learn_short=3, learn_long=5):
        self.max_active,self.max_records,self.max_len=max_active,max_records,max_len
        self.short,self.long=short,long; self.learn_short,self.learn_long=learn_short,learn_long
        self.pos=0; self.recent=deque(maxlen=max_len); self.candidates={}; self.records={}; self.by_digits={}; self.next_id=1; self.events=[]; self.damage_backup=None; self.damage_at=None; self.match_digits=0
    def log(self,action,name='',detail=''): self.events.append((self.pos,action,name,str(detail)))
    def trim(self,positions):
        while positions and positions[0]<=self.pos-self.long: positions.popleft()
    def counts(self,positions):
        self.trim(positions); return sum(x>self.pos-self.short for x in positions),len(positions)
    def active(self): return [r for r in self.records.values() if r.status=='active']
    def dependents(self,name):
        affected={name}
        for r in self.records.values():
            if r.status=='active' and any(p in affected for p in r.parts): affected.add(r.name)
        return affected-{name}
    def weight(self,r):
        recent,historical=self.counts(r.hits); return round(2*recent/self.short+historical/self.long+.05*len(self.dependents(r.name)),4)
    def archive(self,r,reason): r.status='archived'; r.archived_at=self.pos; self.log('archive',r.name,reason)
    def make_room(self,reason):
        if len(self.active())<self.max_active:return True
        leaves=[r for r in self.active() if not self.dependents(r.name)]
        if not leaves:self.log('capacity_blocked','','No removable active leaf');return False
        self.archive(min(leaves,key=lambda r:(self.weight(r),r.last_seen)),reason);return True
    def prune_archive(self):
        if len(self.records)<self.max_records:return True
        referenced={p for r in self.records.values() for p in r.parts if p.startswith('P')}
        choices=[r for r in self.records.values() if r.status=='archived' and r.name not in referenced]
        if not choices:self.log('record_limit','','No safely forgettable archived record');return False
        victim=min(choices,key=lambda r:(self.weight(r),r.last_seen));self.log('forget',victim.name,'archive capacity: removed literal and definition');self.by_digits.pop(victim.digits,None);del self.records[victim.name];return True
    def parts_for(self,digits):
        possible=[r for r in self.active() if len(r.digits)<len(digits) and (digits.startswith(r.digits) or digits.endswith(r.digits))]
        if not possible:return tuple(digits)
        base=max(possible,key=lambda r:len(r.digits))
        return (base.name,)+tuple(digits[len(base.digits):]) if digits.startswith(base.digits) else tuple(digits[:-len(base.digits)])+(base.name,)
    def add(self,digits):
        if not self.make_room('capacity pressure') or not self.prune_archive():return
        name=f'P{self.next_id:04d}';self.next_id+=1;r=Pattern(name,digits,self.parts_for(digits),hits=deque(self.candidates[digits]),last_seen=self.pos);self.records[name]=r;self.by_digits[digits]=name;self.log('learn',name,f'{digits} = {" + ".join(r.parts)}')
    def step(self,digit):
        self.pos+=1;self.recent.append(digit);text=''.join(self.recent)
        matches=[r for r in self.active() if text.endswith(r.digits)]
        if matches:self.match_digits+=len(max(matches,key=lambda r:len(r.digits)).digits)
        for r in matches:r.hits.append(self.pos);r.last_seen=self.pos
        for length in range(2,min(self.max_len,len(text))+1):
            seq=text[-length:];positions=self.candidates.setdefault(seq,deque());positions.append(self.pos);recent,total=self.counts(positions);name=self.by_digits.get(seq)
            if name is None and recent>=self.learn_short and total>=self.learn_long:self.add(seq)
            elif name is not None:
                r=self.records[name]
                if r.status=='archived' and self.pos-r.archived_at>=self.short and recent>=self.learn_short:
                    deps_ok=all(not p.startswith('P') or (p in self.records and self.records[p].status=='active') for p in r.parts)
                    if deps_ok and self.make_room('reactivating recurring pattern'):r.status='active';r.last_seen=self.pos;self.log('reactivate',r.name,'pattern recurred')
        if self.pos%100==0:
            for seq in list(self.candidates):
                self.trim(self.candidates[seq])
                if not self.candidates[seq]:del self.candidates[seq]
            for r in list(self.active()):
                if self.pos-r.last_seen>=self.long and not self.dependents(r.name):self.archive(r,'changing relevance: no recent matches')
    def damage(self,mode):
        tools=[r for r in self.active() if self.dependents(r.name)]
        if not tools:self.log('damage_skipped','','No active tool with dependents');return
        tool=max(tools,key=lambda r:len(self.dependents(r.name)));affected=self.dependents(tool.name);self.log('damage',tool.name,f'mode={mode}; affected={len(affected)}; digits={tool.digits}')
        if mode=='restore':
            self.damage_backup=(tool.name,affected);tool.status='disabled'
            for name in affected:self.records[name].status='disabled'
            self.damage_at=self.pos
        elif mode=='rebuild':
            for name in affected:
                r=self.records[name]
                if tool.name in r.parts:r.parts=tuple(r.digits);self.log('rebuild',name,'replaced missing tool using retained full digits')
            self.by_digits.pop(tool.digits,None);del self.records[tool.name];self.log('forget',tool.name,'damage: deleted definition and literal')
        else:
            for name in affected|{tool.name}:
                r=self.records.pop(name);self.by_digits.pop(r.digits,None);self.log('forget',name,'damage: deleted definition and literal')
            self.candidates.clear()
    def restore(self):
        if not self.damage_backup:return
        tool,affected=self.damage_backup
        for r in self.records.values():
            if r.name==tool or r.name in affected:
                if all(not p.startswith('P') or (p in self.records and self.records[p].status=='active') for p in r.parts) and self.make_room('restoring damaged rule'):
                    r.status='active';self.log('restore',r.name,'from retained backup')
        self.damage_backup=None

def arguments():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--digits',type=int,default=5000);p.add_argument('--seconds',type=float,default=15);p.add_argument('--seed',type=int,default=42);p.add_argument('--active-limit',type=int,default=40);p.add_argument('--record-limit',type=int,default=300);p.add_argument('--damage-at',type=int,default=3000);p.add_argument('--damage-mode',choices=['restore','rebuild','forget'],default='restore');p.add_argument('--restore-delay',type=int,default=300);p.add_argument('--rate',type=float,default=.30);p.add_argument('--output',default='online_pattern_results');a=p.parse_args()
    if not 1<=a.digits<=1000000 or not 0<a.seconds<=60 or a.active_limit<2 or a.record_limit<a.active_limit or a.damage_at<0 or a.restore_delay<1 or not 0<=a.rate<=1:p.error('Invalid limits')
    return a

def simulate(a):
    lab=PatternLab(max_active=a.active_limit,max_records=a.record_limit);rng=random.Random(a.seed);pending=deque();start=time.monotonic();deadline=start+a.seconds;samples=[]
    while lab.pos<a.digits and time.monotonic()<deadline:
        if not pending:
            motifs=('137','5824') if lab.pos<a.digits//2 else ('137','9068');pending.extend(rng.choice(motifs) if rng.random()<a.rate else str(rng.randrange(10)))
        lab.step(pending.popleft())
        if a.damage_at and lab.pos==a.damage_at:lab.damage(a.damage_mode)
        if lab.damage_backup and lab.pos>=lab.damage_at+a.restore_delay:lab.restore()
        if lab.pos%100==0 or lab.pos==a.digits:samples.append((lab.pos,len(lab.active()),sum(r.status=='archived' for r in lab.records.values()),sum(r.status=='disabled' for r in lab.records.values()),lab.match_digits/lab.pos))
    return lab,samples,time.monotonic()-start

def main():
    a=arguments();lab,samples,elapsed=simulate(a);out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    with (out/'events.csv').open('w',newline='') as f:w=csv.writer(f);w.writerow(['digit_position','action','name','detail']);w.writerows(lab.events)
    with (out/'patterns.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['name','digits','parts','status','recent_matches','long_matches','active_dependents','weight'])
        for r in lab.records.values():
            recent,long=lab.counts(r.hits);w.writerow([r.name,r.digits,' + '.join(r.parts),r.status,recent,long,len(lab.dependents(r.name)),lab.weight(r)])
    with (out/'timeline.csv').open('w',newline='') as f:w=csv.writer(f);w.writerow(['digits_seen','active','archived','disabled','cumulative_match_length_per_digit']);w.writerows(samples)
    (out/'report.txt').write_text(f'Digits observed: {lab.pos} of {a.digits}\nElapsed seconds: {elapsed:.3f}\nDamage mode: {a.damage_mode}\n')
    print(f'Digits observed: {lab.pos}; results: {out.resolve()}')
if __name__=='__main__':main()

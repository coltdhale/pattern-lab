import json, statistics as st
from collections import defaultdict,Counter
def read(name):
    with open('results/'+name+'.jsonl') as f:
        yield from map(json.loads,f)
def aggregate(name,keys):
    groups=defaultdict(Counter)
    for row in read(name):
        bucket=groups[tuple(row[k] for k in keys)]
        for k in ('correct','n','steps','a','b','resumes','switches','spent','rest'):
            bucket[k]+=row.get(k,0)
    for k,c in groups.items():
        print(*k, c['correct'],c['n'], round(c['correct']/c['n'],4) if c['n'] else
              (c['a']+c['b'],c['resumes'],c['switches'],c['spent']))
if __name__=='__main__':
    aggregate('stress',['revision','recurrent'])
    aggregate('sequence',['method'])
    aggregate('discovery',['task','method'])

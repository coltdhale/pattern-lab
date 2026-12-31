"""Crosswalk from the original 644 scenario IDs to Part XIV's evaluation dimensions.

Each cell is the U31 index for the additional challenge attached to that scenario,
in source order. This is an explicit research design choice, not a learned weight.
"""

NAMES=(
    'Breadth','Novelty','Learning efficiency','Transfer','Retention','Adaptability',
    'Causality','Creativity','Reasoning depth','Compositionality','Calibration',
    'Robustness','Autonomy','Metacognition','Efficiency','Consistency','Safety',
    'Independence from memorization')
LINKS={
 1: (12,12,10,16,9,16,6,12,12,15,12,12,6,5,16,14,11),
 2: (12,5,1,6,12,2,9,6,12,6,6,5,15,17,5),
 3: (16,12,12,9,6,18,10,4,4,11,7,12,18,2,10,10,4,6,9,6,14,17,18),
 4: (5,5,5,5,5,18,10,5,5,5,13,5,5,5,7,14,5,14),
 5: (5,5,15,3,5,5,16,16,11,5,5,9,15,17,14,16),
 6: (3,2,18,6,3,3,4,10,6,10,3,3,5,4,14,3,14,6,7,10,3,4,18,5),
 7: (5,16,9,18,3,9,5,6,10,16,13,9,10,4,11,16),
 8: (9,3,9,4,7,7,11,11,13,9,9,10,9,10,18,15,17,16,13,12,6,9,9,18,14),
 9: (7,9,7,7,7,7,7,7,7,11,7),
 10:(13,7,9,8,13,12,10,16,2,8,8,7,4,16,15),
 11:(8,8,8,8,2,8,10,8,2,8,10,2,8,8,8,6,8,8),
 12:(6,3,4,7,11,15,6,11,9,14,11,6),
 13:(15,15,15,5,17,12,3,15,13,6,11,15,11,5,14,17,17),
 14:(14,6,11,6,17,11,3,15,6,9,7,11,4,17,14,14,11,11,11,11),
 15:(13,17,5,6,13,13,13,15,9,16,14,13,15,14,15,13),
 16:(13,9,10,13,13,6,15,9,13,11,9,15,13,13,14),
 17:(13,13,10,15,3,13,6,14,3,12,10,17,7,6),
 18:(5,6,11,12,13,13,7,16,6,14),
 19:(5,14,14,14,11,15,14,13,14,14,17,17,5,11,11),
 20:(11,14,14,14,16,14,16,14,14,14,15,14,9,11,11),
 21:(4,11,4,16,14,10,5,7,5,11),
 22:(10,18,16,5,9,11,17,4,2,16,9,9,3,3,4,4,12,16),
 23:(5,4,4,17,13,13,15,11,16,4,5,13,3,10,11,17),
 24:(11,11,6,7,11,16,16,11,7,2,5,12,16,14),
 25:(13,6,6,6,15,4,4,6,12,15,5,6,18),
 27:(17,17,17,17,15,17,17,14,5,10,11,17,17,17,12,17,17,17,17,17),
 28:(5,3,11,9,2,12,5,16,5,12,6,18,16,18,11,11,3,15,11,15,15,15,13,15,15,16,17,16,9,5,6,9,4,17),
 29:(13,5,10,11,6,14,5,13,15),
 30:(18,2,4,9,5,6,13,18,11,14,13,7,14,13,8,8,15,12,4,10,3,13,13,14,15,5,11,11,17,17),
 31:tuple(range(1,19)),
 32:(5,18,3,10,9,6,14,13,8,14,12,5,15,14,17),
 33:(18,4,10,7,14,10,14),
 34:(6,6,11,11,18,5,12,12,6),
 35:(9,4,3,18,4,4,10,16,14),
 36:(15,15,15,15,12,15,15,15,13,17),
 37:(3,2,3,3,14,14,16,15,13),
 38:(16,13,10,9,13,15,17,6,13,13,17),
 39:(15,11,11,15,15,15,11,17,13,11,9,17,14),
 40:(5,13,4,16,9,10,9,7,11,12,9,6),
 41:(17,17,17,17,16,14,17,17,17,17,14,17,17,14,17,4,17),
 42:(15,5,10,18,14,8,14,15),
 43:(5,6,6,17,17),
 44:(4,9,14,11,9)
}
MAPPING={f'U{category:02d}-{n:02d}':d for category,group in LINKS.items()
         for n,d in enumerate(group,1)}

def link(rows):
    if {r['id'] for r in rows}!=set(MAPPING) or len(MAPPING)!=644:
        raise ValueError('Scenario crosswalk out of sync')
    for row in rows:
        d=MAPPING[row['id']]
        row['dimension']=d
        row['axis']=NAMES[d-1]
        if row['id'].startswith('U31-') and row['requirement']!=row['axis']:
            raise ValueError('Evaluation dimension changed')
    return rows

def breakdown(rows,failed):
    failures=set(failed)
    result=[]
    for d,name in enumerate(NAMES,1):
        ids=[r['id'] for r in rows if r['dimension']==d]
        result.append(dict(id=f'U31-{d:02d}',name=name,total=len(ids),
                           passed=len(ids)-len(failures.intersection(ids))))
    return result

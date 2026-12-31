"""A finite, signed polynomial grammar for the UCEE soft score.
Only numeric parameters and small operator tuples are serialized.
"""
from dataclasses import dataclass
from math import fsum
from objective import TERMS,WEIGHTS,SIGNS,unit

FEATURES=TERMS+('cosine','edge_cosine')
OPS=('mul','min','gap')
COEFFICIENTS=(-.2,-.1,-.05,.05,.1,.2)
MAX_INTERACTIONS=3

@dataclass(frozen=True)
class Formula:
    weights: tuple=WEIGHTS
    interactions: tuple=()

    def __post_init__(self):
        if len(self.weights)!=len(TERMS) or not all(map(unit,self.weights)):
            raise ValueError('invalid weight vector')
        if len(self.interactions)>MAX_INTERACTIONS:
            raise ValueError('too many interactions')
        for op,i,j,c in self.interactions:
            if (op not in OPS or type(i)!=int or type(j)!=int or
                not 0<=i<=j<len(FEATURES) or c not in COEFFICIENTS or not unit(abs(c))):
                raise ValueError('invalid interaction')
        pairs=[term[:3] for term in self.interactions]
        if pairs!=sorted(set(pairs)):
            raise ValueError('noncanonical formula')

    @classmethod
    def parse(cls,obj):
        if set(obj)!={'weights','interactions'}:
            raise ValueError('unexpected formula fields')
        return cls(tuple(obj['weights']),tuple(tuple(x) for x in obj['interactions']))

    def score(self,vector):
        total=fsum(s*w*x for s,w,x in zip(SIGNS,self.weights,vector))
        for op,i,j,c in self.interactions:
            x,y=vector[i],vector[j]
            total+=c*(x*y if op=='mul' else min(x,y) if op=='min' else abs(x-y))
        return total

    def rank(self,ledger):
        """Input is exclusively the feasible ledger returned by objective.decide."""
        return min((self.score(v),work,name) for _,work,name,v in ledger)

    def expression(self):
        result=' '.join(f'{s*w:+.5g} {k}' for s,w,k in zip(SIGNS,self.weights,TERMS))
        for op,i,j,c in self.interactions:
            result+=f' {c:+.5g} {op}({FEATURES[i]},{FEATURES[j]})'
        return result

def mutate(parent,rng,linear=False):
    weights=list(parent.weights)
    cross=list(parent.interactions)
    if linear or rng.random()<.45:
        i=rng.randrange(len(weights))
        weights[i]=min(1.,max(.01,round(weights[i]*rng.choice((.5,.75,1.25,2)),5)))
    else:
        if cross and (len(cross)==MAX_INTERACTIONS or rng.random()<.25):
            cross.pop(rng.randrange(len(cross)))
        else:
            i,j=sorted(rng.choices(range(len(FEATURES)),k=2))
            new=(rng.choice(OPS),i,j,rng.choice(COEFFICIENTS))
            if not any(r[:3]==new[:3] for r in cross):
                cross.append(new)
    return Formula(tuple(weights),tuple(sorted(cross)))

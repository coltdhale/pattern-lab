"""Cosine on bounded, observed coordinates. An unknown match earns no credit."""
from math import fsum,isfinite,sqrt

def cosine(x,y):
    if len(x)!=len(y) or len(x)>512:
        raise ValueError('expected equal bounded dimensions')
    if any(type(v) not in (float,int) or not isfinite(v) for row in (x,y) for v in row):
        raise ValueError('invalid coordinate')
    # Rescaling first avoids overflow and underflow under a change of units.
    sx=max(map(abs,x),default=0.)
    sy=max(map(abs,y),default=0.)
    if not sx or not sy:
        return 0.
    a=[v/sx for v in x]
    b=[v/sy for v in y]
    dot=fsum(u*v for u,v in zip(a,b))
    norm=sqrt(fsum(u*u for u in a)*fsum(v*v for v in b))
    return max(-1.,min(1.,dot/norm))

def signature(mask,indices):
    # A known zero is -1. Missing coordinates never enter either vector.
    return [1 if (mask>>i)&1 else -1 for i in indices]

def match(cache,bits,seen):
    x=signature(bits,seen)
    return {k:cosine(x,signature(k,seen)) for k in cache}

def changes(mask,seen):
    """Differences along edges of the observed input cube. No imputation."""
    return [((mask>>j)&1)-((mask>>i)&1) for i in sorted(seen) for j in sorted(seen)
            if i<j and (i^j).bit_count()==1]

def structural(cache,bits,seen):
    query=changes(bits,seen)
    return {k:cosine(query,changes(k,seen)) for k in cache}

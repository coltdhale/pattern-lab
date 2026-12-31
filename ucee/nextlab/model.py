"""One ranker and one inherited, bounded procedure generator per candidate."""
from dataclasses import asdict, dataclass
from math import isfinite
from evolve import digest
from formula import FEATURES, Formula

# Each primitive maps [0,1]² into [0,1]. Integer leaves reference observations only.
BINARY = {
    'product': lambda a,b: a*b,
    'gap': lambda a,b: abs(a-b),
    'and': min,
    'or': max,
    'mean': lambda a,b: (a+b)/2,
    'inhibit': lambda a,b: a*(1-b),
    'excess': lambda a,b: max(0.,a-b),
    'saturate': lambda a,b: min(1.,a+b),
}
MAX_TERMS = 5
DEPTH = 4
OPS = 'LRSCID'
WIDTHS = (2, 4, 6, 8)
# Fixed gas, including collisions and recalled parent expansions.
GAS = 120


def tree(value, depth=DEPTH):
    if type(value) is int and 0 <= value < len(FEATURES):
        return value
    if depth == 0 or type(value) not in (tuple,list) or len(value)!=3:
        raise ValueError('Invalid expression depth, leaf or arity')
    op, left, right = value
    if type(op) is not str or op not in BINARY:
        raise ValueError('Unknown scalar operation')
    a,b = tree(left, depth-1),tree(right, depth-1)
    if op not in ('inhibit','excess') and repr(a)>repr(b):
        a,b = b,a
    return op,a,b


def value(t, vector):
    if type(t) is int:
        return vector[t]
    op,a,b = t
    return BINARY[op](value(a,vector),value(b,vector))


def describe(t):
    return FEATURES[t] if type(t) is int else f'{t[0]}({describe(t[1])},{describe(t[2])})'


def nodes(t):
    return 1 if type(t) is int else 1+nodes(t[1])+nodes(t[2])


@dataclass(frozen=True)
class Generator:
    # First three primitives rearrange positions, last three alter symbol values.
    order: str = OPS
    width: int = 4
    depth: int = 4
    macros: tuple = ()

    def __post_init__(self):
        if type(self.order) is not str or sorted(self.order)!=sorted(OPS):
            raise ValueError('Invalid primitive ordering')
        if type(self.width) is not int or self.width not in WIDTHS:
            raise ValueError('Invalid beam width')
        if type(self.depth) is not int or not 2<=self.depth<=6:
            raise ValueError('Invalid program depth')
        if (type(self.macros) is not tuple or len(self.macros)>6 or
                any(type(m) is not str or not 2<=len(m)<=5 or set(m)-set(OPS)
                    for m in self.macros) or len(set(self.macros))!=len(self.macros)):
            raise ValueError('Invalid reusable program')


@dataclass(frozen=True)
class Candidate:
    base: Formula = Formula()
    terms: tuple = ()
    generator: Generator = Generator()

    def __post_init__(self):
        if type(self.base) is not Formula or type(self.generator) is not Generator:
            raise ValueError('Bounded grammar required')
        if len(self.terms)>MAX_TERMS:
            raise ValueError('Too many nonlinear terms')
        frozen=[]
        for coefficient,expr in self.terms:
            if type(coefficient) not in (float,int) or not 0<abs(coefficient)<=.5:
                raise ValueError('Invalid interaction coefficient')
            frozen.append((coefficient,tree(expr)))
        if len({t for _,t in frozen})!=len(frozen):
            raise ValueError('Duplicate expression')
        object.__setattr__(self,'terms',tuple(sorted(frozen,key=lambda pair:repr(pair[1]))))

    @classmethod
    def parse(cls, spec):
        if not isinstance(spec,dict):
            raise ValueError('Expected a serialized candidate')
        if set(spec)=={'weights','interactions'}:
            return cls(Formula.parse(spec))
        if set(spec)!={'base','terms','generator'}:
            raise ValueError('Unexpected candidate fields')
        g=spec['generator']
        if set(g)!={'order','width','depth','macros'}:
            raise ValueError('Unexpected generator fields')
        return cls(Formula.parse(spec['base']),spec['terms'],
                   Generator(g['order'],g['width'],g['depth'],tuple(g['macros'])))

    @property
    def identity(self):
        return digest(asdict(self))[:24]

    @property
    def complexity(self):
        return sum(nodes(t) for _,t in self.terms)+3*len(self.base.interactions)+sum(map(len,self.generator.macros))

    def expression(self):
        return self.base.expression()+''.join(f' {c:+g} {describe(t)}' for c,t in self.terms)

    def score(self, vector):
        total=self.base.score(vector)
        for c,t in self.terms:
            total+=c*value(t,vector)
        if not isfinite(total):
            raise ArithmeticError('Nonfinite score')
        return total

    def rank(self, ledger):
        # The simulator has already removed infeasible actions. Neither grammar
        # can construct permissions, issue an action or revise the frame.
        return min((self.score(v),cost,label) for _,cost,label,v in ledger)

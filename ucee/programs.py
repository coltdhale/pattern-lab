"""A finite Boolean algebra. A word is the response on all eight possible inputs.
The response on unseen inputs is a hypothesis, never a label from the task.
"""
from dataclasses import dataclass
from objective import Frame, Offer, decide, WEIGHTS


@dataclass(frozen=True,slots=True)
class Expr:
    table: int
    op: str
    parents: tuple
    depth: int
    nodes: int


def inputs():
    return [Expr(sum(((i>>bit)&1)<<i for i in range(8)), f'x{bit}',(),0,1)
            for bit in range(3)]


def combine(op,a,b=None):
    if type(a) is not Expr or (b is not None and type(b) is not Expr):
        raise ValueError('Boolean arguments required')
    if op=='not' and b is None:
        return Expr(a.table^255,op,(a.table,),a.depth+1,a.nodes+1)
    if op not in ('and','or') or b is None:
        raise ValueError('unknown primitive or arity')
    table=(a.table & b.table) if op=='and' else (a.table | b.table)
    return Expr(table,op,tuple(sorted((a.table,b.table))),max(a.depth,b.depth)+1,a.nodes+b.nodes+1)


def generate(limit, library=(), depth=8):
    if type(limit) is not int or not 0<=limit<=70000 or not 0<=depth<=8:
        raise ValueError('invalid bound')
    known={}
    charged=0
    def add(expr):
        nonlocal charged
        charged+=1
        if expr.depth<=depth and expr.nodes<=128:
            known.setdefault(expr.table,expr)
    for expr in inputs()+[Expr(k,'recall',(),0,1) for k in library]:
        if charged>=limit:
            break
        if type(expr.table) is not int or not 0<=expr.table<=255:
            raise ValueError('bad library symbol')
        add(expr)
    # One unit per primitive attempted, including collisions. Earlier
    # parents make a DAG. Newly discovered words join the next breadth.
    first=0
    while charged<limit and len(known)<256 and first<len(known):
        layer=list(known.values())
        for i in range(first,len(layer)):
            if charged==limit:
                return known,charged
            add(combine('not',layer[i]))
            for j in range(i):
                for op in ('and','or'):
                    if charged==limit or len(known)==256:
                        return known,charged
                    add(combine(op,layer[i],layer[j]))
        first=len(layer)
    return known,charged


def label(mask, cases):
    return sum(1<<i for i in cases if mask & (1<<i))


def differences(a,b,cases):
    return label(a^b,cases).bit_count()


def select(words, search, visible, train, validation, library, version, weights=WEIGHTS):
    """Use only revealed bits. The test mask is never an argument."""
    if not train or not validation or set(train)&set(validation):
        raise ValueError('disjoint examples required')
    candidates=[]
    for k,e in words.items():
        fit=differences(k,visible,train)/len(train)
        error=differences(k,visible,validation)/len(validation)
        loss=(fit*len(train)+error*len(validation))/(len(train)+len(validation))
        # Reuse is credited only to a root using a validated library member.
        reused=[library[x] for x in e.parents if x in library]
        candidates.append(Offer(str(k),e.nodes,error,4*e.nodes,1-loss,fit,loss,
                                0.,0.,max(reused,default=0.),len(train)+len(validation),e.parents))
    f=Frame(search+128,search+128,frozenset(c.name for c in candidates))
    result=decide(f,candidates,search,weights,version)
    return (None if result.name=='rest' else int(result.name)),result


class Library:
    """Record promotion scores and the generating DAG.
    Promotions use the validation partition. Test examples never update it.
    """
    def __init__(self,limit=8):
        self.limit=limit
        self.entries={}

    def learn(self, words, proposed, examples, validation, task):
        if proposed is None or proposed not in words or not validation:
            return
        expr=words[proposed]
        if expr.nodes<=1:
            return
        # Net improvement over the strongest primitive fixed on training data.
        base=min(inputs(),key=lambda e:differences(e.table,examples[0],examples[1]))
        target=examples[0]
        gain=(differences(base.table,target,validation)-differences(proposed,target,validation))/len(validation)
        net=gain-expr.nodes/256
        self.store(words,proposed,net,task)

    def store(self,words,proposed,net,task):
        if proposed in self.entries:
            self.entries[proposed]['scores'].append([task,net])
            return
        if net<=0:
            return
        dag={}
        def trace(k):
            if k in dag:
                return
            node=words[k]
            dag[k]=[node.op,node.parents]
            for parent in node.parents:
                trace(parent)
        trace(proposed)
        self.entries[proposed]=dict(dag=dag,scores=[[task,net]])
        if len(self.entries)>self.limit:
            del self.entries[min(self.entries,key=self.merit)]

    def merit(self,key):
        scores=self.entries[key]['scores']
        return max(0.,sum(x for _,x in scores)/(1+len(scores)))

    def freeze(self):
        return {k:self.merit(k) for k in self.entries if self.merit(k)>0}

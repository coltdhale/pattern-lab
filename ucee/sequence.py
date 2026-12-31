"""Prequential prediction. A choice is committed before observing its label."""
from collections import defaultdict
from math import log2
from objective import Frame,Offer,WEIGHTS,decide,entropy

class Predictor:
    def __init__(self):
        self.stats=defaultdict(lambda:[0.,0.])
        self.loss=defaultdict(lambda:.25)
        self.bits=defaultdict(float)
        self.history=[]
        self.last=.5
        self.uses=defaultdict(int)
        self.total=0
        self.bank={}
        self.selected=None
        self.blend=None

    def issue(self,cap=39):
        self.bank={}
        self.blend=None
        for order in range(13):
            ctx=tuple(self.history[-order:]) if order else ()
            for decay in (1.,.94,.65):
                if len(self.bank)==cap:
                    return
                key=(order,decay)
                row=(key,ctx)
                a,b=self.stats.get(row,(0.,0.))
                self.bank[key]=((a+.5)/(a+b+1),a+b,row)

    def baselines(self):
        values={}
        for k in (0,3,6,12):
            if (k,1.) in self.bank:
                values[f'order{k}']=self.bank[k,1.][0]
        values['longest']=max(((k,p) for (k,d),(p,n,_) in self.bank.items()
                               if d==1 and (n>=3 or k==0)))[1]
        # Context mixture weighted by training codelength on earlier examples.
        mass=[(2**(-self.bits[key]-.1*key[0]),v[0]) for key,v in self.bank.items()]
        values['mixture']=sum(w*p for w,p in mass)/sum(w for w,_ in mass)
        return values

    def predict(self,revision,weights=WEIGHTS,adaptive=False,ensemble=False):
        offers=[]
        for key,(p,n,row) in self.bank.items():
            k,d=key
            association=abs(p-self.bank[0,d][0])
            error=self.loss[key]
            # Binary entropy reduction in one expected beta-Bernoulli update.
            info=max(0.,entropy(p)-p*entropy((p*(n+1)+1)/(n+2))-(1-p)*entropy(p*(n+1)/(n+2)))
            offers.append(Offer(str(key),k+1,error,2*k,p,association**2,
                          .5*error+.5*min(p,1-p),info,1/(1+self.uses[key]),
                          max(0.,self.loss[0,1.]-error),self.total if revision==7 else round(n)))
        size=len(self.bank)
        if ensemble:
            self.blend=self.baselines()['mixture']
            err=self.loss['mix']
            offers.append(Offer('mix',13,err,26,self.blend,
                               (self.blend-self.bank[0,1.][0])**2,
                               .5*err+.5*min(self.blend,1-self.blend),
                               samples=self.total))
            size+=1
        f=Frame(size+13,size+13,frozenset(c.name for c in offers),prior=self.last)
        if adaptive:
            weights=list(weights)
            weights[0]=min(1.,weights[0]*(1+2*self.loss[0,1.]))
        decision=decide(f,offers,size,weights,revision)
        self.selected=next((k for k in self.bank if str(k)==decision.name),None)
        if decision.name=='mix':
            self.selected='mix'
            return self.blend,decision
        return self.bank[self.selected][0] if self.selected else .5,decision

    def observe(self,bit):
        if bit is None:
            return
        for key,(p,n,row) in self.bank.items():
            a,b=self.stats[row]
            self.stats[row]=[a*key[1]+bit,b*key[1]+1-bit]
            self.bits[key]=.95*self.bits[key]-log2(p if bit else 1-p)
            self.loss[key]=.95*self.loss[key]+.05*(bit-p)**2
        if self.blend is not None:
            self.loss['mix']=.95*self.loss['mix']+.05*(bit-self.blend)**2
        if self.selected is not None:
            self.uses[self.selected]+=1
            self.last=self.blend if self.selected=='mix' else self.bank[self.selected][0]
        self.history=(self.history+[bit])[-12:]
        self.total+=1

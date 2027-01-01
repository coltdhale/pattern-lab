"""Choose the look-ahead that has beaten a control-blind return forecast.

Keep the original four-receipt grade in Central. Additional horizons compete
as *proposals* and cannot bypass that grade. Delays use confirmed controls,
never elapsed wall time or repeated polls.
"""
from .forecast_search import predict, grade

HORIZONS = (4, 8, 16, 32)


class TemporalForecasts:
    def __init__(self, data, bank, discount):
        self.bank = bank
        self.pending = data.setdefault('pending',[])
        self.history = data.setdefault('history',{})
        self.stats = data.setdefault('stats',{})
        self.weights = [discount**i for i in range(max(HORIZONS))]

    def begin(self, state, actions, reset):
        if reset:
            self.pending.clear()
        self.state = state
        self.predictions = {a:{} for a in actions}
        self.best = None
        merit = 0.
        for h in HORIZONS:
            role = 'credit/'+str(h)
            rows = self.history.get(role,[])
            if not rows:
                continue
            baseline = sum(r[2] for r in rows)/len(rows)
            for a in actions:
                same = [v for motor,_,v in rows if motor==a]
                related = [v for motor,s,v in rows if motor==a and state is not None and s==state]
                def shrink(values):
                    return (sum(values)+baseline)/(len(values)+1)
                self.predictions[a][role] = predict(self.bank,role,[
                    baseline,shrink(same),shrink(related),shrink(same[-8:])])
            n,loss,gain,recent = self.stats.get(role,(0,0.,0.,0.))
            # Compare relative error reductions rather than raw losses.
            # A longer average has lower variance even with no skill.
            quality = min(gain,n*recent)/(loss+1e-6)
            if n>=2*h and quality>merit:
                self.best,merit = h,quality

    def proposal(self, action):
        if self.best:
            return 2*self.predictions[action]['credit/'+str(self.best)]['estimate']-1
        return None

    def confirm(self, action, reward):
        self.pending.append([action,self.state,reward,self.predictions[action]])
        for h in HORIZONS:
            if len(self.pending)<h:
                break
            key = 'credit/'+str(h)
            trail = self.pending[-h:]
            a,state,_,saved = trail[0]
            result = sum(w*r[2] for w,r in zip(self.weights,trail))/sum(self.weights[:h])
            target = (result+1)/2
            rows = self.history.setdefault(key,[])
            rows.append([a,state,target])
            del rows[:-256]
            frozen = saved.pop(key,None)
            if frozen:
                blind = (frozen['values']['x0']-target)**2
                delta = blind-(frozen['estimate']-target)**2
                n,loss,gain,recent = self.stats.get(key,[0,0.,0.,0.])
                self.stats[key] = [n+1,loss+blind,gain+delta,recent+.05*(delta-recent)]
                grade(self.bank,frozen,target)
        del self.pending[:1-max(HORIZONS)]

"""A single decision rule for free interaction with an unfamiliar body.

Sources only predict the same discounted return. Their authority is fitted on
earlier, completed horizons. A prediction, its omission and its baseline are
all frozen at issue time. An unconfirmed command supplies no training row.
"""
import math

HORIZON = 4
DISCOUNT = .9
WEIGHTS = tuple(DISCOUNT**i for i in range(HORIZON))
MASS = sum(WEIGHTS)
CAPACITY = 256


def clip(x):
    return max(-1., min(1., x))


def mean(values):
    return sum(values)/len(values) if values else 0.


def initial():
    return dict(history=[], pending=[], previous=[], quality={}, count=0, graded=0,
                loss=0., baseline=0., censored=0)


def coefficient(record):
    """Online regression of the residual onto a forecast, shrunk toward zero."""
    if not record or record['gain'] <= 0 or record['recent'] <= 0:
        return 0.
    return max(0.,min(1.,record['cross']/(1+record['square'])))


def weights(offers, quality):
    # Matching predictions share a budget even if the same model has been
    # registered under multiple names. The baseline keeps unused mass.
    groups = {}
    for key, prediction in offers.items():
        groups.setdefault(round(prediction,8),[]).append(key)
    result = {}
    for group in groups.values():
        values = {k:coefficient(quality.get(k)) for k in group}
        total = sum(values.values())
        if total:
            mass = max(values.values())
            result.update({k:mass*v/total for k,v in values.items() if v})
    return result


def blend(prior, offers, trust):
    terms = [(w,offers[k]-prior) for k,w in trust.items()]
    return clip(prior+sum(w*x for w,x in terms)/max(1.,sum(w for w,x in terms)))


def grade(quality, frozen, target):
    """Learn only after observing the target. Do not refit the saved forecast."""
    prior = frozen['prior']
    loss = (target-frozen['estimate'])**2
    for name,p in frozen['offers'].items():
        row = quality.setdefault(name, dict(n=0,cross=0.,square=0.,gain=0.,recent=0.,marginal=0.))
        change = p-prior
        gain = (target-prior)**2-(target-p)**2
        row['n'] += 1
        # A finite effective history permits recovery after a reversal.
        decay = 1-1/CAPACITY
        row['cross'] = decay*row['cross']+change*(target-prior)
        row['square'] = decay*row['square']+change**2
        row['gain'] = decay*row['gain']+gain
        row['recent'] += (gain-row['recent'])/math.sqrt(CAPACITY)
        row['marginal'] += (target-frozen['without'][name])**2-loss


def comparable(rows, context, previous):
    """Use the longest supported pre-action history shared by different controls."""
    local = [r for r in rows if r['context']==context]
    for length in range(len(previous),-1,-1):
        subset = [r for r in local if not length or r['previous'][-length:]==previous[-length:]]
        if len({r['action'] for r in subset})>1:
            return subset,length
    return [],0


def renew_uncertainty(records, action, allowance):
    """Reopen a comparison as its last confirmed trial leaves working history.

    A model's per-action cases only age when that action is tried. The
    action-independent receipt window keeps dormant controls from looking
    permanently well measured. Spend at most the original uncertainty budget.
    """
    age = next((i for i,row in enumerate(reversed(records)) if row['action']==action),
               len(records))
    return max(allowance,min(1.,age/CAPACITY))


class Central:
    def __init__(self, data):
        self.d = data
        self.issued = None

    def begin(self, context, reset):
        d = self.d
        self.issued = None
        if reset:
            d['censored'] += len(d['pending'])
            d['pending'].clear()
            d['previous'].clear()
            # Keep generic estimates, invalidate locations in a broken frame.
            for row in d['history']:
                row['site'] = None
        self.investigations = None
        self.context = context
        self.controls, self.span = comparable(d['history'],context,d['previous'])
        self.prior = mean([r['target'] for r in self.controls or d['history']])
        self.passive = mean([r['reward'] for r in self.controls or d['history']])
        self.proposals = {}

    def offer(self, action, key, value):
        if math.isfinite(value):
            self.proposals.setdefault(action,{})[key] = clip(value)

    def recall(self, action, site, neighbours, response):
        """Read the same receipts by time, place, similarity and predicted effect.

        Estimate differences from comparable histories. When several actions
        encounter a predictable event, avoid assigning its entire value to
        the last motor that happened to be active.
        """
        rows = [r for r in self.d['history'] if r['action']==action]
        local = [r for r in rows if r['site']==site]
        matched = [r for r in self.controls if r['action']==action]

        def use(key, samples):
            if samples:
                residual = mean([r['target']-r['prior'] for r in samples])
                self.offer(action,key,self.prior+residual)
        if matched:
            # Compare like histories directly. If an effect follows all
            # controls equally, this estimate equals the control-blind mean.
            self.offer(action,'history',mean([r['target'] for r in matched]))
        use('place',local)
        for size in (4,16,64):
            if len(rows)>=size:
                use('recent/'+str(size),rows[-size:])
        if rows:
            use('similar',sorted(rows,key=neighbours,reverse=True)[:math.isqrt(len(rows))])
        if response is not None and self.d['history']:
            def distance(row):
                return sum((a-b)**2 for a,b in zip(response,row['response']))
            samples = sorted(self.d['history'], key=distance)
            use('effects',samples[:math.isqrt(len(samples))])

    def rank(self, actions):
        d = self.d
        # One uncertainty allowance. Its scale comes from real forecast
        # errors. Model count, novelty bonuses and adviser count cannot add
        # further exploration allowances.
        self.ranking = {}
        records = d['history'] + d['pending']
        scale = (1+d['loss'])/(1+d['graded'])
        for a in actions:
            offers = self.proposals.get(a,{})
            trust = weights(offers,d['quality'])
            estimate = blend(self.prior,offers,trust)
            if self.investigations:
                fraction = renew_uncertainty(records,a,self.investigations.allowance(a,offers))
            else:
                support = sum(r['action']==a for r in records)
                fraction = 1/math.sqrt(1+support)
            uncertainty = math.sqrt(scale*math.log(2+len(records)))*fraction
            self.ranking[a] = dict(prior=self.prior, estimate=estimate, offers=offers,
                                   trust=trust, uncertainty=uncertainty, score=estimate+uncertainty)
        return self.ranking

    def issue(self, action):
        row = self.ranking[action]
        without = {}
        for key in row['offers']:
            rest = {k:v for k,v in row['offers'].items() if k!=key}
            without[key] = blend(self.prior,rest,weights(rest,self.d['quality']))
        # A matched comparison may be absent. Never label zero evidence
        # as evidence that a control had no effect.
        alternatives = [r for r in self.controls if r['action']!=action]
        others = mean([r['reward'] for r in alternatives]) if alternatives else None
        self.issued = dict(row, action=action, context=self.context, otherReward=others,
                           alternatives=len(alternatives),previous=list(self.d['previous']), without=without)

    def confirm(self, reward, observation):
        if self.issued is None:
            raise ValueError('Missing or duplicate decision receipt')
        row, self.issued = self.issued, None
        d = self.d
        row.update(observation, reward=reward)
        d['count'] += 1
        d['pending'].append(row)
        d['previous'].append(row['action'])
        del d['previous'][:-HORIZON]
        if len(d['pending'])==HORIZON:
            # Each origin gets exactly one target, including the effects
            # that occurred during the next controls. No imaginary grades.
            target = sum(r['reward']*w for r,w in zip(d['pending'],WEIGHTS))/MASS
            origin = d['pending'].pop(0)
            grade(d['quality'],origin,target)
            d['graded'] += 1
            d['loss'] += (target-origin['estimate'])**2
            d['baseline'] += (target-origin['prior'])**2
            entry = {k:origin[k] for k in ('action','context','previous','site','scene','response','reward','prior')}
            d['history'].append(dict(entry,target=target))
            del d['history'][:-CAPACITY]
        total = max(1.,sum(row['trust'].values()))
        return dict(action=row['action'], estimate=row['estimate'], prior=row['prior'],
                    otherReward=row['otherReward'], alternatives=row['alternatives'],
                    uncertainty=row['uncertainty'], passive=self.passive, matches=len(self.controls),
                    span=self.span, graded=d['graded'], loss=d['loss'], baseline=d['baseline'],
                    censored=d['censored'], sources=[
                        [key,p,row['trust'].get(key,0.)/total,row['without'][key],
                         d['quality'].get(key,{}).get('marginal',0.)]
                        for key,p in row['offers'].items()])

    def consider(self, plan, rng, *, active, research, specialists, prospective):
        """All sources propose estimates before a single draw by Central.

        A one-step forecast has no privileged estimate of the remaining
        horizon. Complete it with the same action-blind baseline for everyone.
        """
        def immediate(a,key,value):
            self.offer(a,key,(value+(MASS-1)*self.prior)/MASS)

        for action, row in plan.items():
            self.offer(action,'world',row['value']/MASS)
            immediate(action,'immediate',row['immediate'])
            if self.investigations:
                value = self.investigations.temporal.proposal(action)
                if value is not None:
                    self.offer(action,'horizon',value)
            if self.investigations and action in self.investigations.memory:
                immediate(action,'cases',2*self.investigations.memory[action]['estimate']-1)
            if row.get('advice') and specialists:
                advice = row['advice']
                immediate(action,'context',advice['forecasts'].get(str(advice['selected']),advice['base']))
            if specialists:
                immediate(action,'specialists',specialists[action]['immediate']['value'])
                immediate(action,'recall',row['recalled'])
                self.offer(action,'imagination',row['imagined_return']/MASS)
                if row.get('answer_adjustment'):
                    immediate(action,'answer',row['immediate']+row['answer_adjustment'])
            if prospective and prospective.active and prospective.views[action]['support']:
                self.offer(action,'continuation',prospective.views[action]['estimate'])
            if research and research.mode=='active':
                for source,predictions in research.predictions.items():
                    if action in predictions:
                        self.offer(action,source,predictions[action])
        scores = self.rank(plan)
        if not active:
            return None
        for action, row in plan.items():
            r = scores[action]
            # Recompute the blended estimate without the research family.
            # Only the difference is attributed to those sources in the audit.
            names = research.predictions if research else {}
            rest = {k:v for k,v in r['offers'].items() if k not in names}
            base = blend(self.prior,rest,weights(rest,self.d['quality']))
            row.update(score=r['score'],utility=base,exploration=r['uncertainty'],
                       research=r['estimate']-base,central=True)
            if self.investigations and self.investigations.goal:
                plan_path = self.investigations.paths.get(action,self.investigations.best)
                row['experiment_route'] = plan_path[0]
                row['experiment_motor'] = self.investigations.goal['motor']
            if research:
                research.original[action] = base+r['uncertainty']
        high = max(r['score'] for r in scores.values())
        return rng.choice([a for a,r in scores.items() if r['score']==high])

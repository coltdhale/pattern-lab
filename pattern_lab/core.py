"""Online discovery of recurring combinations of model IDs."""
from collections import Counter

class Learner:
    def __init__(self, minimum=3, max_labels=200):
        self.rules=[]; self.minimum=minimum; self.max_labels=max_labels; self.next_id=1; self.events=[]
    def observe(self, firing_ids):
        # One activation snapshot is one ordered sequence. A composite is a reusable
        # model ID whose definition is a recurring adjacent sequence of prior IDs.
        stream=list(firing_ids)
        tokens=stream[:]
        for rule in self.rules:
            tokens=self._replace(tokens,rule['parts'],rule['model_id'])
        counts=Counter(tuple(tokens[i:i+n]) for n in range(2,len(tokens)+1) for i in range(len(tokens)-n+1))
        eligible=[(parts,count) for parts,count in counts.items() if count>=self.minimum and parts not in [tuple(r['parts']) for r in self.rules]]
        learned=None
        if eligible and len(self.rules)<self.max_labels:
            parts,count=max(eligible,key=lambda item:(len(item[0]),item[1]))
            rule={'model_id':f'C{self.next_id:04d}','label':f'composite_{self.next_id:04d}','parts':list(parts),'observations':count}
            self.next_id+=1;self.rules.append(rule);self.events.append(rule);learned=rule
        return {'firing_ids':stream,'pattern_tokens':tokens,'composites':self.rules.copy(),'learned':learned}
    @staticmethod
    def _replace(tokens, parts, model_id):
        out=[];i=0;parts=tuple(parts)
        while i<len(tokens):
            if tuple(tokens[i:i+len(parts)])==parts:out.append(model_id);i+=len(parts)
            else:out.append(tokens[i]);i+=1
        return out

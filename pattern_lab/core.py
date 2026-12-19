"""Small online learner used by the live API."""
from collections import Counter

def replace(seq, pair, label):
    out, i = [], 0
    while i < len(seq):
        if i + 1 < len(seq) and (seq[i], seq[i + 1]) == pair:
            out.append(label); i += 2
        else: out.append(seq[i]); i += 1
    return out

class Learner:
    def __init__(self, minimum=3, max_labels=200):
        self.rules=[]; self.disabled=set(); self.minimum=minimum; self.max_labels=max_labels
        self.next_id=1; self.counts=Counter(); self.events=[]
    def encode(self, text):
        tokens=list(text)
        for name,left,right,_ in self.rules:
            if name not in self.disabled: tokens=replace(tokens,(left,right),name)
        return tokens
    def observe(self,text):
        tokens=self.encode(text); score=len(text)-len(tokens); self.counts.update(text)
        learned=None
        if len(self.rules)<self.max_labels:
            pairs=Counter(zip(tokens,tokens[1:]))
            eligible=[(p,n) for p,n in pairs.items() if n>=self.minimum]
            if eligible:
                (left,right),count=max(eligible,key=lambda x:x[1]); name=f'P{self.next_id:04d}'; self.next_id+=1
                self.rules.append((name,left,right,str(left)+str(right)))
                learned={"action":"learn","pattern":name,"pair":[left,right],"count":count}; self.events.append(learned)
        return {"score":score,"tokens":tokens,"rules":len(self.rules),"learned":learned}

#!/usr/bin/env python3
"""Reference snippet from the project brief. The submitted source ends mid-method.
The runnable live service is implemented separately in pattern_lab.core.
"""
from collections import Counter

def replace(seq,pair,label):
    out,i=[],0
    while i<len(seq):
        if i+1<len(seq) and (seq[i],seq[i+1])==pair:out.append(label);i+=2
        else:out.append(seq[i]);i+=1
    return out

class Learner:
    def __init__(self,minimum,max_labels):
        self.rules=[];self.disabled=set();self.minimum=minimum;self.max_labels=max_labels;self.next_id=1;self.event_log=[]
    def encode(self,digits):
        tokens=list(digits)
        for name,left,right,_ in self.rules:
            if name not in self.disabled:tokens=replace(tokens,(left,right),name)
        return tokens
    def observe_and_learn(self,digits,batch):
        # The original prompt ended at tokens = self.encode(digits); no remaining source was provided.
        tokens=self.encode(digits)
        return tokens

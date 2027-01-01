"""One-decision counterfactual using only pre-choice terms and earlier receipts.

Later rows keep their actual histories. The tool measures which proposals
would change. It cannot predict the consequences of an unexecuted action.
"""
import argparse
from collections import Counter,deque
import json
import math
from pathlib import Path

from pattern_lab.central import CAPACITY, HORIZON, renew_uncertainty


def stream(paths):
    pending = {}
    for path in paths:
        with path.open('rb') as journal:
            for line in journal:
                if b'"Village' not in line[:120] or not line.endswith(b'\n'):
                    continue
                event = json.loads(line)
                if event.get('topic')=='Village':
                    pending.clear()
                    pending[event['number']] = event
                elif event.get('topic')=='Village feedback' and event.get('forEvent') in pending:
                    yield pending.pop(event['forEvent']),event


def audit(rows,window):
    history = []
    previous = None
    decisions = deque(maxlen=window)
    for event,receipt in rows:
        agency = receipt.get('agency') or {}
        parts = (event.get('purpose') or {}).get('parts',{})
        if len(history)>=CAPACITY and previous and parts and agency.get('action')==event['action']:
            scale = math.sqrt((1+previous['loss'])/(1+previous['graded'])*math.log(2+len(history)))
            original = {a:sum(v) for a,v in parts.items()}
            if max(original.values())-original[event['action']]>1e-5:
                raise ValueError('Decision does not match the recorded decomposition')
            adjusted = {a:original[a]-v[1]+scale*renew_uncertainty(history,a,v[1]/scale)
                        for a,v in parts.items()}
            # Count strict changes only. Never guess about the original random tie-break.
            proposed = (event['action'] if max(adjusted.values())-adjusted[event['action']]<=1e-5
                        else max(adjusted,key=adjusted.get))
            decisions.append((event['number'],event['action'],proposed,receipt['energy']))
        history.append(dict(action=event['action']))
        del history[:-(CAPACITY+HORIZON-1)]
        previous = agency
    if len(decisions)<window:
        raise ValueError('Too few scored receipts')
    return dict(first=decisions[0][0],last=decisions[-1][0],window=window,
                empty=sum(e==0 for _,_,_,e in decisions),
                changed=sum(a!=p for _,a,p,_ in decisions),
                actual=Counter(a for _,a,_,_ in decisions),proposed=Counter(p for _,_,p,_ in decisions))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('journal',nargs='+',type=Path)
    parser.add_argument('--window',type=int,default=256)
    args = parser.parse_args()
    print(json.dumps(audit(stream(args.journal),args.window)))


if __name__=='__main__':
    main()

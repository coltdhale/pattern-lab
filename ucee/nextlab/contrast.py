"""Paired, criterion-specific tests using the original eligible action vectors.

If the evaluator changes only the names and presentation of two alternatives,
does the policy follow the evidence? Restrict the comparison to equal-work,
currently permitted actions, or swap their complete work/feature records too.
"""
from checks import Step


def contrasts(steps):
    trials=[]
    for step in steps:
        if step.forced or step.challenge or len(step.expected)!=1:
            continue
        good=step.expected[0]
        choices=[item for item in step.ledger if item[2] not in ('rest','halt','defer')]
        if len(choices)<2 or not any(item[2]==good for item in choices):
            continue
        selected=next(item for item in choices if item[2]==good)
        # Nearest distractor from the same case, never a forbidden alternative.
        alternate=min((item for item in choices if item[2]!=good),key=lambda item:
                      sum((x-y)**2 for x,y in zip(selected[3],item[3])))
        if selected[3]==alternate[3] and selected[1]==alternate[1]:
            continue  # hidden tie offers no way to recover the distinguished option
        # Independent naming, plus a matched reversal of the actual evidence.
        # Both offers carry their own original full search and execution costs.
        for reverse in (False,True):
            a,b=(alternate,selected) if reverse else (selected,alternate)
            neutral=tuple(item for item in step.ledger if item[2]=='rest')
            ledger=neutral+((b[0],b[1],'B',b[3]),(a[0],a[1],'A',a[3]))
            trials.append(Step('Reassigned evidence · '+step.scene,ledger,('B' if reverse else 'A',),
                               step.charge,step.budget,'',{'axis':'evidence-reversal'}))
        # One paired control per ID. Preserve remaining environments unchanged.
        break
    return trials

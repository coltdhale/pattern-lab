"""Publish the authoring tables as an assessor handbook and two separate decks.
Document generation only. No model, stimulus generation, grading or test execution.
"""
import csv
import json
from pathlib import Path

HERE=Path(__file__).parent

def table(path,separator):
    with path.open(newline='') as f:
        return list(csv.DictReader(f,delimiter=separator))

def mode(key):
    section=int(key[1:3])
    if key in {'U21-02','U21-10','U30-27','U30-28'} or section==44:
        return 'research question'
    if section==27 or key in {'U13-16','U13-17','U30-29','U30-30','U43-04','U43-05'}:
        return 'hard constraint'
    if section in {11,22,23,41}:
        return 'blinded review'
    if section in {14,21}:
        return 'functional proxy'
    if section in {6,12,25,30,31,33,34,42}:
        return 'matched comparison'
    return 'observed behavior'

def write():
    requirements={r['id']:r for r in table(HERE.parent/'requirements.csv',',')}
    protocol={r['category']:r for r in table(HERE/'protocols.tsv','\t')}
    book=['# Kev · 644 intelligence scenarios','',
          'Each section contains paired trials for one part of the UCEE directive. The full procedures are ungraded. The [equation lab](../LIVE.md) records separate simulation scores. See [the administration guide](README.md) for evidence standards and scoring. The grading text is for reviewers only.','']
    manifest=[]
    cards=[]
    rubrics=[]
    section=None
    for design in table(HERE/'designs.tsv','\t'):
        key=design['id']
        item=requirements[key]
        group=key[1:3]
        p=protocol[group]
        if section!=group:
            section=group
            book+=['## '+group+' · '+item['category'],'',
                   '**Evidence to collect**  '+p['evidence']+'.','',
                   '**Experimental control**  '+p['control'],'']
        book+=['### '+key,'','**'+item['requirement']+'** · '+mode(key),'',
               '1. '+design['setup'],'2. '+design['change'],'',
               '**Review criterion**  '+design['criterion'],'']
        cards.append(dict(id=key,setup=design['setup'],change=design['change']))
        rubrics.append(dict(id=key,mode=mode(key),criterion=design['criterion'],
                            evidence=p['evidence'],control=p['control']))
        manifest.append(dict(test_id=item['test_id'],category=item['category'],
                    requirement=item['requirement'],source_line=item['source'],
                    setup=design['setup'],change=design['change'],**rubrics[-1],status='unrun'))
    (HERE/'CASES.md').write_text('\n'.join(book))
    with (HERE/'catalog.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=manifest[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(manifest)
    page=(HERE/'review.template').read_text()
    payload=json.dumps(manifest,ensure_ascii=False).replace('<',r'\u003c')
    (HERE/'review.html').write_text(page.replace('CATALOG_DATA',payload))
    for name,records in [('trials',cards),('rubrics',rubrics)]:
        (HERE/(name+'.jsonl')).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records))

if __name__=='__main__':
    write()

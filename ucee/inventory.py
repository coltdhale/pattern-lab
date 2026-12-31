"""Build trace records from the supplied outline. Never discard ambiguous overlaps."""
from pathlib import Path
import re, csv, json
from dimensions import MAPPING,NAMES
from collections import defaultdict

ROOT = Path(__file__).parent
SOURCE = ROOT.parent/'UCEE_Codex_Directive.md'
MARK = '<!-- UCEE register -->'
RANGES = [(135,151),(159,173),(181,203),(221,238),(244,259),(269,292),(310,325),
          (333,357),(371,381),(407,421),(429,446),(458,469),(485,501),(543,562),
          (588,603),(617,631),(663,676),(690,699),(709,723),(731,745),(759,768),
          (784,801),(809,824),(842,855),(867,879),None,(907,926),(942,975),
          (995,1003),(1015,1044),(1054,1071),(1085,1099),(1105,1111)]
PROSE = [[298],[393],[533],[572],[609],[637],[686],[832,834],[891],[893],[770]]
STAGES = ['Grounding','Associations','Concepts','Prediction','Causality','Problem solving',
          'Planning','Metacognition']
CATEGORIES = json.loads((ROOT/'categories.json').read_text())
# Scoped attributes keep their original category, even when the same word occurs twice.
def entries(lines):
    for category, bounds in enumerate(RANGES,1):
        if bounds is None:
            for stage in STAGES:
                yield category, lines.index(next(s for s in lines if s.startswith('- Adaptability and development:')))+1,stage,'Illustrative development stage','derived'
            continue
        for line in range(bounds[0],bounds[1]+1):
            text=lines[line-1].strip()
            if text.startswith('|'):
                name,definition=map(str.strip,text.strip('|').split('|'))
            elif text.startswith('- '):
                name=text[2:].rstrip('.')
                definition=list(CATEGORIES)[category-1]
            else:
                raise ValueError(f'Outline changed at line {line}. Review extraction ranges.')
            yield category,line,name,definition,'explicit'
    for category,numbers in enumerate(PROSE,34):
        for line in numbers:
            text=re.split('include |includes |recognize |knowledge of |distinction between ',lines[line-1],maxsplit=1)[1]
            text=text.removeprefix('knowledge of ')
            for name in text.rstrip('.').replace(', and ',', ').split(', '):
                yield category,line,name,list(CATEGORIES)[category-1],'prose'


def build():
    source=SOURCE.read_text().split(MARK)[0].rstrip()
    fixtures={line.split()[0]:line.split()[1] for line in
              (ROOT/'scenarios/fixtures.tsv').read_text().splitlines()}
    groups=defaultdict(list)
    labels=defaultdict(list)
    rows=[]
    evidence=json.loads((ROOT/'evidence.json').read_text())
    for cat,line,name,definition,origin in entries(source.splitlines()):
        group=list(CATEGORIES)[cat-1]
        key=f'U{cat:02d}-{len(groups[cat])+1:02d}'
        groups[cat].append(key)
        labels[name.casefold().replace('-',' ')].append(key)
        dim=None if origin=='derived' else MAPPING[key]
        proof=evidence.get(key)
        mechanism,code,test,scope=proof or ('','','','No behavioral evidence recorded')
        rows.append(dict(id=key,category=group,requirement=name,definition=definition,
                    source=line,origin=origin,mechanism=mechanism,code=code,
                    scenario='' if origin=='derived' else 'scenarios/CASES.md#'+key.lower(),
                    test_id='' if origin=='derived' else 'test_'+key.lower().replace('-','_'),
                    proxy=fixtures.get(key,''),
                    dimension_id=f'U31-{dim:02d}' if dim else '',
                    dimension=NAMES[dim-1] if dim else '',
                    replay='run_checks.py --id '+key if key in fixtures else '',
                    test=test,
                    status='restricted' if proof else 'open',limitations=scope))
    for row in rows:
        matches=labels[row['requirement'].casefold().replace('-',' ')]
        row['related_labels']=' '.join(k for k in matches if k!=row['id'])
    with (ROOT/'requirements.csv').open('w',newline='') as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    register=['','## UCEE thesis and requirements register','',
        'The thesis is to find out whether one recurrent decision system can learn, combine and retain the capabilities in this outline. Evidence must come from individual behavioral tests, transfer to new settings, and interactions among capabilities under one shared budget.',
        '', 'The [traceability manifest](ucee/requirements.csv) preserves each source occurrence. A row is a scoped requirement, evaluation criterion, classification or research question. A classification of a drive as unnecessary is not an instruction to pursue it. Theories of consciousness remain open questions.',
        '', 'I counted 536 explicit list and table entries and 108 prose entries. Eight sections contain one more entry each than the historical estimate. The supplied development section contains no list. The eight U26 entries below reconstruct that missing illustration from the inventory in section 2. This gives **644 source entries plus eight derived entries**. The five symbols in the illustrative decision formula are notation. Compound bullets stay together. Matching labels are cross-linked in the CSV. Only identical label and function within one scope would be merged.',
        '', 'See the [equation and experimental record](ucee/README.md). Each of the 644 directly sourced entries has a [paired scenario and grading criterion](ucee/scenarios/CASES.md). The eight reconstructed stages remain separate. The test field is reserved for executed evidence. The [equation lab](ucee/LIVE.md) scores simplified simulations for all 644 IDs. Each simulation includes a [transfer task](ucee/TRANSFER.md) associated with one of the 18 evaluation dimensions in Part XIV. The manifest records the chosen dimension. The original full procedures remain ungraded.','',
        '| ID range | Category | Earlier count | Indexed |','|---|---|---:|---:|']
    for i,(cat,count) in enumerate(CATEGORIES.items(),1):
        ids=groups[i]
        register.append(f'| {ids[0]} – {ids[-1]} | {cat} | {count} | {len(ids)}'+(' derived' if i==26 else '')+' |')
    register+=['','### Individual test targets','']
    for cat in range(1,45):
        register+=['#### '+list(CATEGORIES)[cat-1], '']
        for row in rows:
            if row['id'] in groups[cat]:
                target='[`'+row['id']+'`](ucee/'+row['scenario']+')' if row['scenario'] else '`'+row['id']+'`'
                register.append('- '+target+' '+row['requirement'])
        register+=['']
    SOURCE.write_text(source+'\n\n'+MARK+'\n'+'\n'.join(register))
    print(len(rows),'targets,',len(labels),'normalized labels,',len(evidence),'restricted mappings')

if __name__=='__main__':
    build()

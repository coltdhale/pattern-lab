"""Project real definitions and their inputs, separately from action statistics."""
from collections import Counter
import json

from .isolation import encoded, MAX_GRAPH


def graph(engine, *, compact=False):
    nodes = {}
    depth = {}

    def define(key, kind, label, inputs=(), detail=''):
        parents = list(dict.fromkeys(inputs))
        for parent in parents:
            if parent not in nodes:
                nodes[parent] = dict(kind='Input', label=parent, parents=[], detail='Observed feature')
        depth[key] = 1 + max((depth.get(parent, 0) for parent in parents), default=0)
        nodes[key] = dict(kind=kind, label=label, parents=parents, detail=detail, depth=depth[key])

    lab = engine.sensory.lab
    for channel, bank in lab.banks.items():
        for i, prototype in enumerate(bank):
            name = f'{channel}:{i}'
            define(name, 'Prototype', name, detail=f'{prototype.observations} observations · {len(prototype.center)} channels')
    for pair, name in engine.sensory.byte_rules.items():
        define(name, 'Chunk', name, pair, 'Ordered pair of text fragments')
    for pair, name in lab.patterns.items():
        define(name, 'Pattern', name, pair, 'Fires when both inputs occur together')
    for name, rule in engine.sensory.temporal.rules.items():
        define(name, 'Sequence', name, [rule.before, rule.after],
               f'{rule.before} precedes {rule.after} by {rule.lag} observations')
    for bit, model in enumerate(engine.text_stream.models):
        for name, pair in model.definitions.items():
            parents = [f'bit/{bit}/{s}' if s in model.definitions else str(s) for s in pair]
            define(f'bit/{bit}/{name}', 'Byte model', f'Bit {bit} · {name}', parents,
                   f'Predicts bit {bit} of a following byte')
    for i, pattern, recipe, hits, misses in engine.db.execute(
            'SELECT id,pattern,recipe,hits,misses FROM sequence_rules WHERE hits>misses ORDER BY id'):
        frame = json.loads(pattern)
        title = ' '.join(str(s) if isinstance(s, str) else f'[{s+1}]' for s in frame)
        inputs = ['word/' + s for s in frame if isinstance(s, str)]
        gaps, parts = json.loads(recipe)
        output = gaps[0]
        for part, gap in zip(parts, gaps[1:]):
            if isinstance(part, str):
                output += part
            else:
                source, path = part
                output += f'[{source+1}' + (f' + {len(path)} links' if path else '') + ']'
                for _, _, context in path:
                    inputs.extend('word/'+s for s in context if s)
            output += gap
        define(f'roles/sequence/{i}', 'Rule', title, inputs,
               f'{hits} confirmations · {misses} misses. Output form {output}')
    evaluated = 0
    for i, a, b, utility, scored in engine.db.execute('''SELECT p.id,p.a,p.b,p.utility,
            (coalesce(q.trials,0)>0 OR coalesce(r.weight,0)>0 OR coalesce(o.weight,0)>0)
            FROM pathway_pairs p JOIN pathway_usage u ON p.id=u.id
            LEFT JOIN pathway_quality q ON q.node='pair/'||p.id
            LEFT JOIN pathway_returns r ON r.id=p.id
            LEFT JOIN pathway_outcomes o ON o.id=p.id
            WHERE u.archived=0 ORDER BY p.id'''):
        evaluated += scored
        define(f'pair/{i}', 'Pathway', f'Pathway {i}',
               [p.removeprefix('sense/') for p in (a, b)],
               f'Evaluated · utility {utility:.3f}' if scored else 'Awaiting evidence')
    for i, action, child, hits, misses in engine.db.execute('''SELECT id,action,child,successes,failures
            FROM live_skills WHERE successes>failures ORDER BY id'''):
        define(f'skill/{i}', 'Skill', f'{action} · {i}', ['act/'+action] + ([f'skill/{child}'] if child else []),
               f'{hits} successful outcomes · {misses} failures')
    if getattr(engine.pathways, 'experts', None):
        names = {}
        restrict = ''
        if compact:
            restrict = """ WHERE k.id IN (SELECT id FROM expert_keys ORDER BY last DESC,id DESC LIMIT 2048)
                        OR k.id IN (SELECT id FROM expert_keys ORDER BY id DESC LIMIT 256) """
        for i, key, head, action, terms, parents, visits, source, on, earned, depth_i, portable, \
                last, priority, samples, started, learned, teachers, target, lag, bits in engine.db.execute("""
                SELECT k.id,k.signature,k.head,k.action,k.terms,k.parents,k.visits,k.source,k.enabled,
                       r.decision,k.depth,k.portable,k.last,k.priority,json_extract(m.body,'$.count'),
                       k.started,t.decision,(SELECT count(*) FROM specialist_sources s WHERE s.expert=k.id),q.target,q.lag,q.bits
                FROM expert_keys k JOIN expert_models m ON m.id=k.id
                LEFT JOIN signal_models q ON q.expert=k.id
                LEFT JOIN expert_revisions t ON t.expert=k.id AND t.stage='teachable'
                LEFT JOIN expert_revisions r
                       ON r.expert=k.id AND r.stage='breakthrough' """ + restrict + ' ORDER BY k.id'):
            names[key] = f'expert/{i}'
            parts = []
            for parent in json.loads(parents):
                if parent not in names:
                    ident = engine.pathways.experts.lookup(parent)[0]
                    names[parent] = f'expert/{ident}'
                    nodes[names[parent]] = dict(kind='Input', label=names[parent], parents=[],
                                                detail='Stored outside this projection')
                parts.append(names[parent])
            parts.extend(t.removeprefix('sense/') for t in json.loads(terms)
                         if not t.startswith(('prior/', 'question/')))
            state = 'available' if on else 'unplugged'
            record = f'first advantage at decision {earned}' if earned is not None else 'awaiting advantage'
            define(names[key], 'Specialist', f'S{i} · {head} · {action[:48]}', parts,
                   f'{source} · {state} · {visits} consultations · {record}')
            # Compact, read-only projection. No raw teaching records or
            # checkpoint paths go to the observer. Depth counts experts only.
            node = nodes[names[key]]
            if compact:
                # Repeated labels and JSON fields used to exhaust the graph
                # budget even with plenty of learning storage remaining.
                # observer/agents.js expands this tuple for the live view.
                node['agent'] = [i,head,action[:48],on,depth_i,source,portable,visits,
                                 samples,last,earned,learned,teachers,started,round(priority,7),
                                 node['depth'], *([target,lag,round(bits,5)] if target is not None else [])]
                del node['label'],node['detail'],node['depth']
                continue
            node['agent'] = dict(id=i, head=head, enabled=bool(on), depth=depth_i,
                origin=source, portable=bool(portable), visits=visits, trials=samples, priority=round(priority,7),
                started=started, last=last, earned=earned, teachable=learned, teachers=teachers)
            if target is not None:
                node['agent'].update(target=target,lag=lag,bits=bits)
    counts = Counter(n['kind'] for n in nodes.values() if n['kind'] != 'Input')
    visible = sum(counts.values())
    if compact and getattr(engine.pathways, 'experts', None):
        total, = engine.db.execute('SELECT count(*) FROM expert_keys').fetchone()
        if total:
            counts['Specialist'] = total
    result = dict(nodes=nodes, counts=counts, evaluated=evaluated, total=sum(counts.values()),
                  capacity=engine.sensory.limits(), edges=sum(len(v['parents']) for v in nodes.values()),
                  depth=max(depth.values(), default=0))
    if visible != result['total']:
        result['visible'] = visible
    return result


def projection(engine, compact, active):
    """A telemetry ceiling must never decide whether KEV can learn."""
    result = graph(engine, compact=compact)
    raw = encoded(result)
    if len(raw) <= MAX_GRAPH-256:
        return raw
    nodes = result['nodes']
    selected = {}
    remaining = MAX_GRAPH-8192
    # Keep references closed, including when a dependency chain is too big.
    for key in (*active, *reversed(nodes)):
        if key in selected or key not in nodes or nodes[key]['kind']=='Input':
            continue
        group, work, size = {}, [key], 0
        while work and size<=remaining:
            name = work.pop()
            if name in group or name in selected:
                continue
            group[name] = nodes[name]
            size += len(encoded({name:nodes[name]}))+1
            work.extend(nodes[name]['parents'])
        if size<=remaining:
            selected.update(group)
            remaining -= size
        if remaining<512:
            break
    result.update(nodes=selected, visible=sum(v['kind']!='Input' for v in selected.values()),
                  edges=sum(len(v['parents']) for v in selected.values()))
    return encoded(result)


def stats(engine):
    db = engine.db
    def count(table):
        return db.execute('SELECT count(*) FROM '+table).fetchone()[0]
    sequences = engine.sequences.status()
    return dict(decisions=engine.decisions.next_tick()-1, associations=count('pathway_votes'),
                transitions=count('live_edges'), pending=count('pathway_experiences'),
                candidates=sequences['rules']-sequences['confirmed'],
                archived=db.execute('SELECT count(*) FROM pathway_usage WHERE archived=1').fetchone()[0],
                bytes=db.execute('PRAGMA page_count').fetchone()[0] * db.execute('PRAGMA page_size').fetchone()[0])

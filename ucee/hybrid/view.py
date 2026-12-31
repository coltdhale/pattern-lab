"""Render the saved experiment as a standalone, offline decision replay."""
import json
from pathlib import Path

folder = Path(__file__).resolve().parents[1] / 'results' / 'hybrid'


def data():
    report = json.loads((folder/'report.json').read_bytes())
    trials = {}
    for line in ((folder/'paired.jsonl').read_text() + (folder/'plain.jsonl').read_text()).splitlines():
        row = json.loads(line)
        steps = row['steps']
        record = dict(ok=[int(s['success']) for s in steps])
        if row['mode'] == 'adaptive':
            record['weights'] = [round(100*next(iter(s['advice'].values()))['weight'], 1) for s in steps]
        trials.setdefault(row['seed'], {})[row['mode']] = record
    paired = json.loads((folder/'panel.json').read_bytes())
    extra = json.loads((folder/'repeat.json').read_bytes())
    panels = []
    for key, panel in [*paired.items(), *extra.items()]:
        if isinstance(panel, dict):
            panels.append([panel['seeds'][0], panel['original']['passed'], panel['joined']['passed'],
                           panel['original']['axes']['Creativity']['passed'],
                           panel['joined']['axes']['Creativity']['passed'], len(panel['lost'])])
    return dict(trials=trials, panels=panels, programs=report['programs'])


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kev · How knowledge transfers</title>
<style>
:root{color-scheme:dark;--bg:#100d09;--line:#453627;--muted:#c6b7a6;--gold:#ffb44d;--teal:#8bdac2}
body{background:radial-gradient(ellipse at 65% -25%,#462708,transparent 50%),var(--bg);color:#fff1dc;font:16px/1.55 system-ui;margin:auto;max-width:1040px;padding:38px 5vw 90px}
h1,h2,h3,p{margin:0}h1{font-size:clamp(32px,5.5vw,62px);line-height:1.08;letter-spacing:-.05em;margin:14px 0}
h2{font-weight:600;font-size:23px;letter-spacing:-.02em;margin:32px 0 6px}
p{max-width:80ch;color:var(--muted);margin:8px 0 14px}
.eyebrow,small{font:12px/1.55 ui-monospace,monospace;color:var(--gold);letter-spacing:.04em}
select{padding:9px 13px;border-radius:7px;background:#261c11;border:1px solid #865f30;color:#fff1dc;font:inherit}
.flex{display:flex;gap:16px;flex-wrap:wrap;align-items:center;justify-content:space-between}
label{color:var(--muted);font-size:14px}.cards{display:grid;gap:10px;grid-template-columns:repeat(3,1fr);margin-top:28px}
.card{padding:16px 20px;border:1px solid var(--line);background:#1e160de0;border-radius:12px;color:var(--muted);font-size:14px}
strong{color:#ffe4b7}b{font:550 35px/1.3 system-ui;display:block;color:var(--gold);letter-spacing:-.035em}
#compare{margin:18px 0}#compare>div{display:grid;grid-template-columns:225px 1fr 62px;gap:13px;align-items:center;font-size:14px;padding:8px 0}
#compare i{display:block;height:12px;background:var(--gold);border-radius:2px}#compare em{background:#33281e;border-radius:2px}
#compare span{text-align:right;font-variant-numeric:tabular-nums}button:hover{cursor:pointer}details{padding:12px 0;border-top:1px solid var(--line)}summary{cursor:pointer;color:#ffcf8a}
#history{display:grid;grid-template-columns:repeat(48,1fr);gap:2px;height:100px;align-items:end;border-bottom:1px solid var(--line);margin-top:24px}
#history div{background:var(--teal);min-height:2px}
.labels{display:grid;grid-template-columns:12fr 8fr 12fr 8fr 8fr;text-align:center;font-size:12px;color:var(--muted)}
.labels span{border-left:1px solid var(--line);padding:6px 0}table{border-collapse:collapse;width:100%;text-align:right;font-variant-numeric:tabular-nums}
th,td{border-bottom:1px solid var(--line);padding:11px 8px}th{font-size:13px;font-weight:500;color:var(--muted)}th:first-child,td:first-child{text-align:left}
tfoot{font-size:14px}.scroller{overflow:auto}a{color:var(--teal)}
@media(max-width:650px){body{padding:22px 16px 65px}.cards{grid-template-columns:1fr;gap:6px}.card{display:flex;align-items:center;justify-content:space-between;padding:8px 13px}b{font-size:26px}#compare>div{grid-template-columns:134px 1fr 51px;gap:8px;font-size:13px}.labels{font-size:10px}td,th{font-size:12px;padding:10px 3px}#history{gap:1px}}
</style>
<header class="flex"><div class="eyebrow">KEV / UCEE &nbsp; · &nbsp; RESEARCH LOG</div><small>31 DEC 2026 &nbsp; / &nbsp; ISOLATED REPLAY</small></header>
<h1>What carried over?</h1>
<p>Kev learned short programs from outcomes, then picked actions with unfamiliar names on longer inputs. Remembering which transformations had failed gave him an advantage when the rule changed. Adding the evolved equation had no clear extra benefit.</p>
<div class="cards">
<div class="card">Resident planner<b>25.8%</b></div>
<div class="card">Failure memory alone<b>86.6%</b></div>
<div class="card">Adaptive blend<b>86.5%</b></div>
</div>
<p>Correct choices across the first 40 steps of each of 24 worlds. The final eight steps use a random target and are reported separately. Each version starts fresh and sees the same menus.</p>
<h2>Where did each version succeed?</h2>
<p>Each turn offers four possible outputs. The learner sees a sequence and the alternatives. After choosing, it learns only whether that choice worked. The hidden transformation changes without warning in step 21, then returns in step 33.</p>
<div class="flex">
<label>Phase &nbsp;<select id="phase"><option value="0,40">All structured steps</option><option value="0,12">Initial learning</option><option value="12,20">New names and lengths</option><option value="20,32">Changed rule</option><option value="32,40">Original rule returns</option><option value="40,48">Random control</option></select></label>
<label>World &nbsp;<select id="seed"><option value="all">All 24 worlds</option></select></label></div>
<div id="compare" aria-live="polite"></div>
<details><summary>What each version includes</summary>
<p>Resident uses Kev's existing planner and specialists. Equation adds the frozen score. Rules adds program discovery with a simple goal error. The next two versions use the equation with learned rules, with or without resetting working evidence after a contradiction. Failure memory learns what to avoid from unsuccessful actions. The ranked version still uses the equation to sort programs. Failure memory alone removes it entirely and omits the inherited programs. The adaptive blend also adjusts the equation’s influence from observed forecast errors.</p>
<p>Compared with failure memory alone, the adaptive blend changed structured accuracy by −0.10 percentage points. The paired 95% interval ran from −0.48 to +0.27 across the 24 worlds. The sample is small and covers one symbolic task family.</p>
</details>
<h2>How much influence did the equation get?</h2>
<p id="readout"></p>
<div id="history" aria-label="Equation weight by decision"></div>
<div class="labels"><span>Learn</span><span>Transfer</span><span>Change</span><span>Return</span><span>Random</span></div>
<p>Each bar shows the weight assigned to the equation inside the adviser, from 0 to 100%. The resident still controls the final action. The selector above filters by world. All 48 steps appear here.</p>
<h2>What changed on the 644 simulations?</h2>
<p>A separate experiment kept the equation fixed and replaced its program generator. The new search combines forward steps from the input with backward steps from the demonstrated output. The blind grader and the 120-attempt ceiling stayed the same.</p>
<div class="scroller"><table><thead><tr><th>First seed</th><th>Original /644</th><th>Two-way /644</th><th>Creativity /20</th><th>Lost IDs</th></tr></thead><tbody id="panels"></tbody></table></div>
<p>Each row uses three seeds. The first is the original development panel. The other four apply changed conditions. These are simulation results. The reserved qualification tasks remain untouched.</p>
<h2>Where the search breaks down</h2>
<p>On 100 new examples at each length, the search had to infer a hidden procedure and apply it to five longer sequences without error.</p>
<table><thead><tr><th>Hidden steps</th><th>Original</th><th>Two-way</th></tr></thead><tbody id="programs"></tbody></table>
<p>All six primitive operations are reversible. These results leave noisy, irreversible and open-ended problems unresolved. Program search also takes extra work in the resident comparisons.</p>
<small>FROZEN EQUATION &nbsp; 44769fa7cb2339f1fc49dcdd &nbsp; / &nbsp; NO LIVE DATA</small>
<script>
const data=__DATA__, $=id=>document.getElementById(id);
const names={native:'Resident',equation:'Resident + equation',rules:'Resident + rules',fixed:'Blend without reset',hybrid:'Blend with reset',exclude:'Failure memory + ranked rules',plain:'Failure memory alone',adaptive:'Adaptive blend'};
for(const seed of Object.keys(data.trials))$('seed').add(new Option(seed,seed));
const avg=items=>items.reduce((a,b)=>a+b,0)/items.length;
function node(tag,text){const n=document.createElement(tag);if(text!=null)n.textContent=text;return n}
function render(){
 const selected=$('seed').value, worlds=selected==='all'?Object.values(data.trials):[data.trials[selected]];
 const [a,b]=$('phase').value.split(',').map(Number);
 $('compare').replaceChildren();$('history').replaceChildren();
 for(const [id,label] of Object.entries(names)){
  const p=100*avg(worlds.flatMap(w=>w[id].ok.slice(a,b))), row=node('div'), bar=node('i'), track=node('em');
  bar.style.width=p+'%';if(id==='adaptive')bar.style.background='var(--teal)';
  track.append(bar);row.append(node('div',label),track,node('span',p.toFixed(1)+'%'));$('compare').append(row)
 }
 const weights=worlds[0].adaptive.weights.map((_,i)=>avg(worlds.map(w=>w.adaptive.weights[i])));
 weights.forEach((v,i)=>{const bar=node('div');bar.style.height=v+'%';bar.title='Step '+(i+1)+' · '+v.toFixed(1)+'%';$('history').append(bar)});
 $('readout').textContent='The equation started at 50%. By the end of the transfer phase its weight was '+weights[19].toFixed(1)+'% for this selection.';
}
function row(id,values){const tr=node('tr');for(const v of values)tr.append(node('td',v));$(id).append(tr)}
for(const [seed,x,y,c,d,l] of data.panels)row('panels',[seed,x,y,c+' → '+d,l]);
for(const [n,p] of Object.entries(data.programs))row('programs',[n,p.beam+'%',p.joined+'%']);
$('phase').onchange=$('seed').onchange=render;render()
</script></html>"""

if __name__ == '__main__':
    (folder/'replay.html').write_text(PAGE.replace('__DATA__', json.dumps(data(), separators=(',', ':'))))

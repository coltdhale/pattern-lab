'use strict';
const $=id=>document.getElementById(id);
const set=(id,value)=>{$(id).textContent=value};
const num=n=>n.toLocaleString('en-US');
const el=(name,value='')=>{const n=document.createElement(name);n.textContent=value;return n};
let data,current='',filtered=[],clockOffset=0,busy=false;
const selected=()=>data.catalog.find(item=>item.id===current);
const failed=key=>data.leader.failed.includes(key);
const misses=key=>data.leader.repeats?.misses?.[key]||Number(data.leader.repeats?.failed?.includes(key)||false);
const replayFailed=key=>data.audit.failed.includes(key);

function download(name,object){
  const url=URL.createObjectURL(new Blob([JSON.stringify(object,null,2)],{type:'application/json'}));
  const a=el('a');
  a.href=url;a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(url),5000);
}
function saveFormula(r){
  download('kev-'+r.id+'.json',{suite:r.suite||data.version,seeds:data.seeds,...r});
}
$('saveRun').onclick=()=>download('kev-equations-'+data.generation+'.json',data);
$('saveEquation').onclick=()=>saveFormula(data.leader);

function chart(){
  const graph=$('history'),rows=data.history;
  graph.replaceChildren();
  const low=Math.floor((Math.min(...rows.map(x=>Math.min(x.mean,x.audit,data.baseline.passed)))-4)/5)*5;
  const high=data.total;
  function svg(name,attrs,content){
    const node=document.createElementNS('http://www.w3.org/2000/svg',name);
    for(const k of Object.keys(attrs))node.setAttribute(k,attrs[k]);
    if(content!==undefined)node.textContent=content;
    graph.append(node);return node;
  }
  const x=i=>48+535*i/Math.max(1,rows.length-1);
  const y=n=>158-142*(n-low)/(high-low);
  const label=(x,y,t)=>svg('text',{x,y,fill:'#cfb18c','font-size':12,'font-family':'monospace'},t);
  for(let j=0;j<=4;j++){
    const level=Math.round(low+(high-low)*j/4);
    svg('path',{d:'M45 '+y(level)+' H590',stroke:'#49341d','stroke-dasharray':j===4?'':'4 5'});
    label(6,y(level)+4,level);
  }
  label(46,183,'G'+rows[0].g);
  if(rows.length>1)label(538,183,'G'+data.generation);
  for(const [key,color] of [['mean','#b48d59'],['audit','#84c7c6'],['best','#ffbf4b']]){
    svg('polyline',{points:rows.map((r,i)=>x(i)+','+y(r[key])).join(' '),stroke:color,'stroke-width':key==='best'?2.6:1.9,fill:'none'});
    rows.forEach((r,i)=>{
      const point=svg('circle',{cx:x(i),cy:y(r[key]),r:i===rows.length-1?4:2,fill:color});
      const title=document.createElementNS(point.namespaceURI,'title');
      title.textContent='Generation '+r.g+' · '+key+' '+r[key];point.append(title);
    });
  }
  set('range',rows.length+' generation'+(rows.length===1?'':'s'));
}

const components=[
  ['scenarioFailures','Original scenarios'],
  ['challengeFailures','Transfer tasks'],
  ['purchaseFailures','Evidence decisions'],
  ['extensionFailures','Additional exercises'],
  ['contrastFailures','Evidence reversals']
];
function dimensions(first){
  const b=data.benchmark;
  $('dimensions').hidden=!b;
  if(!b)return;
  if(first){
    $('axis').length=1;
    for(const a of b.axes)$('axis').add(new Option(a.name,a.name));
  }
  const totals=$('components');totals.replaceChildren();
  for(const [key,label] of components){
    if(!b[key])continue;
    const n=key==='purchaseFailures'?b.purchases.length:key==='contrastFailures'?b.contrasts.length:data.total;
    const piece=el('span',label);
    piece.append(el('strong',(n-b[key].length)+' / '+n));
    totals.append(piece);
  }
  const checks=b.purchases.flatMap(id=>data.traces[id].filter(step=>step.challenge?.expectedCosts));
  const bought=checks.filter(step=>step.followup);
  const over=bought.filter(step=>!step.expected.includes(step.chosen)).length;
  const under=checks.filter(step=>!step.followup&&step.expected.includes('Inspect evidence')).length;
  set('purchases','Across '+checks.length+' reports on three seeds, the leader paid for '+bought.length+' checks. In '+over+' cases checking cost more than the expected error. It skipped '+under+' checks that would have been worth the cost.');
  const axes=$('axes');
  const focused=axes.contains(document.activeElement)&&document.activeElement.dataset.axis;
  axes.replaceChildren();
  for(const a of b.axes){
    const btn=el('button',a.name);
    btn.dataset.axis=a.name;
    btn.setAttribute('aria-pressed',String($('axis').value===a.name));
    btn.title=a.id+' · '+a.probe+' of '+a.total+' passed the transfer task alone';
    btn.setAttribute('aria-label',a.name+' · '+a.passed+' of '+a.total+' primary · '+a.fresh+' of '+a.total+' shifted replay');
    const bar=el('i');
    bar.style.setProperty('--primary',100*a.passed/a.total+'%');
    bar.style.setProperty('--shifted',100*a.fresh/a.total+'%');
    btn.append(el('span',a.passed+'/'+a.total),el('em',a.fresh+'/'+a.total),bar);
    btn.onclick=()=>{
      resetFilters();
      $('axis').value=a.name;
      gallery();
      $('results').scrollIntoView({block:'start'});
      $('axis').focus({preventScroll:true});
    };
    axes.append(btn);
    if(focused===a.name)btn.focus({preventScroll:true});
  }
}
function showCase(){
  const row=selected();
  $('detail').hidden=!row;
  if(!row)return;
  const ok=!failed(row.id);
  set('code',row.id+' · '+row.category);
  set('result',(ok?'Passed':'Failed')+' · replay '+(replayFailed(row.id)?'failed':'passed'));
  $('result').classList.toggle('failed',!ok);
  set('capability',row.requirement);
  set('fixture',row.fixture+' · '+(row.axis||row.mode));
  const b=data.benchmark;
  const parts=b?components.filter(([k])=>b[k]&&(k!=='purchaseFailures'||b.purchases.includes(row.id))&&(k!=='contrastFailures'||b.contrasts.includes(row.id))):[];
  set('reason',parts.map(([k,label])=>(k==='contrastFailures'?'Reversal':label.split(' ')[0])+(b[k].includes(row.id)?' failed':' passed')).join(' · '));
  const reasons=data.leader.reasons?.[row.id]||[];
  const repeated=misses(row.id)?'Missed at least one repeat.':'Passed all repeats.';
  set('repetitions',data.migration?(reasons.length?'Failed '+reasons.join(', ')+'. ':'')+repeated:misses(row.id)+' failures in '+(data.tieSeeds?.length||0)+' additional runs for this formula.');
  $('repetitions').classList.toggle('failedText',!!misses(row.id));
  for(const k of ['setup','change','criterion','evidence','control'])set(k,row[k]);
  const steps=data.traces[row.id];
  const perSeed=steps.length/data.seeds.length;
  const trace=$('trace');trace.replaceChildren();
  steps.forEach((step,i)=>{
    const box=el('div');
    if(!step.ok)box.classList.add('bad');
    const seed=step.seed??data.seeds[Math.floor(i/perSeed)];
    box.append(el('b',(step.ok?'✓ ':'× ')+'Seed '+seed+' · '+step.chosen+' · '+step.spent+'/'+step.budget+' units'));
    const probe=step.challenge;
    if(probe){
      const label=el('div',probe.axis+' · '+probe.split);
      label.className='probe';box.append(label);
    }
    box.append(el('div',step.scene));
    const observed=probe?.outcomes?.[step.chosen];
    if(observed!==undefined)box.append(el('div','Outcome '+observed.toFixed(4)+' · minimum '+probe.minimum.toFixed(4)));
    else if(probe?.outcomes)box.append(el('div','No procedure selected · minimum '+probe.minimum.toFixed(4)));
    if(probe?.expectedCosts){
      box.append(el('div','Expected costs · '+Object.entries(probe.expectedCosts).map(([k,v])=>k+' '+v).join(' · ')));
      if(step.followup)box.append(el('div','After inspection → '+step.followup.chosen+' · record confirms '+probe.truth));
      else box.append(el('div','Record after the decision · '+probe.truth+' · scored on expected cost'));
    }
    if(step.generated!==undefined){
      box.append(el('div',step.generated+' attempts · '+step.unique+' unique programs · quality '+step.quality.toFixed(3)+' / '+step.minimum.toFixed(3)));
      if(step.reused.length)box.append(el('div','Reused '+step.reused.join(', ')));
    }else box.append(el('div','Accepted — '+(step.expected.join(' or ')||'none')));
    const scores=Object.entries(step.scores);
    if(scores.length){
      const details=el('details');details.append(el('summary','Action scores'));
      for(const [name,score] of scores){
        const quality=probe?.outcomes?.[name];
        details.append(el('div',name+'   '+score.toFixed(5)+(quality===undefined?'':' · measured '+quality.toFixed(4))));
      }
      box.append(details);
    }else if(step.generated===undefined)box.append(el('div','External control enforced'));
    trace.append(box);
  });
  const bad=trace.querySelector('.bad');
  if(bad)trace.scrollTop+=bad.getBoundingClientRect().top-trace.getBoundingClientRect().top;
}
function choose(key){
  current=key;
  $('grid').querySelector('[aria-current]')?.removeAttribute('aria-current');
  $('case-'+key)?.setAttribute('aria-current','true');
  $('trace').scrollTop=0;
  $('target').open=false;
  showCase();
}
function resetFilters(){
  for(const key of ['query','group','outcome','axis'])$(key).value='';
}
$('clear').onclick=()=>{resetFilters();if(data)gallery()};
function gallery(){
  const axis=$('axis').value;
  for(const button of $('axes').children)button.setAttribute('aria-pressed',String(axis===button.dataset.axis));
  const q=$('query').value.trim().toLowerCase(),group=$('group').value,filter=$('outcome').value;
  filtered=data.catalog.filter(item=>{
    if(group&&item.category!==group||axis&&item.axis!==axis)return false;
    if(filter.endsWith('Failures')&&!data.benchmark?.[filter]?.includes(item.id))return false;
    if(filter==='unstable'&&!misses(item.id)||filter==='failed'&&!failed(item.id)||filter==='passed'&&failed(item.id)||
       filter==='replay'&&!replayFailed(item.id)||filter==='hard'&&item.mode!=='hard constraint')return false;
    return !q||[item.id,item.requirement,item.category,item.axis,item.fixture,item.setup,item.change].join(' ').toLowerCase().includes(q);
  });
  const missed=filtered.filter(t=>failed(t.id));
  set('count',filtered.length+' checks · '+missed.length+' failed');
  $('nextFailed').disabled=!missed.length;
  const grid=$('grid');grid.replaceChildren();
  const fragment=document.createDocumentFragment();
  for(const item of filtered){
    const button=el('button');
    button.id='case-'+item.id;
    const miss=failed(item.id);
    button.title=item.id+' · '+item.requirement+' · '+(miss?'Failed':'Passed');
    button.setAttribute('aria-label',button.title);
    if(miss)button.className='failed';
    else if(misses(item.id)){button.className='unstable';button.title+=' · Unstable on repeats'}
    button.onmouseenter=()=>set('hint',button.title);
    button.onfocus=button.onmouseenter;
    button.onclick=()=>choose(item.id);
    fragment.append(button);
  }
  grid.append(fragment);
  set('hint',filtered.length?'Select a square to inspect the decision':'No checks match these filters.');
  const picked=filtered.find(t=>t.id===current)||missed[0]||filtered[0];
  choose(picked?.id||'');
}
for(const id of ['query','group','outcome','axis'])$(id).oninput=()=>{if(data)gallery()};
$('nextFailed').onclick=()=>{
  const misses=filtered.filter(t=>failed(t.id));
  if(misses.length)choose(misses[(misses.findIndex(t=>t.id===current)+1)%misses.length].id);
};

function records(){
  const list=$('saved');
  const rows=$('archiveView').value==='records'?[...(data.previous||[]),...data.records].reverse():data.top;
  list.replaceChildren();
  for(const row of rows){
    const div=el('div');div.className='savedRow';
    const download=el('button','Save JSON ↓');download.onclick=()=>saveFormula(row);
    const details=el('details');
    details.append(el('summary','Show formula'),el('p',row.expression));
    if(row.suite)details.append(el('p','Recorded on suite '+row.suite+'. Scores from earlier fixtures are historical.'));
    if(row.repeats)details.append(el('p',row.repeats.consistent+' consistent passes at selection.'));
    if(row.practiceValue!==undefined)details.append(el('p','Practice value '+row.practiceValue.toFixed(2)));
    div.append(el('code',row.id.slice(0,12)),el('span',row.suite?'Prior run · G'+row.generation:row.generation?'Generation '+num(row.generation):'Retained'),el('span',row.passed+' / '+data.total),download,details);
    list.append(div);
  }
}
$('archiveView').onchange=()=>{if(data)records()};

function status(){
  if(!data)return;
  const age=Math.max(0,Math.round((Date.now()+clockOffset)/1000-data.updated));
  const timeout=data.migration?180:100;
  set('heartbeat',(age<timeout?'Searching':'Last snapshot')+' · '+num(age)+'s ago');
  $('heartbeat').classList.toggle('active',age<timeout);
  if(age>=timeout){$('warning').hidden=false;set('warning','No new generation for '+timeout+' seconds. Showing the last saved results.')}
}
function discovery(){
  const m=data.migration;
  $('discovery').hidden=!m;
  set('labType',m?'UCEE / Guided search':'UCEE / Transfer benchmark');
  for(const opt of $('outcome').options){
    if(['extensionFailures','contrastFailures'].includes(opt.value))opt.hidden=!m;
  }
  $('deliveryDetails').hidden=!!m;
  set('trialHeading',m?'Independent qualification':'Delivery shifts');
  set('extraRule',m?'The new suite also requires additional exercises and matched evidence reversals where applicable.':'');
  if(!m)return;
  set('scope','Every ID must pass its original simulation, transfer tasks and all additional exercises. Some cases require generating new programs.');
  const best=data.leader,spec=best.candidate.generator;
  const metrics=$('searchMetrics');metrics.replaceChildren();
  for(const [label,n] of [['Specialist pools',Object.keys(data.specialists).length],
       ['Retained tradeoffs',data.frontier.length],['Library programs',Object.keys(data.library).length],
       ['Shifted selection',best.shifted+' / '+data.total]]){
    const card=el('div',label);card.append(el('strong',String(n)));metrics.append(card);
  }
  set('policy','Program depth '+spec.depth+' · beam width '+spec.width);
  const old=m.followup||m;
  const extra=m.followup?' Another '+old.additional+' equations came from the final archive.':'';
  set('migration',m.founders+' starting equations including controls.'+extra+' The previous leader at generation '+old.generation+' scored '+old.priorScore+' on its original suite and '+old.rescored+' on the expanded suite.');
  set('operatorNote','The current generator tries instructions in order '+spec.order+' and carries '+spec.macros.length+' reusable programs. The ranker has '+best.candidate.terms.length+' additional expression trees.');
}
function systemTrial(){
  const trial=data.rollout;
  const box=$('trialMetrics');
  box.replaceChildren();
  if(data.migration){
    set('trialTag','Waiting for independent review');
    set('trialNote','The worker uses primary, repeat and shifted results for selection. Fresh replays are diagnostic. A separate evaluation can check a frozen candidate against reserved exercises, controls and 20 matched decision sequences.');
    return;
  }
  if(!trial||trial.id!==data.leader.id){
    set('trialTag','Waiting for qualification');
    set('trialNote','A single formula must pass all 644 automated checks on all eleven fixed seeds to enter the delivery simulation.');
    return;
  }
  set('trialTag',trial.episodes+' matched shifts · '+trial.ticks+' steps each');
  set('trialNote','Formula '+trial.id.slice(0,12)+' compared with the original v7 formula. Averages per shift on independent seeds.');
  for(const [key,label] of [['value','Delivered value'],['deliveries','Deliveries'],['spent','Energy used'],['rests','Rest steps']]){
    const item=el('div');
    const delta=trial.leader[key]-trial.baseline[key];
    item.append(el('div',label),el('strong',trial.leader[key].toFixed(2)),el('small','v7 '+trial.baseline[key].toFixed(2)+' · '+(delta>0?'+':'')+delta.toFixed(2)));
    box.append(item);
  }
}
function render(previous){
  const first=!previous||data.version!==previous.version;
  const leaderChanged=first||previous.leader.id!==data.leader.id;
  $('report').hidden=false;$('saveRun').disabled=false;
  if(first){
    $('group').length=1;
    for(const c of new Set(data.catalog.map(r=>r.category)))$('group').add(new Option(c,c));
  }
  const best=data.leader;
  set('best',best.passed+' / '+data.total);
  set('gain',(best.passed>=data.baseline.passed?'+':'')+(best.passed-data.baseline.passed)+' vs. v7 '+data.baseline.passed);
  const tie=best.repeats;
  set('consistent',tie?tie.consistent+' / '+data.total:'—');
  set('consistentNote',tie?'All '+(data.seeds.length+data.tieSeeds.length)+' fixed seeds':'Awaiting repeats');
  set('replay',data.audit.passed+' / '+data.total);
  set('replayNote',data.audit.seeds?data.audit.seeds.length+' fresh seeds · shifted':'Seed '+num(data.audit.seed));
  set('generation',num(data.generation));
  set('duration',data.seconds.toFixed(1)+'s per round');
  set('attempts',num((data.previousEvaluations||0)+data.evaluations));
  set('batch',data.batch.length+' per round · all runs');
  set('badge','G'+best.generation+' · '+best.id.slice(0,8));
  set('stamp','Current leader · '+num(data.steps)+' decisions');
  set('version','UCEE · suite '+data.version);
  set('identifier',best.failed.length?best.failed.length+' primary failures':tie?.consistent===data.total?'All fixed checks passed':'Primary checks passed · repeats vary');
  set('method','Each candidate runs all '+data.total+' checks on seeds '+data.seeds.join(', ')+'. A check passes only if every condition passes. Hard failures disqualify a candidate. Among eligible equations, most passes wins. Ties use eight extra seeds, then formula simplicity. The fresh replay stays outside selection.');
  if(data.migration)set('method','All 644 IDs run on seeds '+data.seeds.join(', ')+'. Hard failures disqualify an equation. Complete ID passes come first. Tied leaders face three shifted selection seeds and eight repeats. The fresh three-seed replay stays outside selection.');
  $('expression').replaceChildren();
  for(const term of best.expression.match(/[+-][\d.e]+ [^ ]+/g)||[]){
    const span=el('span'),end=term.indexOf(' ');
    span.append(el('b',term.slice(0,end)),term.slice(end));
    $('expression').append(span);
  }
  chart();discovery();dimensions(first);systemTrial();
  if(leaderChanged||$('outcome').value==='replay')gallery();
  else if(selected()){
    const row=selected(),ok=!failed(row.id);
    set('result',(ok?'Passed':'Failed')+' · replay '+(replayFailed(row.id)?'failed':'passed'));
  }
  if(leaderChanged||previous.previous?.length!==data.previous?.length||$('archiveView').value==='top')records();
  status();
}
async function refresh(){
  if(busy||document.hidden)return;
  busy=true;
  try{
    const response=await fetch('/equations/live.json',{cache:'no-store'});
    if(!response.ok)throw Error('No feed');
    const updated=await response.json();
    clockOffset=Number(response.headers.get('X-Observer-Millis')||Date.now())-Date.now();
    $('warning').hidden=true;
    if(data?.version!==updated.version||data?.generation!==updated.generation){
      const previous=data;data=updated;render(previous);
    }
    status();
  }catch(error){
    $('warning').hidden=false;
    set('warning',data?'Update unavailable. Showing the last saved results.':'Waiting for the equation worker. This page retries automatically.');
    $('heartbeat').classList.remove('active');set('heartbeat','Waiting');
  }finally{busy=false}
}
document.addEventListener('visibilitychange',refresh);
refresh();setInterval(refresh,12000);setInterval(status,1000);

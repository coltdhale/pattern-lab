'use strict';
const farmView=location.pathname.endsWith('/farm/');
const pausedView=location.pathname.startsWith('/paused/');
const viewRoot=pausedView?'/paused':'';
const $ = id => document.getElementById(id);
const set = (id, text) => {$(id).textContent = text};
const make = (tag, text='') => {const el=document.createElement(tag); el.textContent=text; return el};
const num = n => Number(n).toLocaleString('en-US');
const time = n => new Date(1000*n).toISOString().slice(11,19);
const date = n => new Date(1000*n).toISOString().slice(0,10);
const seconds = n => n == null ? '—' : n.toFixed(2)+' s';
const signed = n => (n>0?'+':'')+num(n);
const width = n => Math.max(0,n);
const activities = {
  Library:'KEV receives a passage as ordinary text. Reading has no answer key.',
  Playground:'KEV picks the next action. An unfamiliar outcome earns more curiosity credit.',
  Chat:'A nearby resident asks about its belongings. KEV can answer or stay silent.',
  Room: 'Seven spaces, up to 16 moves. KEV sees the goal once and chooses left, right, wait or touch.',
  Timing: 'Two identical pulses. KEV has to learn which color earns a reward for the observed delay.',
  Lesson: 'KEV hears a fact, tries a question and then sees the expected answer.',
  Review: 'KEV revisits past experience and proposes connections to try on later decisions.'
};
const meanings = {
  Prototype:'A recurring sensory example',
  Pattern:'Two features detected together',
  Chunk:'Two text fragments joined in order',
  Sequence:'One firing followed by another after a delay',
  Rule:'A text or symbol rule with more hits than misses',
  'Byte model':'A combination used in predicting a bit of text',
  Pathway:'A retained pair of activations',
  Specialist:'A saved predictor for a recurring combination of firings. Includes candidates and unplugged definitions.',
  Skill:'An action or action chain with more successes than failures'
};
const colors = {'Prototype':'#6fe6cf','Pattern':'#40b6fe','Chunk':'#b5a0fd','Sequence':'#e882b2',
  'Rule':'#ffee9d','Byte model':'#70a1fb','Pathway':'#56e395','Skill':'#d2a4f3','Specialist':'#ffac69','Input':'#688098'};
const labels = {'Prototype':'Prototypes','Pattern':'Patterns','Chunk':'Text chunks','Sequence':'Sequences',
  'Rule':'Rules','Byte model':'Byte models','Pathway':'Pathways','Skill':'Skills','Specialist':'Specialists','Input':'Inputs'};
let data, graph, held=false, updated, revision, offline=false;
let picked=null, hovered=null, active=new Set(), zoom=1, pan=[0,0], points=[], byId=new Map(), edges=[];
const canvas=$('graph');
const filter=$('filter');
for (const [key,label] of Object.entries(labels)) if (key!=='Input') filter.append(new Option(label,key));
function status(s, ok=false) {
  set('status',s);$('status').classList.toggle('ok',ok);
}
function notice(message) {
  $('alert').hidden=!message;set('alert',message);
}
function duration(t){
  const v=Math.max(0,Math.floor(t));
  return (v>=86400?Math.floor(v/86400)+'d ':'')+[Math.floor(v/3600)%24,Math.floor(v/60)%60,v%60].map(n=>String(n).padStart(2,'0')).join(':');
}
function clock(){
  if(!data||data.status==='locked') return;
  const dt=(performance.now()-updated)/1000;
  const stale=dt>16 || offline;
  const now=held||data.status!=='running'||stale?0:dt;
  set('awake',duration(data.active+now));
  set('clock',date(data.updated+now)+' · '+time(data.updated+now)+' UTC');
  if(held){status('Held');return}
  if(data.status!=='running'){status('Stopped');notice('The resident is stopped. Showing the last saved view.');return}
  if(stale){status('Stale');notice('No recent heartbeat. This is the last known state.');return}
  status('Live',true);notice('');
}
function score(name){
  const s=data.scores[name];
  set('last'+name,s?.recent.length?(100*s.recent.reduce((a,b)=>a+b,0)/s.recent.length).toFixed(1)+'%':'—');
  set('rate'+name,s?num(s.wins)+' / '+num(s.trials)+' · '+(100*s.wins/s.trials).toFixed(1)+'%':'—');
}
function explainSize(){
  const n=data?.network;
  if(!n)return;
  set('countSummary',num(n.total)+' definitions, one colored dot each in All families. Gray squares are additional inputs. Lines show '+num(n.edges)+' recorded dependencies.');
  if(n.capacity)set('reserve','Current space for active definitions · '+Object.entries(n.capacity).map(([k,v])=>labels[k]+' '+num(n.counts[k]||0)+' / '+num(v)).join(' · ')+'. Reuse earns more space when memory permits.');
  const box=$('breakdown');box.replaceChildren();
  for(const [kind,meaning] of Object.entries(meanings)){
    const row=make('div'), title=make('b',labels[kind]);
    title.style.color=colors[kind];
    row.append(title,make('span',meaning),make('b',num(n.counts[kind]||0)));
    box.append(row);
  }
}
function direction(world){
  const controller=world.controller;
  $('direction').hidden=!controller;
  if(!controller)return;
  set('variant',['delayed','delayed-relational'].includes(data.variant)?'Delayed outcomes':data.variant==='adaptive'?'Adaptive formulas':data.variant==='elapsed'?'Context and elapsed time':'Context only');
  set('clue',num(controller.contexts)+' saved contexts · Latest prediction cue • '+(world.forecast?.clue||'no prior example'));
  const banks=$('banks');
  banks.replaceChildren();
  $('formulaNote').hidden=['context','elapsed'].includes(data.variant);
  const later=controller.delayed;
  if(later)set('formulaNote',num(later.open)+' open plots · '+num(later.settled||0)+' harvests assessed · '+
    num(later.voting)+' of '+num(later.cues)+' cues currently influence delayed predictions.');
  for(const [scope,bank] of Object.entries(controller.scopes)){
    const box=make('div');
    const [goal]=JSON.parse(scope);
    box.append(make('h3',goal||'Free exploration'));
    box.append(make('p',num(bank.created||0)+' created · '+num(bank.retired||0)+' retired · '+num(bank.retained)+' retained'));
    box.append(make('p',num(bank.voting_formulas)+' formulas voting · '+num(bank.reranked||0)+' ranking changes including learned weights'));
    const best=bank.leading_formula;
    if(best){
      box.append(make('code',best.expression));
      box.append(make('p','Influence '+best.weight+' · slope '+signed(best.slope)));
    }else box.append(make('p','No composite has earned a vote yet.'));
    banks.append(box);
  }
}
function showFarm(world){
  const farm=world.farm;
  $('farm').hidden=!farm;
  if(!farm)return;
  set('weather',(farm.rain?'Rain':'Dry')+' · '+(world.light?'Day':'Night'));
  set('supplies',farm.seeds+' seeds · '+farm.water+' water · '+farm.food+' food');
  const beds=$('beds');beds.replaceChildren();
  for(const [site,plot] of Object.entries(farm.beds)){
    const card=make('div');
    const phase=!plot.planted?'Empty':plot.lost?'Wilted':['Seed','Sprout','Shoot','Flower','Ripe'][plot.growth];
    card.classList.toggle('here',Number(site)===world.tile);
    card.append(make('label','Tile '+(Number(site)+1)),make('strong',phase),make('span','Moisture '+plot.moisture+' / 6'));
    beds.append(card);
  }
  const last=farm.last;
  set('harvest',num(farm.harvests-farm.failures)+' successful harvests in '+num(farm.harvests)+' attempts'+
     (last?' · Last crop was '+last.stage+' after '+num(last.age)+' choices'+(last.away?' with time away.':'.'):' · No crops collected yet.'));
}
function study(world,network){
  const physical=world.body;
  $('bodyPanel').hidden=!physical;
  if(physical){
    set('bodyMode','Evaluator · '+(physical.mode||(physical.restricted?'restricted':'control')));
    set('bodyEnergy',(100*physical.energy).toFixed(1)+'% energy');
    set('bodyDigestion','Material being absorbed · '+physical.digestive.toFixed(2));
    const work=physical.effort;
    set('bodyAction',work?work.action+' · '+work.item+' · '+Math.round(100*work.progress)+'% complete':world.detail||'Waiting for an action');
  }
  showFarm(world);
  direction(world);
  const desk=world.library;
  const catalog=desk?.catalog||{};
  const book=catalog[desk?.current];
  const titles=Object.values(catalog);
  const distinct=Object.values(desk?.seen||{}).reduce((sum,marks)=>sum+marks.length,0);
  set('readCount',num(distinct)+' distinct · '+num((desk?.reads||0)-distinct)+' revisits');
  const request=world.request||world.last_request;
  $('request').hidden=!request;
  if(request)set('request',request.name+' asked for the '+request.item+' · '+
    (world.request?num(request.due-world.steps)+' choices left':request.success?'delivered':'missed'));
  set('book',book?book.title+' · '+num(desk.page)+' / '+num(book.pages):titles.length?'No book opened yet':'No books installed');
  set('excerpt',book?desk.excerpt:'KEV can choose a book anywhere in the Library.');
  set('shelf',titles.length?num(titles.length)+' books · '+num(titles.reduce((sum,t)=>sum+t.pages,0))+
      ' passages · Project Gutenberg'+(book?' #'+book.id:''):'');
  const f=world.forecast;
  const count=world.forecasts||0;
  set('accuracy',count?num(world.hits)+' / '+num(count)+' predicted':'No repeats yet');
  const effect=value=>value?.join(' · ')||'no change';
  set('guess',!f?'Waiting for an action':world.action+' · '+(f.correct===null?'first try here':f.correct?'prediction matched':'prediction missed'));
  set('compared',!f?'':(f.correct===null?'':'Expected '+effect(f.expected)+'. ')+
      'Observed '+effect(world.effect)+(world.controller?'. Estimated progress ':'. Learning progress bonus ')+f.progress.toFixed(3)+'.');
  set('evidence',network.evaluated==null?'':num(network.evaluated)+' of '+num(network.counts.Pathway||0)+
      ' retained pathways have been scored. Scores can be positive or negative.');
}
function showSpecialists(summary, event){
  $('specialists').hidden=!summary;
  if(!summary)return;
  const active=summary.mode==='active';
  set('specialistMode',active?'Active · eligible to vote':'Shadow · forecasts only');
  set('specialistTotals',[
    num(summary.total)+' saved',num(summary.evaluated)+' evaluated',
    num(summary.breakthroughs)+' showed an advantage',num(summary.imported)+' imported',
    num(summary.nested)+' use other specialists','Depth '+num(summary.depth),
    num(summary.waiting)+' pending review'
  ].join(' · '));
  const box=$('specialistForecasts');
  box.replaceChildren();
  const names={immediate:'Immediate outcome',completion:'Task completion',continuation:'Next text',inquiry:'Usefulness of the answer'};
  for(const [head,record] of Object.entries(summary.outcomes)){
    const row=make('div');
    row.className=record.gain>0?'better':record.gain<0?'worse':'';
    row.append(make('label',names[head]||head),
      make('b',record.baseline.toFixed(4)+' → '+record.combined.toFixed(4)),
      make('small',num(record.rated)+' forecasts · '+num(record.worse)+' worsened'));
    box.append(row);
  }
  const notes=[];
  for(const [head,f] of Object.entries(event?.mixture||{})){
    if(!f.votes.length)continue;
    notes.push(names[head]+' · '+f.votes.map(([id,weight])=>
      'S'+id+(weight?' '+(100*weight).toFixed(1)+'%':' observing')).join(', '));
  }
  if(event?.discovered_specialist)notes.push('Discovered S'+event.discovered_specialist.id);
  set('specialistNow',notes.join('   /   ')||'No specialists matched the latest choice.');
  set('specialistNote','Mean squared error before and after blending on the same outcomes. Lower is better. Percentages show forecast influence'+(active?'.':' in shadow mode only.'));
  const view=event?.reasoning;
  $('hypotheses').hidden=!view;
  if(!view)return;
  const pct=x=>(100*x).toFixed(1)+'%';
  const bar=$('beliefBar'),keys=$('beliefKeys');
  bar.replaceChildren();keys.replaceChildren();
  set('situationTotal',num(summary.situations)+' recorded · entropy '+view.entropy.toFixed(2));
  const leaders=view.leaders.filter(([id])=>id!=='0');
  const other=Math.max(0,1-view.unknown-leaders.reduce((s,[id,p])=>s+p,0));
  if(other>.0001)leaders.push(['other',other]);
  leaders.push(['0',view.unknown]);
  const palette=['#77d8c0','#89bcff','#ce9cfd','#e8a1bf','#889ab4'];
  leaders.forEach(([id,p],i)=>{
    const name=id==='0'?'Unfamiliar':id==='other'?'Others':'Situation '+id;
    const color=id==='0'?'#f2ba74':palette[i%palette.length];
    const mark=make('span'),key=make('span',name+' '+pct(p));
    mark.style.width=pct(p);mark.style.background=color;key.style.color=color;
    bar.append(mark);keys.append(key);
  });
  set('inquiry',view.expected==null?'Listening for the next observation.':
    'Forecast spread '+view.disagreement.toFixed(3)+' · Estimated value of a free answer '+view.information.toFixed(3)+
    ' · Chance of revising the choice '+pct(view.change)+
    ' · Return estimate '+view.alternative.toFixed(3)+' → '+view.expected.toFixed(3)+
    (view.changed==null?'':view.changed?' · Last answer changed the predicted choice.':' · Last answer preserved the predicted choice.'));
  const planning=summary.planning;
  set('effort','Planning horizon '+num(view.horizon)+' · Work allocation · '+
    Object.entries(view.budget).map(([name,units])=>name+' '+num(units)).join(' · ')+
    (planning?.scored?' · '+num(planning.scored)+' settled plans · Mean squared error reduction '+
     planning.improvement.toFixed(4):'')+
    (view.associations!=null?' · '+num(view.associations)+' recalled associations':''));
  const table=$('calibration');
  table.replaceChildren();
  for(const [head,bins] of Object.entries(summary.calibration||{})){
    table.append(make('label',names[head]||head));
    for(const record of bins){
      table.append(make('div',pct(record.predicted)+' predicted · '+pct(record.observed)+' observed · '+
        num(record.trials)+' forecasts'));
    }
  }
  if(!table.children.length)table.append(make('small','Waiting for outcomes.'));
}
function update(){
  const d=data,n=d.network,c=d.count;
  showSpecialists(d.specialists,d.recent.at(-1));
  const p=d.promotion||d.discovery;
  $('planner').hidden=!p;
  $('milestones').hidden=!d.discovery;
  if(d.discovery){
    set('plannerMode',farmView?'Fresh start · Farm':'Fresh start · Main');
    set('plannerHistory','Started with '+num(p.initial_definitions)+' learned definitions and '+num(p.initial_decisions)+' decisions. Milestones show playground steps.');
    set('plannerUse',num(p.explored)+' of '+num(p.opportunities)+' exploration suggestions matched KEV’s choice · '+
      num(p.agreements)+' of '+num(p.forecasts)+' completion forecasts matched.');
    const outcomes=d.scores.Delivery;
    set('plannerDeliveries',outcomes?'Deliveries completed '+num(outcomes.wins)+' / '+num(outcomes.trials):'No delivery requests settled yet.');
    for(const [id,key] of [['Recall','recall'],['Delivery','success'],['Forecast','forecast'],['Contrast','contrast']]){
      set('first'+id,p.first[key]?'#'+num(p.first[key]):'—');
    }
  }else if(p){
    set('plannerMode',d.variant==='delayed-relational'?'Recall + delayed outcomes':'Recall + planning');
    set('plannerHistory',num(p.observations)+' past observations indexed at decision '+num(p.decisions)+'.');
    set('plannerUse',num(p.forecasts)+' action forecasts since the update · '+num(p.agreements)+' matched KEV’s choice.');
    const score=d.scores.Delivery;
    const trials=(score?.trials||0)-p.endings;
    const wins=(score?.wins||0)-p.wins;
    set('plannerDeliveries','Deliveries before update '+num(p.wins)+' / '+num(p.endings)+' · Since update '+
      (trials?num(wins)+' / '+num(trials):'no completed requests yet'));
  }
  set('size',num(n.total));set('net',signed(n.total-d.baseline)+' since start');
  set('edges',num(n.edges));set('depth','Max depth '+num(n.depth));
  set('decisions',num(c.decisions));set('since',num(d.events)+' in residence');
  set('storage',(c.bytes/1048576).toFixed(1)+' MiB');
  const dbSpace=d.limits?Math.floor((d.limits.database-c.bytes)/1048576)+' MiB free · ':'';
  set('saved',dbSpace+(d.saved?'Saved '+time(d.saved)+' UTC':'First cycle in progress'));
  set('born','Since '+date(d.born));set('updated','Last signal '+time(d.updated)+' UTC');
  for(const k of ['Room','Timing','Lesson','Chat','Delivery'])score(k);
  set('inventory',num(c.associations)+' association records · '+num(c.candidates)+' unconfirmed rules · '+num(c.archived)+' archived pathways');
  const t=d.timing;
  set('gap',seconds(t?.interval));set('expect',seconds(t?.expected));
  set('pulse',t?.interval===null?'Awaiting pulse':t?(t.success?'Matched':'Missed'):'—');
  set('timedetail',t?.choice?'Last pair · KEV chose '+t.choice+'. Expected '+t.answer+'.':'Same signal twice. Only the delay changes.');
  const event=d.recent.at(-1);
  if(d.playground){playView.show(d.playground);study(d.playground,n)}
  $('world').hidden=event?.topic!=='Room';
  if(d.room && !$('world').hidden) room(d.room);
  if($('countHelp').open)explainSize();
  if(event){
    for(const topic in activities){
      $('stage'+topic).classList.toggle('current',topic===event.topic);
    }
    set('task',event.goal==='delivery'?'KEV chose a request. A correct delivery earns credit for the actions leading up to it.':activities[event.topic]);
    active=new Set(event.active);
    if(event.skill)active.add('skill/'+event.skill);
    if(event.rule)active.add('roles/sequence/'+event.rule);
    explain(event);
  }
  renderLog();chart();clock();agentView.refresh();
}
function room(state){
  set('episode','Episode '+num(state.round));
  const live=data.recent.at(-1)?.topic==='Room';
  set('goal',(live?'Touch the ':'Last goal · ')+state.goal);
  const pos=state.path.at(-1);
  const tiles=$('tiles');tiles.replaceChildren();
  for(let i=0;i<state.width;i++){
    const tile=make('span');
    if(state.path.includes(i))tile.className='visited';
    if(pos===i)tile.classList.add('pos');
    tiles.append(tile);
  }
  const marks=$('marks');marks.replaceChildren();
  for (const [i,name] of [[0,state.left],[state.width-1,state.right]]){
    const m=make('div');m.className='mark '+name;
    m.style.left=(100*(i+.5)/state.width)+'%';m.title=name;
    if(i===pos){m.style.bottom='90px';m.style.width='5%'}
    for(const v of name==='corner'?'100100111':'010111010'){
      const s=make('span'); if(v==='1')s.className='lit';m.append(s);
    }
    marks.append(m);
  }
  $('robot').hidden=false;
  $('robot').style.left=(100*(pos+.5)/state.width)+'%';
  $('scene').setAttribute('aria-label','KEV is at position '+(pos+1)+'. '+state.left+' on left, '+state.right+' on right.');
  set('step','Step '+state.steps+'/'+state.limit+' · '+state.action);
  set('roomResult',state.success===null?'Position '+(pos+1):state.success?'Goal reached':'Missed goal');
  $('roomResult').style.color=state.success===null?'':state.success?'var(--mint)':'var(--gold)';
}
const output=e=>e.action.startsWith('say/')?e.action.slice(4):e.action;
function explain(e){
  set('phase',e.topic);
  const box=$('recalled');
  box.hidden=!e.recall?.length && !e.route?.first && !e.opportunity;
  box.replaceChildren();
  if(e.opportunity){
    const t=e.opportunity;
    box.append(make('label','Exploration suggestion'));
    box.append(make('p',t.first+' · '+(t.followed?'matched choice':'different choice')+
      ' · '+num(t.hops)+' steps toward a previous option · '+t.option+' ('+num(t.trials)+' past tries there)'));
  }
  if(e.route?.first){
    const r=e.route;
    box.append(make('label',r.masked?'Withheld proposal':'Suggested next action'));
    box.append(make('p',r.first+' · '+(r.followed?'matched choice':'different choice')+
      ' · evidence #'+r.evidence+(r.age!=null?' · '+duration(r.age)+' earlier':'')));
    if(r.contrast?.length)box.append(make('p','Matched against earlier misses · '+r.contrast.map(i=>'#'+i).join(', ')));
    if(r.estimate!=null)box.append(make('p','Completion estimate '+r.prior.toFixed(2)+' → '+
      r.estimate.toFixed(2)+' · '+num(r.support)+' outcomes · '+(r.masked?'hidden from planner':'available to planner')));
  }
  if(e.recall?.length){
    box.append(make('label','Earlier observations'));
    for(const memory of e.recall){
      const age=e.timing?.active-memory.stamp;
      box.append(make('p','#'+memory.id+' · '+memory.stream+(Number.isFinite(age)?' · '+duration(age)+' ago':'')+
        ' · '+memory.symbols.join(' · ')));
    }
  }
  set('input',e.input);set('choice',e.topic==='Review'?'Reviewing memories':output(e));
  const why={'no_candidate':'No learned reply was available.',ambiguous:'Two possible replies were too close to call.',
    below_threshold:'The best reply had too little support.',cooldown:'A repeat reply was suppressed.'};
  const rationale={'sequence_rule':'Built from learned rule '+e.rule+'.','live_pathway':'A learned pathway suggested this continuation.',
    'observed_text_transition':'This reply followed the same prompt before.','visual_association':'Visual association.'};
  const notes=[];
  if(e.reason==='acted'){
    const ranked=Object.entries(e.votes).sort((a,b)=>b[1]-a[1]);
    if(ranked.length===1) notes.push('Only one available action.');
    else if(ranked[0][1]===ranked[1][1]) notes.push('Top planner scores tied.');
    else notes.push(ranked[0][0]===e.action?'Highest planner score.':'Explored a different option.');
  } else if(why[e.reason]) notes.push(why[e.reason]);
  else if(rationale[e.strategy]) notes.push(rationale[e.strategy]);
  if(e.detail) notes.push(e.detail+'.');
  if(e.topic==='Playground')notes.push(e.encounters===1?'New effect.':e.encounters?'Effect seen '+num(e.encounters)+' times.':'No change.');
  if(e.topic==='Review')notes.push('Future experience will test these connections.');
  set('why',notes.join(' '));
  const chips=$('votes');chips.replaceChildren();
  for(const [k,v] of Object.entries(e.votes||{})){
    const s=make('span',k+' '+v.toFixed(2));
    if(k===e.action)s.style.color='var(--mint)';chips.append(s);
  }
  if(e.score!=null)chips.append(make('span','support '+e.score.toFixed(2)));
  if(e.reward!=null)chips.append(make('span',(e.topic==='Playground'&&!e.goal?'curiosity ':'reward ')+signed(e.reward)));
}
function renderLog(){
  if(!data?.recent)return;
  const log=$('rows');log.replaceChildren();
  const topic=$('topic').value;
  for(const e of [...data.recent].reverse()){
    if(topic && topic!==e.topic)continue;
    const row=make('div');row.className='entry';
    for(const text of [time(e.at),e.topic,e.input,output(e),e.detail||e.strategy.replaceAll('_',' ')]){
      row.append(make('span',text));
    }
    log.append(row);
  }
  if(!log.children.length)log.append(make('div','No matching activity in the last 36 events.'));
}
function ctx(el){
  const w=el.clientWidth,h=el.clientHeight,scale=Math.min(devicePixelRatio||1,2);
  if(el.width!==Math.round(w*scale)||el.height!==Math.round(h*scale)){
    el.width=Math.round(w*scale);el.height=Math.round(h*scale);
  }
  const c=el.getContext('2d');c.setTransform(scale,0,0,scale,0,0);c.clearRect(0,0,w,h);
  return [c,w,h];
}
function chart(){
  if(!data?.history?.length)return;
  const [c,w,h]=ctx($('plot')),rows=data.history;
  const metric=$('measure').selectedIndex+1;
  const values=rows.map(r=>r[metric]);
  let lo=Math.min(...values),hi=Math.max(...values);
  const delta=hi-lo||2;
  lo=Math.max(0,Math.floor(lo-.12*delta));hi=Math.ceil(hi+.12*delta);
  c.font='11px monospace';c.textBaseline='middle';c.fillStyle='#8da0b8';
  const y=v=>14+(hi-v)/(hi-lo)*(h-30);
  for(let i=0;i<=3;i++){
    const v=Math.round(lo+(hi-lo)*i/3);
    c.fillText(num(v),0,y(v));c.strokeStyle='#243243';c.beginPath();c.moveTo(53,y(v));c.lineTo(w,y(v));c.stroke();
  }
  const t0=rows[0][0],t1=rows.at(-1)[0],x=r=>55+(w-61)*(r[0]-t0)/Math.max(1,t1-t0);
  c.beginPath();rows.forEach(r=>c.lineTo(x(r),y(r[metric])));
  c.lineWidth=2;c.strokeStyle='#5ee6c2';c.stroke();c.lineWidth=1;
  c.lineTo(x(rows.at(-1)),h);c.lineTo(55,h);
  const wash=c.createLinearGradient(0,10,0,h);
  wash.addColorStop(0,'#50dab13b');wash.addColorStop(1,'#50dab101');c.fillStyle=wash;c.fill();
  c.fillStyle='#68eac4';c.beginPath();c.arc(x(rows.at(-1)),y(values.at(-1)),3.5,0,Math.PI*2);c.fill();
  set('range',date(t0)===date(t1)?time(t0)+' – '+time(t1)+' UTC':date(t0)+' – '+date(t1));set('change',signed(values.at(-1)-values[0])+' total');
}
const layout={
 'Prototype':[.295,.47,.126,.15], 'Pattern':[.46,.286,.14,.175],
 'Chunk':[.18,.32,.135,.19], 'Sequence':[.61,.495,.107,.175],
 'Rule':[.813,.615,.096,.15], 'Byte model':[.4,.695,.175,.155],
 'Pathway':[.781,.275,.116,.16], 'Skill':[.617,.747,.080,.098],
 'Specialist':[.32,.845,.128,.075], 'Input':[.60,.54,.31,.33]
};
const agentLayout={
  Prototype:[.18,.30,.095,.115], Pattern:[.37,.16,.094,.097],
  Chunk:[.62,.155,.105,.092], Sequence:[.802,.30,.094,.106],
  Rule:[.83,.60,.090,.102], 'Byte model':[.65,.775,.111,.088],
  Pathway:[.343,.775,.125,.091], Skill:[.157,.591,.082,.103],
  Specialist:[.5,.46,.20,.217], Input:[.5,.46,.35,.35]
};
function arrange(){
  if(!graph)return;
  const nodes=graph.nodes;
  const family=filter.value;
  const scheme=agentView.visible?agentLayout:layout;
  const keep=new Set(),include=id=>{
    if(keep.has(id)||!nodes[id])return;
    keep.add(id);nodes[id].parents.forEach(include);
  };
  const groups={};
  for(const [id,node] of Object.entries(nodes)){
    if(node.kind==='Input')continue;
    (groups[node.kind]??=[]).push(id);
  }
  for(const [kind,ids] of Object.entries(groups)){
    if(family && kind!==family)continue;
    ids.forEach(include);
  }
  if(picked)include(picked);
  points=[];edges=[];byId=new Map();
  const sizes={},steps={};
  for(const id of keep){const k=nodes[id].kind;sizes[k]=(sizes[k]||0)+1}
  for(const id of Object.keys(nodes)){
    if(!keep.has(id))continue;
    const node=nodes[id],k=node.kind;
    const primary=family===k;
    const [cx,cy,rw,rh]=primary?[.47,.449,.295,.315]:scheme[k];
    const i=steps[k]||0;steps[k]=i+1;
    const theta=i*2.3999632;
    // Let growing families occupy more space. Retired definitions leave the drawing.
    const spread=primary?1:Math.min(1.18, Math.pow(sizes[k]/128,.25));
    const radius=agentView.visible&&!family&&k==='Specialist'?
      Math.sqrt(.36+.64*(i+.5)/sizes[k]):spread*Math.sqrt((i+.6)/sizes[k]);
    const p={id,...node,children:[],x:cx+rw*radius*Math.cos(theta),y:cy+rh*radius*Math.sin(theta)};
    points.push(p);byId.set(id,p);
  }
  for(const p of points){
    for(const id of p.parents){
      const a=byId.get(id);
      if(a){a.children.push(p);edges.push([a,p])}
    }
  }
  // Position supporting inputs close to their actual dependents.
  const offsets={};
  for(const p of points){
    if(p.kind!=='Input'||!p.children.length)continue;
    const parent=p.children[0].kind;
    const i=offsets[parent]||0;offsets[parent]=i+1;
    const [x,y,rw,rh]=scheme[parent];
    const theta=2.4*i;
    p.x=Math.max(.04,Math.min(.96,x+(rw+.032)*Math.cos(theta)));
    p.y=Math.max(.12,Math.min(.84,y+(rh+.04)*Math.sin(theta)));
  }
  const count=points.filter(p=>p.kind!=='Input').length;
  set('scope',(family?num(count)+' of ':'')+num(graph.total)+' dots · '+num(points.length-count)+' input squares');
  $('key').replaceChildren();
  for (const [k,label] of Object.entries(labels)){
    if(!graph.counts[k])continue;
    const b=make('button',label+' '+num(graph.counts[k]));b.style.setProperty('--dot',colors[k]);
    b.onclick=()=>{filter.value=filter.value===k?'':k;focusFamily()};
    if(family&&family!==k)b.style.opacity='.6';
    $('key').append(b);
  }
  inspect();
}
function inspect(){
  agentView.details();
  const p=byId.get(picked);
  $('clear').hidden=!p;
  $('parents').replaceChildren();
  if(!p){
    picked=null;
    set('nodeTitle','Select a node');
    set('nodeInfo','Each colored dot counts once. Gray squares are supporting inputs. Bright outlines mark recent activity. Tap to inspect or drag to pan.');
    return;
  }
  set('nodeTitle',p.kind+' · '+p.label);
  set('nodeInfo',p.detail+'  ·  '+p.children.length+' visible dependents');
  for(const key of p.parents){
    const b=make('button','← '+byId.get(key).label);
    b.onclick=()=>{picked=key;inspect()};$('parents').append(b);
  }
}
let lastPaint=0;
function draw(t){
  requestAnimationFrame(draw);
  if(t-lastPaint<48||!graph||document.hidden)return;
  lastPaint=t;
  const [c,w,h]=ctx(canvas);
  const cursor=hovered||picked;
  const narrow=w<540;
  const radius=(narrow?1.9:2.42)*Math.sqrt(zoom)*Math.min(1, Math.sqrt(1500/points.length));
  const plotHeight=h-$('key').offsetHeight;
  const plotWidth=w-(narrow?24:0);
  const agents=agentView.visible, hub=agents&&!filter.value;
  const hx=plotWidth*.5+pan[0],hy=plotHeight*.54+pan[1];
  const moving=!held&&!offline&&data?.status==='running'&&performance.now()-updated<16000&&
    !matchMedia('(prefers-reduced-motion: reduce)').matches;
  const phase=moving?Math.min(1,Math.max(0,(t-agentView.arrival)/1450)):1;
  const activeRoutes=agentView.paths;
  const traced=agents?agentView.highlights:new Set();
  for(const p of points){
    p.screenX=plotWidth*(.5+(p.x-.5)*zoom)+pan[0];
    p.screenY=plotHeight*(.54+(p.y-.46)*zoom)+pan[1];
    p.on=active.has(p.id);
    p.off=p.screenX<0||p.screenX>w||p.screenY<0||p.screenY>h;
  }
  for(const [a,b] of edges){
    const chosen=cursor&&(cursor===a.id||cursor===b.id);
    const highlighted=traced.has(a.id)&&traced.has(b.id);
    c.globalAlpha=chosen?.93:highlighted?.84:cursor?.045:a.on&&b.on?.75:a.on||b.on?.27:agents?.055:.115;
    c.lineWidth=chosen||highlighted?1.65:.7;
    c.strokeStyle=chosen?'#e1fffa':highlighted?agentView.peach:colors[b.kind];
    c.beginPath();c.moveTo(a.screenX,a.screenY);c.lineTo(b.screenX,b.screenY);c.stroke();
    if(agents&&activeRoutes.has(b.id)&&phase<.5){
      c.fillStyle=agentView.peach;c.globalAlpha=.96;
      c.beginPath();c.arc(a.screenX+(b.screenX-a.screenX)*phase*2,a.screenY+(b.screenY-a.screenY)*phase*2,2.5,0,7);c.fill();
    }
  }
  const pulse=moving?.45*Math.sin(t/330):0;
  if(hub){
    for(const [id,vote] of activeRoutes){
      const p=byId.get(id);if(!p)continue;
      const borrowed=vote.weight>0&&data.mixture_mode==='active';
      c.strokeStyle=borrowed?agentView.mint:agentView.blue;c.fillStyle=c.strokeStyle;
      c.lineWidth=borrowed?2.7:1.4;c.globalAlpha=.92;
      if(!borrowed)c.setLineDash([4,4]);
      c.beginPath();c.moveTo(p.screenX,p.screenY);c.lineTo(hx,hy);c.stroke();c.setLineDash([]);
      if(phase>=.5&&phase<1){
        const u=2*phase-1;
        c.beginPath();c.arc(p.screenX+(hx-p.screenX)*u,p.screenY+(hy-p.screenY)*u,3.5,0,7);c.fill();
      }
    }
    c.globalAlpha=1;
    const size=Math.min(plotHeight*.075,plotWidth*.079,31);
    c.fillStyle='#0d2929';c.strokeStyle=agentView.mint;c.lineWidth=1.8;
    c.beginPath();c.arc(hx,hy,size,0,7);c.fill();c.stroke();
    c.globalAlpha=.2;c.beginPath();c.arc(hx,hy,size+5+pulse*2,0,7);c.stroke();
    c.globalAlpha=1;c.fillStyle='#9ffce1';c.textAlign='center';c.textBaseline='middle';
    c.font='bold 13px system-ui';c.fillText('KEV',hx,hy);
  }
  for(const p of points){
    if(p.off)continue;
    const chosen=p.id===cursor;
    const linked=cursor&&(p.parents.includes(cursor)||p.children.some(q=>q.id===cursor));
    const vote=agents&&activeRoutes.get(p.id);
    const r=Math.max(vote?5:traced.has(p.id)?3:0,radius*(chosen?2:linked?1.55:p.on?1.55:p.kind==='Input'?.66:1));
    c.fillStyle=vote?(vote.weight>0&&data.mixture_mode==='active'?agentView.mint:agentView.blue):colors[p.kind];
    if(p.on||chosen){
      c.globalAlpha=chosen?.45:cursor?.04:.145;
      c.beginPath();c.arc(p.screenX,p.screenY,r*(2.45+pulse),0,Math.PI*2);c.fill();
    }
    c.globalAlpha=chosen||linked||vote||traced.has(p.id)?1:cursor?.26:p.on?1:.83;
    c.beginPath();
    if(p.kind==='Input')c.rect(p.screenX-r,p.screenY-r,2*r,2*r);
    else c.arc(p.screenX,p.screenY,r,0,Math.PI*2);
    c.fill();
    if(chosen||p.on){c.lineWidth=chosen?2:.7;c.strokeStyle='#eeffff';c.stroke()}
  }
  if(agents){
    c.font='bold 11px monospace';c.textBaseline='middle';c.textAlign='center';
    for(const id of new Set([picked,...activeRoutes.keys()])){
      const p=byId.get(id);if(!p||p.kind!=='Specialist'||p.off)continue;
      const text='S'+id.split('/')[1],size=c.measureText(text).width+10;
      const x=p.screenX+(p.screenX<hx?-1:1)*(size*.5+9),y=p.screenY;
      c.globalAlpha=.94;c.fillStyle='#07121e';c.fillRect(x-size/2,y-8,size,16);
      c.fillStyle=picked===id?agentView.peach:activeRoutes.get(id)?.weight?agentView.mint:agentView.blue;
      c.fillText(text,x,y);
    }
  }
  c.globalAlpha=1;
}
function nearest(e){
  const box=canvas.getBoundingClientRect();
  let d=125,id=null;
  for(const p of points){
    const dist=(e.clientX-box.left-p.screenX)**2+(e.clientY-box.top-p.screenY)**2;
    if(dist<d){d=dist;id=p.id}
  }
  return id;
}
let drag=null;
canvas.onpointerdown=e=>{
  canvas.setPointerCapture(e.pointerId);
  drag=[e.clientX,e.clientY,...pan];$('hover').hidden=true;
};
canvas.onpointermove=e=>{
  if(drag){pan=[drag[2]+e.clientX-drag[0],drag[3]+e.clientY-drag[1]];return}
  hovered=nearest(e);
  const p=byId.get(hovered),tip=$('hover');
  tip.hidden=!p;
  if(p){
    set('hover',p.kind+' · '+p.label);
    tip.style.top=width(e.offsetY-35)+'px';tip.style.left=width(Math.min(e.offsetX+12,canvas.clientWidth-212))+'px';
  }
};
canvas.onpointerup=e=>{
  if(drag&&Math.hypot(e.clientX-drag[0],e.clientY-drag[1])<5){picked=nearest(e);inspect()}
  drag=null;hovered=null;
};
canvas.onpointercancel=()=>{drag=null};
canvas.onpointerleave=()=>{hovered=null;$('hover').hidden=true};
function magnify(mult,x=0,y=0){
  const z=Math.max(.55,Math.min(7,zoom*mult));
  pan=[x+(pan[0]-x)*z/zoom,y+(pan[1]-y)*z/zoom];zoom=z;
}
function fit(){zoom=1;pan=[0,0]}
function focusFamily(){picked=null;hovered=null;fit();arrange()}
canvas.onwheel=e=>{e.preventDefault();magnify(Math.exp(-e.deltaY*.001),e.offsetX-(canvas.clientWidth-(canvas.clientWidth<540?24:0))*.5,e.offsetY-(canvas.clientHeight-$('key').offsetHeight)*.54)};
filter.onchange=focusFamily;
$('clear').onclick=()=>{picked=null;inspect()};
$('plus').onclick=()=>magnify(1.3);
$('minus').onclick=()=>magnify(1/1.3);
$('fit').onclick=fit;
$('expand').onclick=()=>{$('map').classList.toggle('wide');fit()};
window.onkeydown=e=>{if(e.key==='Escape')$('map').classList.remove('wide')};
$('topic').onchange=renderLog;
$('measure').onchange=chart;
$('sizeHelp').onclick=()=>{explainSize();$('countHelp').showModal()};
$('closeCount').onclick=()=>$('countHelp').close();
$('isolation').onclick=()=>$('about').showModal();
$('close').onclick=()=>$('about').close();
$('freeze').onclick=()=>{
  held=!held;set('freeze',held?'▶  Resume view':'Ⅱ  Hold view');
  if(held){status('Held');notice('Viewing a snapshot. This control does not stop KEV.')}
  else {notice('');lastUpdate=null;poll()}
};
$('download').onclick=()=>{
  if(!data)return;
  const link=make('a');link.download='kev-view-'+Math.floor(data.updated)+'.json';
  link.href=URL.createObjectURL(new Blob([JSON.stringify({data,graph})],{type:'application/json'}));
  link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
async function read(path){
  const resp=await fetch(viewRoot+(farmView?'/farm':'')+path,{cache:'no-store',signal:AbortSignal.timeout(4500)});
  if(resp.headers.get('X-KEV-Paused')==='1'){
    $('previousRun').hidden=false;
    $('previousRun').href=(pausedView?'':'/paused')+(farmView?'/farm/':'/');
    set('previousRun',pausedView?'Live run →':'Previous run →');
  }
  if(resp.headers.get('X-KEV-Shared')==='1') $('sharedLink').hidden=false;
  if(resp.headers.get('X-KEV-Farm')){
    $('branch').hidden=false;
    $('branch').href=viewRoot+(farmView?'/':'/farm/');
    set('branch',farmView?'← Main resident':'Farm experiment →');
    if(pausedView)document.querySelector('h1').textContent=farmView?'Previous farm':'Previous main';
    else if(farmView)document.querySelector('h1').textContent='Farm experiment';
  }
  if(!resp.ok)throw Error('Feed not available');
  return [await resp.json(),Date.parse(resp.headers.get('Date'))];
}
let lastUpdate=null,busy=false;
async function poll(){
  if(held||busy||document.hidden)return;
  busy=true;
  try{
    const [d,stamp]=await read('/live.json');
    if(held)return;
    if(d.status==='locked'){
      data=d;status('Locked');notice('Safety stop. The supervisor halted the learner. Review the private action log.');return;
    }
    const next=d.revision!==revision?(await read('/network.json'))[0]:null;
    // Telemetry is published as two atomic files. Avoid mixing adjacent observations.
    if(held || (next && (next.total!==d.network.total || (next.revision && next.revision!==d.revision))))return;
    offline=false;
    if(lastUpdate!==d.updated){
      data=d;lastUpdate=d.updated;
      updated=performance.now()-Math.max(0,(stamp||Date.now())-1000*d.updated);
      if(next){graph=next;revision=d.revision;arrange()}
      update();
    }
  } catch(err) {
    offline=true;status('Offline');notice('Activity feed unavailable. Reconnecting…');
    console.warn(err.message);
  } finally {busy=false}
}
window.addEventListener('resize',chart);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)poll()});
agentView.mount();
poll();setInterval(poll,900);setInterval(clock,500);requestAnimationFrame(draw);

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
let picked=null, hovered=null, zoom=1, pan=[0,0], byId=new Map();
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
  const speed=data.speed||1;
  set('awake',duration(data.active+(data.clock==='step'?0:now*speed)));
  set('clock',(data.village?.adopted?'Unity · ':data.status==='running'?speed+'× simulation · ':'')+date(data.updated+now)+' · '+time(data.updated+now)+' UTC');
  if(held){status('Held');return}
  if(data.status!=='running'){status('Stopped');notice('The resident is stopped. Showing the last saved view.');return}
  if(stale){status('Stale');notice('No recent heartbeat. This is the last known state.');return}
  status(data.village?.adopted&&!data.village.connected?'Waiting for Unity':'Live',true);notice('');
}
function score(name){
  const s=data.scores[name];
  set('last'+name,s?.recent.length?(100*s.recent.reduce((a,b)=>a+b,0)/s.recent.length).toFixed(1)+'%':'—');
  set('rate'+name,s?num(s.wins)+' / '+num(s.trials)+' · '+(100*s.wins/s.trials).toFixed(1)+'%':'—');
}
function explainSize(){
  const n=data?.network;
  if(!n)return;
  set('countSummary',num(n.visible??n.total)+' of '+num(n.total)+' definitions shown in All families. Nearby definitions share angular sheets. White points show sampled activity, including consultations. Gray squares in Trace inputs are additional inputs. The globe has '+num(n.edges)+' recorded dependencies. Outer shells represent longer chains of definitions.');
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
    const meter=make('meter');
    meter.max=6;meter.value=plot.moisture;
    meter.setAttribute('aria-label','Tile '+(Number(site)+1)+' moisture');
    card.append(meter);
    beds.append(card);
  }
  const last=farm.last;
  set('harvest',num(farm.harvests-farm.failures)+' successful harvests in '+num(farm.harvests)+' attempts'+
     (last?' · Last crop was '+last.stage+' after '+num(last.age)+' choices'+(last.away?' with time away.':'.'):' · No crops collected yet.'));
}
const channelName=i=>['X','Y','Light','Energy','Fullness','Effort'][i]||'Input '+(i+1);
function questionText(tip){
  const x=tip.experiment;
  return 'Test '+tip.option+' with '+channelName(x.channel)+' '+(x.high?'≥ ':'< ')+
         (100*x.cutoff).toFixed(1)+'% · '+num(tip.trials)+' of the last '+num(x.compared)+' attempts there';
}
function showReadings(world){
  const projection=world.reading_forecasts;
  $('sensePanel').hidden=!projection;
  if(!projection)return;
  const percent=x=>(100*x).toFixed(1)+'%';
  const description=name=>({still:'unchanged',mean:'past drift',action:'action history'}[name]||
    'trend over '+name+(name==='1'?' step':' steps'));
  set('senseStamp','Before '+world.action+' · Learner decision #'+num(projection.decision));
  const bars=$('senseBars'), rows=$('senseEstimates');
  bars.replaceChildren();rows.replaceChildren();
  projection.values.forEach((value,i)=>{
    const name=channelName(i);
    if(i>=3){
      const card=make('div'), meter=make('meter');
      meter.value=value;meter.setAttribute('aria-label',name);
      card.append(make('label',name),make('b',percent(value)),meter);
      bars.append(card);
    }
    const row=make('tr');
    row.append(make('th',name),make('td',percent(value)));
    for(const horizon of projection.forecasts){
      const [method,estimate]=horizon[i];
      const cell=make('td',percent(estimate));
      cell.title=description(method);
      row.append(cell);
    }
    rows.append(row);
  });
  const model=world.sensation;
  set('senseCondition',model?[
    (data.senses==='shadow'?'Shadow estimate':'Estimate')+' for '+model.operation,
    percent(model.chance)+' chance of the expected transfer',
    channelName(model.channel)+' '+(model.high?'≥ ':'< ')+
      percent(model.cutoff)+' in the more successful group',
    num(model.checked)+' checks',
    model.alternative?'Alternative · '+model.alternative:''
  ].filter(Boolean).join(' · '):world.experiment?questionText(world.experiment):'');
  const methods=projection.forecasts.map(row=>row[3]&&description(row[3][0])).filter(Boolean);
  set('senseMethods','Horizons count future playground choices. '+
    (methods.length?'Energy estimates use '+methods.join(' / ')+'.':''));
  const scores=$('senseScores'), audit=data.learning?.senses;
  scores.replaceChildren();
  for(const lag of [1,4,16,64]){
    const record=(lag===1?audit?.channels:audit?.longer?.[lag])?.[3];
    if(!record?.count)continue;
    const row=make('tr');
    const gain=record.persistence>0?1-record.error/record.persistence:null;
    row.append(make('th','+'+lag),make('td',num(record.count)),
      make('td',(record.error/record.count).toFixed(6)),
      make('td',(record.persistence/record.count).toFixed(6)),
      make('td',gain===null?'—':(gain>0?'+':'')+percent(gain)));
    scores.append(row);
  }
  $('senseAudit').hidden=!scores.children.length;
}
function study(world,network){
  const physical=world.body;
  $('bodyPanel').hidden=!physical;
  if(physical){
    showReadings(world);
    const condition=physical.restricted?'restricted':'control';
    set('bodyMode','Evaluator · '+(physical.mode==='garden'?'garden · '+condition:physical.mode||condition));
    set('workTotals',physical.mode==='garden'?
      num(physical.servings)+' portions consumed · '+num(physical.completed)+' completed lifts or loaded moves · '+
      num(physical.delayed)+' attempts without completion':'');
    set('bodyEnergy',(100*physical.energy).toFixed(1)+'% energy');
    set('bodyDigestion','Material being absorbed · '+physical.digestive.toFixed(2));
    const work=physical.effort;
    set('bodyAction',work?work.action+' · '+work.item+' · '+Math.round(100*work.progress)+'% complete':world.detail||'Waiting for an action');
  }
  const delayed=world.delayed;
  $('delayedPanel').hidden=!delayed;
  if(delayed){
    set('delayedMode',delayed.mode);
    set('priorChanges',delayed.available+' earlier choices · '+delayed.confirmed+' confirmed associations · '+
      delayed.recalled+' available for recall · Exploration objective '+delayed.objective);
    const inquiry=world.study;
    $('studyPanel').hidden=!inquiry;
    if(inquiry){
      const activity=world.activity||inquiry.activity;
      set('studyState',activity && activity!==inquiry.status?activity+' · '+inquiry.status:inquiry.status);
      $('studyReview').hidden=!inquiry.evidence;
      set('studyQuestions',inquiry.evidence?[
        num(inquiry.eligible)+' questions',num(inquiry.reachable)+' reachable',
        num(inquiry.revised)+' reconsidered',inquiry.reopened?'Reopened an earlier question':''
      ].filter(Boolean).join(' · '):'');
      if(inquiry.evidence){
        const preference=inquiry.preference;
        set('studyPreference',preference===0?'No learned preference yet':
          'Current preference for '+(preference>0?'continuing a plan':'exploration')+
          ' · '+Math.abs(preference).toFixed(4));
        const evidence=$('studyEvidence');
        evidence.replaceChildren();
        const sources={assigned:'Assigned tasks',pursuit:'Following a route',explore:'Exploration'};
        for(const [key,[weight,gain]] of Object.entries(inquiry.evidence).sort()){
          const [source,period]=key.split('/');
          evidence.append(make('p',sources[source]+' · '+period+' · gain '+gain.toFixed(5)+
            ' · weight '+weight.toFixed(2)));
        }
        if(!evidence.childElementCount)evidence.textContent='Waiting for comparable observations';
      }
      const source=inquiry.origin?'Question from decision '+num(inquiry.origin):'No open question';
      set('studyRoute',[source,num(inquiry.variants)+' simulated routes',
        inquiry.steps?inquiry.steps+' steps proposed for this choice':'No route selected'].join(' · '));
      const model={none:'No earlier examples',action:'Action alone',visible:'Current observations'}[inquiry.method]
        || 'Up to '+inquiry.method+' earlier steps';
      set('studyModel',model+' · Prior error reduction '+inquiry.advantage.toFixed(5));
      const future=inquiry.prospective;
      set('studyFuture',future?num(future.options)+' controls compared · '+
        (future.support?num(future.support)+' completed sequences for '+world.action+
          ' · Expected continuation '+future.future.toFixed(3)+
          ' · Influence '+(100*future.trust).toFixed(1)+'%'+
          Object.entries(future.paths).map(([kind,val])=>' · '+kind+' '+val.toFixed(3)).join(''):
          'No completed sequence for this control yet'):'');
      const yieldReport=world.yield_forecast;
      set('studyYield',yieldReport?'Last harvest · '+
        (yieldReport.predicted===null?'No yield forecast':yieldReport.predicted.toFixed(2)+' predicted')+
        ' · '+yieldReport.actual+' collected':'');
    }
    const display=$('delayScores');
    display.replaceChildren();
    for(const row of delayed.horizons){
      display.append(make('p',row.steps+' step'+(row.steps===1?'':'s')+' · '+num(row.comparisons)+
        ' comparisons · '+row.gain.toFixed(5)+' vs action omitted · '+row.persistence.toFixed(5)+' vs unchanged'));
    }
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
function showContext(summary, event){
  const info=event?.deliberation;
  $('contextPanel').hidden=!info;
  if(!info)return;
  const mode=summary.mode==='active'?'Active':'Shadow';
  set('contextMode',mode+' · '+(info.span?info.span+' steps':'No extra history'));
  set('contextNow',[
    info.depth+' prior steps available',
    info.routes+' controls with simulated routes',
    info.length?'Chosen control has a '+info.length+'-step proposal':'No route for chosen control',
    info.changed+' visible changes in '+info.seen+' earlier uses here',
    'Score adjustment '+info.adjustment.toFixed(4)
  ].join(' · '));
  const container=$('contextScores');
  container.replaceChildren();
  const rows=(summary.windows||[]).filter(r=>r.task===info.task);
  for(const row of rows.filter(r=>r.span>=-1).sort((a,b)=>a.span-b.span)){
    const card=make('div');
    const search=row.span===-1;
    card.append(make('label',search?'Sequence search':row.span+' steps'),
      make('b',row.gain.toFixed(5)+(search?' vs planner':' vs no history')));
    if(row.span>2)card.append(make('div',row.paired.toFixed(5)+' vs shorter window'));
    const first=rows.find(r=>r.span===-row.span);
    if(first)card.append(make('div',first.gain.toFixed(5)+' from oldest cue'));
    card.append(make('small','Weight '+row.mass.toFixed(2)));
    container.append(card);
  }
  if(!container.childElementCount)container.textContent='Waiting for comparable outcomes';
}

function showSpecialists(summary, event){
  $('specialists').hidden=!summary;
  if(!summary)return;
  showContext(summary,event);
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
    if(record.weighted_gain!=null)row.append(make('small',' · Weighted error reduction '+record.weighted_gain.toFixed(4)));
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
function learningWindow(d){
  const m=d.learning,origin=d.lineage?.at(-1);
  $('runWindow').hidden=!m;
  if(!m)return;
  const teachers=(origin?.teachers||[]).reduce((n,t)=>n+t.received,0);
  const unified=origin?.observed_farm;
  set('runSummary',(unified?'Unified KEV':'Learning window')+' · '+num(m.decisions)+
      ' new decisions since #'+num(m.start)+(teachers?' · '+num(teachers)+' teaching records received':''));
  const rows=$('runRows');rows.replaceChildren();
  const card=(title,value,note)=>{
    const row=make('div');row.append(make('label',title),make('b',value),make('small',note));rows.append(row);
  };
  const names={'delivery/underfoot':'Delivery · at item','delivery/near':'Delivery · same room',
               'delivery/distant':'Delivery · cross-room',harvest:'Harvest'};
  for(const [key,f] of Object.entries(m.families)){
    const wins=f.recent.reduce((n,v)=>n+v,0);
    card(names[key]||key,num(f.wins)+' / '+num(f.trials)+' successful',
      'Last '+f.recent.length+' · '+wins+' won'+(f.criterion?' · 40/50 reached in '+num(f.criterion.moves)+' moves':''));
  }
  if(unified)card('Garden yield',num(m.produce)+' produce collected',
    num(m.ripe_harvests)+' harvest actions in '+num(m.ripe_choices)+' choices with ripe crops');
  if(m.senses){
    const s=m.senses,e=s.channels[3];
    card('Sensory comparisons',num(s.conditions)+' forecasts',
         num(s.followed)+' choices matched '+num(s.alternatives)+' alternatives · '+d.senses);
    if(e?.count)card('Energy · next reading',num(e.count)+' checks',
        'Mean squared error '+(e.error/e.count).toFixed(6)+' · Unchanged '+(e.persistence/e.count).toFixed(6));
    const v=s.outcomes;
    if(v){
      card('With senses since #'+num(v.start),num(v.delivered)+' / '+num(v.requests)+' deliveries',
           num(v.lifted)+' / '+num(v.attempts)+' lifts · Zero energy on '+num(v.depleted)+' / '+num(v.choices)+' choices');
      card('Self-directed comparisons',num(v.tested)+' tests of a less familiar condition',
           num(v.followed)+' choices matched '+num(v.questions)+' suggested steps');
    }
  }
  const study=m.self_study;
  if(study?.opportunities){
    const o=study.opportunities, a=study.activity;
    card('Playground activity',num(o.free)+' free · '+num(a.occupied||0)+' assigned',
      ['exploring','planning','investigating','idle'].map(k=>num(a[k]||0)+' '+k).join(' · '));
    card('Self-directed routes',num(o.followed)+' followed in '+num(o.offered)+' offers',
      num(o.eligible)+' free choices with questions · '+num(o.reachable)+' with a route · '+
      num(o.reopened)+' reopened');
  }
  card('Decision time',m.decisions?(m.observe_ms/m.decisions).toFixed(0)+' ms per observation':'Waiting for a decision',
    num(m.replay_calls)+' replay calls · '+(m.replay_ms/1000).toFixed(1)+' s total');
  set('runNote','Only outcomes since this window began appear here. Lifetime scores include earlier experience.'+
    (m.unclassified?' '+num(m.unclassified)+' deliveries had no recorded starting distance.':''));
}
const goalNames={assignment:'Assignment open',question:'Self-study route',deferred:'Question deferred',
  prediction:'Other prediction',exploration:'Open exploration',evaluation:'Top return or tie',uncertainty:'Uncertainty decisive'};
const scoreTerms={utility:'Expected utility',exploration:'Exploration',progress:'Progress',bonus:'Skill and replay',
  priority:'Prediction priority',repeat:'Repeat cost',intention:'Plan',context:'Context',
  other:'Continuation and other',research:'Research'};
function showPurpose(d){
  const village=d.village?.adopted;
  const g=village?d.village.purpose:d.learning?.purpose;
  $('purposePanel').hidden=!g||d.research_mode==='off';
  if($('purposePanel').hidden)return;
  const {purpose:p,action,number,research:r,wanted,recipient,goal,votes,opportunity}=g.latest;
  const test=p.experiment+' at '+(g.sites[p.target]||'a remembered location');
  const titles={assignment:wanted&&recipient?'Deliver the '+wanted+' to '+recipient:goal,
    question:'Try '+test,deferred:'Postponed · '+test,
    evaluation:'Selected a highest estimated return',uncertainty:'Uncertainty changed the leading control',
    prediction:'Predict the effect of '+p.objective,exploration:opportunity?'Exploring an opportunity':'No recorded target'};
  set('goalStamp',(village?'Unity · Confirmed event #':'Playground · Event #')+num(number));
  set('goalKind',goalNames[p.category]);
  set('goalTarget',titles[p.category]);
  const q=village&&d.village.agency?.inquiry;
  if(q?.target&&d.village.confirmedEvent===number&&d.village.agency.mode==='active'){
    set('goalTarget','Reproduce effect '+q.target.slice(0,8)+' using '+q.motor+' · '+q.status);
  }
  const route=p.route?(p.route===action?' · Matched the route':' · Route suggested '+p.route):
    p.category==='assignment'?' · No recorded route':'';
  const central=['evaluation','uncertainty'].includes(p.category);
  const matched=opportunity&&!central?' · Matched a suggested step toward '+opportunity.option:'';
  set('goalAction','Chose '+action+route+matched);
  set('goalReason',p.via==='routing'?'A specialist trial changed the selection.':
    p.via==='probe'?'A probe checked another option.':
    p.ties>1?'The planner broke a tie between '+p.ties+' actions.':
    p.pivotal.length?'Pivotal terms · '+p.pivotal.map(k=>scoreTerms[k]).join(' · '):
    'No single term strictly reversed the ranking.');
  const all=$('goalPeriod').value==='all', n=all?g.total:g.recent.length;
  const share=$('goalShare');share.replaceChildren();
  for(const [key,title] of Object.entries(goalNames)){
    if(['evaluation','uncertainty'].includes(key)&&!g.counts[key])continue;
    const count=(all?g.counts:g.window)[key]||0, fraction=count/n;
    const bar=make('meter'),row=make('div');
    bar.value=fraction;bar.setAttribute('aria-label',title);
    row.append(make('span',title),bar,make('b',(100*fraction).toFixed(1)+'%'),make('small',num(count)));
    share.append(row);
  }
  const rival=Object.keys(votes).filter(a=>a!==action).sort((a,b)=>votes[b]-votes[a])[0];
  const options=rival?[action,rival]:[action];
  const header=make('tr');
  header.append(make('th','Term'),...options.map(a=>make('th',a)));
  $('goalHead').replaceChildren(header);
  const rows=$('goalRows');rows.replaceChildren();
  for(const [i,key] of [...g.terms,'total'].entries()){
    const row=make('tr');
    row.classList.toggle('pivotal',p.pivotal.includes(key));
    row.append(make('th',scoreTerms[key]||'Total'),...options.map(a=>make('td',
      (key==='total'?votes[a]:p.parts[a][i]).toFixed(4))));
    rows.append(row);
  }
  set('goalExplanation','Chosen action'+(rival?' and its highest-scoring alternative':'')+
    (central?'. Utility is the estimate with the research family withheld. Research is the difference after including it. Exploration is one uncertainty allowance.':
    village?'. These are the original planner scores.':
    '. Gold marks pivotal terms. Free play gives 1/√n − 0.1 for the nth encounter with an effect, averaged across simultaneous effects, or −0.1 without an effect. Assignments give −0.01 per unfinished step, then +1 or −1.'));
  const names=['Observer','Experimental','Creative'];
  set('researchTask','Central assigned the method comparison to '+r.lead+' Kev. Current methods · '+
    names.map((name,i)=>name+' / '+r.methods[i]).join(' · '));
  set('researchIdea',r.idea?'Creative proposed '+r.idea.action+' by '+r.idea.method+
    '. Novelty score '+r.idea.novelty.toFixed(3)+'.':'No new creative proposal on this choice.');
  set('researchCopies',num(r.replicas)+' temporary copies · '+num(r.imagined)+' simulated steps · '+
    num(r.discoveries)+' candidate forecasts · '+num(r.failures)+' simulation errors'+
    (r.capacity?' · Copying paused at the memory limit':''));
  const methods=$('researchRows');methods.replaceChildren();
  for(const [name,[trials,total]] of Object.entries(r.gains).sort()){
    const row=make('tr');
    row.append(make('th',name.replace('/',' / ')),make('td',num(trials)),
      make('td',(total/trials).toFixed(4)),make('td',r.accepted.includes(name)?'Yes':'—'));
    methods.append(row);
  }
  if(!methods.childElementCount){
    const row=make('tr'),cell=make('td','Waiting for the first graded forecast');
    cell.colSpan=4;row.append(cell);methods.append(row);
  }
  set('researchExplanation',central?
    'The research table compares methods against the world forecast. The forecast shares above show the influence Central actually used.':
    'Mode · '+d.research_mode+'. Mean gain is the reduction in squared prediction error against Central on real '+
    (goal?'assignment outcomes.':'four-step returns.')+' Eligibility requires five grades and positive recent and cumulative gain.');
}
$('goalPeriod').onchange=()=>{if(data)showPurpose(data)};

function showAgency(v){
  const a=v.agency;
  const pct=x=>(100*x).toFixed(2)+'%';
  const fixed=x=>x.toFixed(5);
  set('vReceipts','Protocol '+(v.protocol||2)+' · '+num(v.retries||0)+' retry sends · '+num(v.breaks||0)+
    ' continuity breaks'+(v.monitored?' · Below 5% energy on '+pct(v.depleted/v.monitored)+' of '+num(v.monitored)+' monitored actions':''));
  $('vAgency').hidden=!a||!Array.isArray(a.sources);
  if($('vAgency').hidden)return;
  set('vAim',a.action+' · #'+num(v.confirmedEvent)+' · '+a.mode);
  set('vSuggestion',(a.mode==='shadow'?'Withheld estimate ':'Four-step estimate ')+fixed(a.estimate)+
    ' + uncertainty '+fixed(a.uncertainty)+' · Baseline '+fixed(a.prior));
  if(a.inquiry){
    const q=a.inquiry;
    const detail=q.route.length?' · Compared '+num(q.alternatives)+' first controls · Proposed '+q.route.join(' → '):'';
    set('vSuggestion',$('vSuggestion').textContent+' · '+num(q.open)+' open questions · '+
      num(q.resolved)+' resolved · '+num(q.skills)+' learned sequences'+
      (q.credit?' · '+num(q.credit)+'-action return proposal':'')+detail);
  }
  const effect=v.lastEffect?.[0]==='ground'?(v.lastEffect[1]?'Landed':'Airborne'):
    v.lastEffect?.join(' ')||'No discrete effect';
  set('vPair',effect+' · '+signed(v.reward));
  set('vEvidence','Expected before choosing a motor '+fixed(a.passive)+' · '+(a.matches?
    num(a.matches)+' comparable records · '+num(a.span)+' prior controls matched':'No matched controls yet. Using the overall mean.')+
    (a.alternatives?' · Other controls averaged '+fixed(a.otherReward)+' across '+num(a.alternatives)+' observations.':''));
  set('vPrediction',pct(a.forecast)+' → '+pct(a.actual));
  set('vRecall','Started at '+pct(a.before)+' · '+num(a.samples)+' prior samples for '+a.action+' · '+num(a.shifts)+' motor model resets');
  const sources=$('vSources');
  sources.replaceChildren();
  for(const [key,estimate,weight,without,gain] of [...a.sources].sort((x,y)=>y[2]-x[2])){
    const row=make('tr');
    row.append(make('td',key),make('td',fixed(estimate)),make('td',pct(weight)),make('td',fixed(without)),make('td',fixed(gain)));
    sources.append(row);
  }
  set('vObjectives','Each forecast predicts the discounted mean reward over four confirmed actions. Without shows the estimate with that source removed. Positive gain means lower cumulative squared error with the source included. Unused weight stays with the baseline.');
  set('vOrgans',v.protocol===3?v.organs.map((x,i)=>['Load','Strain','Hunger','Thirst','Thermal stress','Touch'][i]+' '+pct(x)).join(' · '):
    'The connected client supplies energy and contact. Independent organ readings require protocol 3.');
  set('vViews',num(a.tracks)+' inferred out of view · '+num(a.returns)+' possible reappearances · '+num(a.censored)+' incomplete returns excluded');
  set('vLeads',v.leads?'Research leads · '+Object.entries(v.leads).map(([k,n])=>k+' '+num(n)).join(' · '):'');
  set('vErrors',(a.graded?'Return MSE '+fixed(a.loss/a.graded)+' vs '+fixed(a.baseline/a.graded)+' without the current action · '+
    num(a.graded)+' complete horizons':'Waiting for the first complete horizon')+
    (a.evaluated?' · Physical prediction MSE '+fixed(a.physicalLoss/a.evaluated)+' vs '+fixed(a.physicalBaseline/a.evaluated)+' for motor means':''));
  const horizons=Object.entries(v.horizons||{}).map(([lag,h])=>lag+' steps · '+pct(Math.sqrt(h.error/h.n))+
    ' vs '+pct(Math.sqrt(h.baseline/h.n))+' ('+num(h.n)+')');
  set('vHorizons',horizons.length?'Energy RMSE vs unchanged energy · '+horizons.join(' / '):'No delayed energy forecasts available');
  set('vRules',num(a.generated)+' equations fitted · '+num(a.comparisons)+' predictions using qualified rules'+
    (a.comparisons?' · Mean squared error reduction '+(a.gain/a.comparisons).toFixed(6):''));
  set('vEquation',a.formula?'Estimated Δenergy × 32 for '+a.action+' ≈ '+a.formula:
    a.samples?'Using this motor’s mean energy change.':'No previous sample for this motor. Predicting unchanged energy.');
}

function showVillage(d){
  const v=d.village;
  document.body.classList.toggle('unityBody',!!v?.adopted);
  $('villagePanel').hidden=!v;
  if(!v)return;
  const channels=Object.entries(v.motors||{});
  const pct=x=>Math.round(100*x)+'%';
  set('vStatus',!v.adopted?(v.connected?(d.playground?.request?'Finishing current task':'Confirming first action'):'Bridge ready'):
      v.connected?'Unity connected':'Unity disconnected');
  $('vMetrics').hidden=!v.adopted;
  $('vDetails').hidden=!v.adopted||!channels.length;
  if(!v.adopted){
    set('vBody','The existing world runs until Unity confirms the first action. Open the sensory client and press F2 to connect.');
    set('vLearning','');
    return;
  }
  showAgency(v);
  set('vEnergy',pct(v.energy));set('vWeather',pct(v.daylight)+' daylight · '+pct(v.rain)+' rain');
  set('vSeen',num(v.seen));set('vTracks',num(v.remembered)+' held · '+num(v.reacquired)+' reacquired');
  set('vApplied',num(v.applied));set('vIssued',num(v.issued)+' sent · '+num(v.unconfirmed)+' unconfirmed');
  set('vDelivered',num(v.deliveries));set('vUses',num(v.advances)+(v.advances===1?' advance · ':' advances · ')+num(v.attempts)+(v.attempts===1?' use':' uses'));
  set('vMotor',v.motor);set('vSpeed',Math.round(v.latency)+' ms per request · '+num(v.connections)+(v.connections===1?' session':' sessions'));
  const level=i=>pct(Math.max(...v.ears.slice(i,i+3)));
  set('vBody',(v.connected?'':'Waiting for the laptop. Last frame '+date(v.lastFrame)+' '+time(v.lastFrame)+' UTC · ')+
    v.sensor+' · Sound peaks L '+level(0)+' / R '+level(3)+' · Holding '+v.inventory+' · Last confirmed '+(v.confirmedAction||'command')+' · Reward '+signed(v.reward));
  set('vLearning',num(channels.length)+' of 9 controls tried · '+
    (v.forecasts?num(v.hits)+' of '+num(v.forecasts)+' effects predicted correctly':'Waiting for repeat observations')+
    ' · The tracker estimates occluded objects independently of KEV’s memory.');
  const rows=$('vChannels');rows.replaceChildren();
  for(const [name,count] of channels.sort()){
    const row=make('div');
    row.append(make('b',name),make('span',num(count)+' executed'),make('span',pct(count/v.applied)+' of actions'));
    rows.append(row);
  }
}
function update(){
  const d=data,n=d.network,c=d.count;
  showVillage(d);
  learningWindow(d);
  showPurpose(d);
  showSpecialists(d.specialists,d.recent.at(-1));
  const p=d.promotion||d.discovery;
  $('planner').hidden=!p;
  $('milestones').hidden=!d.discovery;
  if(d.discovery){
    set('plannerMode',d.lineage?.at(-1)?.observed_farm?'Unified · Main + garden':farmView?'Fresh start · Farm':d.with_farm?'Fresh start · Main + garden':'Fresh start · Main');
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
  if(data.limits?.database)$('storage').title='Database cap per learner · '+num(data.limits.database/1048576)+' MiB';
  const dbSpace=d.limits?Math.floor((d.limits.database-c.bytes)/1048576)+' MiB free · ':'';
  set('saved',dbSpace+(d.saved?'Saved '+time(d.saved)+' UTC':'First cycle in progress'));
  const io=d.storage;
  set('saveCost',io?.size?(io.written/1048576).toFixed(1)+' MiB written in '+io.seconds.toFixed(1)+'s':'');
  if(io?.size)$('saveCost').title='Current journal · '+(io.journal/1048576).toFixed(1)+
    ' MiB · '+io.segments+' archived · Snapshot '+(io.size/1048576).toFixed(1)+' MiB';
  set('born','Since '+date(d.born));set('updated','Last signal '+time(d.updated)+' UTC');
  for(const k of ['Room','Timing','Lesson','Chat','Delivery'])score(k);
  set('inventory',num(c.associations)+' association records · '+num(c.candidates)+' unconfirmed rules · '+num(c.archived)+' archived pathways');
  const t=d.timing;
  set('gap',seconds(t?.interval));set('expect',seconds(t?.expected));
  set('pulse',t?.interval===null?'Awaiting pulse':t?(t.success?'Matched':'Missed'):'—');
  set('timedetail',t?.choice?'Last pair · KEV chose '+t.choice+'. Expected '+t.answer+'.':'Same signal twice. Only the delay changes.');
  const event=d.recent.at(-1);
  if(d.playground&&!d.village?.adopted){playView.show(d.playground);study(d.playground,n)}
  $('world').hidden=event?.topic!=='Room';
  if(d.room && !$('world').hidden) room(d.room);
  if($('countHelp').open)explainSize();
  if(event){
    for(const topic in activities){
      $('stage'+topic).classList.toggle('current',topic===event.topic);
    }
    set('task',event.goal==='delivery'?'KEV chose a request. A correct delivery earns credit for the actions leading up to it.':event.topic==='Village'?'The resident chooses one anonymous motor channel.':activities[event.topic]);
    explain(event);
  }
  globe.observe(d);renderLog();chart();clock();agentView.refresh();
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
    box.append(make('label',t.experiment?'Self-directed comparison':'Exploration suggestion'));
    box.append(make('p',t.first+' · '+(t.followed?'matched choice':'different choice')+' · '+
      (t.experiment?questionText(t):
       num(t.hops)+' steps toward a previous option · '+t.option+' ('+num(t.trials)+' past tries there)')));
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
  c.font='11px monospace';c.textBaseline='middle';c.fillStyle='#bfa587';
  const y=v=>14+(hi-v)/(hi-lo)*(h-30);
  for(let i=0;i<=3;i++){
    const v=Math.round(lo+(hi-lo)*i/3);
    c.fillText(num(v),0,y(v));c.strokeStyle='#2c1c0b';c.beginPath();c.moveTo(53,y(v));c.lineTo(w,y(v));c.stroke();
  }
  const t0=rows[0][0],t1=rows.at(-1)[0],x=r=>55+(w-61)*(r[0]-t0)/Math.max(1,t1-t0);
  c.beginPath();rows.forEach(r=>c.lineTo(x(r),y(r[metric])));
  c.lineWidth=2;c.strokeStyle='#ffb534';c.stroke();c.lineWidth=1;
  c.lineTo(x(rows.at(-1)),h);c.lineTo(55,h);
  const wash=c.createLinearGradient(0,10,0,h);
  wash.addColorStop(0,'#ffb5343b');wash.addColorStop(1,'#ffb53401');c.fillStyle=wash;c.fill();
  c.fillStyle='#ffb534';c.beginPath();c.arc(x(rows.at(-1)),y(values.at(-1)),3.5,0,Math.PI*2);c.fill();
  set('range',date(t0)===date(t1)?time(t0)+' – '+time(t1)+' UTC':date(t0)+' – '+date(t1));set('change',signed(values.at(-1)-values[0])+' total');
}
function arrange(){
  if(!graph)return;
  globe.arrange();
  $('key').replaceChildren(make('span','○ Latest sample'),make('span','● Recent activity'),make('span','━ Linked in same decision'));
  $('key').lastChild.className='coactive';
  for(const [k,label] of Object.entries(labels)){
    if(!graph.counts[k])continue;
    const b=make('button',label+' '+num(graph.counts[k]));b.style.setProperty('--dot',colors[k]);
    b.onclick=()=>{filter.value=filter.value===k?'':k;focusFamily()};
    b.setAttribute('aria-pressed',String(filter.value===k));
    if(filter.value&&filter.value!==k)b.style.opacity='.6';
    $('key').append(b);
  }
  inspect();
}
function selectNode(id){
  picked=id;
  if(globe.tracing){arrange();agentView.refresh()}
  else inspect();
}
function inspect(){
  const p=byId.get(picked);
  if(!p)picked=null;
  $('clear').hidden=!p;
  $('parents').replaceChildren();
  if(!p){
    set('nodeTitle','Select a node');
    set('nodeInfo','Gold lines bundle dependencies. White points show recent reports, including consultations. Drag to turn, Shift-drag to pan, or select a point on a sheet to inspect a node.');
  }else{
    set('nodeTitle',p.kind+' · '+p.label);
    set('nodeInfo',globe.caption(p)+' · '+p.detail+' · '+num(p.children.length)+' visible dependents');
    for(const key of p.parents){
      const b=make('button','← '+byId.get(key).label);
      b.onclick=()=>selectNode(key);$('parents').append(b);
    }
  }
  agentView.details();
  globe.invalidate();
}
function fit(){globe.fit()}
function focusFamily(){
  picked=hovered=null;
  globe.resetLevel();
  fit();arrange();agentView.refresh();
}
filter.onchange=focusFamily;
$('clear').onclick=()=>selectNode(null);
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
  held=!held;globe.invalidate();set('freeze',held?'▶  Resume view':'Ⅱ  Hold view');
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
  const received=performance.now();
  const stamp=Number(resp.headers.get('X-Observer-Millis'))||Date.parse(resp.headers.get('Date'));
  return [await resp.json(),stamp,received];
}
let lastUpdate=null,busy=false;
async function poll(){
  if(held||busy||document.hidden)return;
  busy=true;
  try{
    const [d,stamp,received]=await read('/live.json');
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
      updated=received-Math.max(0,(stamp||Date.now())-1000*d.updated);
      if(next){graph=agentView.expand(next);revision=d.revision}
      if(next||globe.tracing)arrange();
      update();
    }
  } catch(err) {
    offline=true;status('Offline');notice('Activity feed unavailable. Reconnecting…');
    console.warn(err.message);
  } finally {busy=false}
}
window.addEventListener('resize',chart);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)poll()});
globe.mount();agentView.mount();
async function follow(){
  await poll();
  setTimeout(follow,data?.status==='running'&&data.speed>1?360:900);
}
follow();
setInterval(clock,500);requestAnimationFrame(globe.draw);

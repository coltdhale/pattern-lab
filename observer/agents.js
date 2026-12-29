'use strict';
// The two tabs share the graph, the animated playground and the same feed
// revision. The central KEV marker is an annotation, never a learned node.
const agentView=(()=>{
  const heads={immediate:'Immediate outcome',completion:'Completion',continuation:'Next text',inquiry:'Usefulness of an answer',signal:'Future firing'};
  const mint='#63e7c2', blue='#89bcff', peach='#ffae7d';
  const perPage=7;
  let visible=false, page=0, agents=[], paths=new Map(), connections=new Map(), highlights=new Set(), lastId, arrival=0;
  const key=id=>'expert/'+id;
  const idOf=name=>Number(name.split('/')[1]);
  const percent=n=>n>0&&n<.0001?'<0.01%':(100*n).toFixed(n<.01?2:1)+'%';
  const amount=n=>n==null?'—':n.toFixed(4);
  const agentName=p=>p.label.split(' · ').slice(2).join(' · ')||p.label;
  function mode(){
    visible=location.hash==='#agents'||(!pausedView&&location.hash!=='#overview');
    document.body.classList.toggle('agents',visible);
    for(const k of ['overview','agents']){
      const link=$(k+'Tab');
      if(visible===(k==='agents'))link.setAttribute('aria-current','page');
      else link.removeAttribute('aria-current');
    }
    $('branch').hash=visible?'agents':'overview';
    $('previousRun').hash=visible?'agents':'overview';
    if(visible)$('habitat').insertBefore($('world'),$('land'));
    else{
      $('now').parentNode.insertBefore($('world'),$('now'));
      if(globe.tracing||globe.level){filter.value='';globe.resetLevel()}
    }
    if(data&&graph){arrange();refresh();chart()}
  }
  function mount(){
    mode();
    window.addEventListener('hashchange',mode);
    $('agentSearch').oninput=$('agentFilter').onchange=()=>{page=0;directory()};
    $('agentNext').onclick=()=>{page++;directory()};
    $('agentPrev').onclick=()=>{page--;directory()};
    $('followLive').onclick=()=>{filter.value='';focusFamily()};
  }
  function stamp(name,text){
    set(name,text);
    $(name).title=text;
  }
  // Expand the compact network_view projection once, leaving older saved
  // graphs (with named fields or only labels) intact.
  function expand(next){
    for(const n of Object.values(next.nodes)){
      if(!Array.isArray(n.agent))continue;
      const [id,head,action,on,depth,origin,portable,visits,trials,last,earned,teachable,teachers,
        started,priority,layer,target,lag,bits]=n.agent;
      n.agent={id,head,enabled:!!on,depth,origin,portable:!!portable,visits,trials,last,earned,
        teachable,teachers,started,priority,target,lag,bits};
      n.depth=layer;
      n.label='S'+id+' · '+head+' · '+action;
      n.detail=origin+' · '+(on?'available':'unplugged')+' · '+num(visits)+' consultations';
    }
    return next;
  }
  function council(e,s){
    const t=e?.routing_trial, q=s?.challenger, o=s?.observer;
    $('council').hidden=!q||!o;
    if(!q||!o)return;
    const names={agree:'Agreed',pending:'Awaiting task outcome',withheld:'Kept original choice',
      trial:'Trying advice',trusted:'Followed advice',shadow:'Shadow comparison'};
    stamp('firstChoice',t?'First choice · '+t.central:'Between choices');
    stamp('secondChoice',t?'With advice · '+t.proposed:'Waiting for a decision');
    const source=t?.source?(' · '+t.source+(t.expert?' / S'+t.expert:'')):'';
    stamp('advice',(names[t?.status]||'Observing')+source);
    stamp('comparisons',num(o.settled)+' comparisons scored · '+num(o.redirected)+' followed advice');
    if(t?.probability)$('advice').title+=' · Chance of trying advice '+percent(t.probability)+
      ' · Estimated change in outcome '+amount(t.advantage)+' · Effective support '+amount(t.evidence);
    stamp('predicting',num(e?.signal_forecasts?.length||0)+' forecasts now · '+num(q.useful)+' eligible as inputs');
    stamp('signals',num(q.rated)+' of '+num(q.total)+' evaluated · '+num(q.nested)+' use another prediction');
  }
  function votes(event){
    const list=[];
    for(const [head,forecast] of Object.entries(event?.mixture||{})){
      for(const [id,weight] of forecast.votes){
        list.push({id,head,base:forecast.base,combined:forecast.combined,weight});
      }
    }
    return list.sort((a,b)=>b.weight-a.weight);
  }
  function routes(event){
    const list=votes(event);
    for(const [id,p,base,used,parent,x] of event?.signal_forecasts||[]){
      list.push({id,head:'signal',base,combined:p,used,parent,x,weight:0});
    }
    return list;
  }
  function refresh(){
    if(!data||!graph)return;
    const e=data.recent.at(-1), s=data.specialists;
    $('branch').hash=visible?'agents':'overview';
    $('previousRun').hash=visible?'agents':'overview';
    if(lastId!==e?.number){lastId=e?.number;arrival=performance.now()}
    paths=new Map(votes(e).map(v=>[key(v.id),v]));
    connections=new Map(routes(e).map(v=>[key(v.id),v]));
    council(e,s);
    agents=Object.entries(graph.nodes).filter(([,n])=>n.kind==='Specialist')
      .map(([id,n])=>({id,...n,meta:n.agent||{id:idOf(id),head:n.label.split(' · ')[1],depth:globe.agentDepth(id)}}));
    const blended=[...paths.values()].filter(v=>v.weight>0);
    const current=s?.mode==='active';
    set('agentDecision',e?e.topic+' · Decision '+num(e.number):'Current choice');
    stamp('agentAction',e?.action?output(e):'Waiting for KEV');
    stamp('agentEffect',e?.detail||e?.input||'Waiting for an observation');
    set('agentCount',num(agents.length)+(graph.visible==null?'':' / '+num(graph.counts.Specialist||0)));
    globe.layers(agents);
    set('agentEarned',s?num(s.evaluated)+' evaluated · '+num(s.nested)+' nested':'No specialist data');
    set('agentMatched',num(paths.size));
    set('agentUsage',current?'Blended':'Shadow votes');
    set('agentUsed',num(blended.length));
    set('agentInfluence',current?'Nonzero weight':'No effect on choice');
    set('agentSize',num(graph.total));
    set('agentEdges',num(graph.edges)+' links');
    if(!visible)return;
    directory();details();branches(e);
  }
  function pick(id,scroll=false){
    if(!graph?.nodes[id])return;
    picked=id;hovered=null;
    if(!globe.tracing&&!byId.has(id)){filter.value='';globe.resetLevel()}
    fit();arrange();refresh();
    if(scroll)$('map').scrollIntoView({block:'center',behavior:'instant'});
  }
  function link(title,id,scroll=true){
    const b=make('button',title);
    b.type='button';b.onclick=()=>pick(id,scroll);
    return b;
  }
  function directory(){
    const query=$('agentSearch').value.trim().toLowerCase(), filterBy=$('agentFilter').value;
    const results=agents.filter(p=>{
      const a=p.meta, vote=connections.get(p.id);
      if(globe.level&&globe.agentDepth(p.id)!==globe.level)return false;
      const passes={all:true,now:!!vote,used:vote?.weight>0,new:a.trials===0,earned:a.earned!=null,
        signal:a.head==='signal',nested:a.depth>1,teacher:a.teachers>0,off:a.enabled===false};
      return passes[filterBy]&&(!query||[p.label,p.id,a.target,...p.parents].join(' ').toLowerCase().includes(query));
    });
    const rank=p=>connections.has(p.id)?2+connections.get(p.id).weight:0;
    results.sort((a,b)=>rank(b)-rank(a)||(b.meta.last||0)-(a.meta.last||0)||b.meta.id-a.meta.id);
    const count=Math.max(1,Math.ceil(results.length/perPage));
    page=Math.min(Math.max(0,page),count-1);
    set('agentRange',num(results.length)+' of '+num(agents.length));
    set('agentPage',(page+1)+' / '+count);
    $('agentPrev').disabled=!page;$('agentNext').disabled=page+1>=count;
    const box=$('agentList');
    box.replaceChildren();
    for(const p of results.slice(page*perPage,(page+1)*perPage)){
      const a=p.meta, v=connections.get(p.id), b=link('',p.id,false);
      const state=v?.head==='signal'?percent(v.combined)+' predicted':v?(v.weight?percent(v.weight)+' weight':'Consulted'):
        a.enabled===false?'Unplugged':a.trials==null?'Saved':a.trials?num(a.trials)+' rated':'Unrated';
      const tag=make('small',state);
      if(v)tag.className=v.weight?'voting':'watching';
      b.append(make('b','S'+a.id),make('span',agentName(p)+' · '+(heads[a.head]||a.head)),tag);
      b.dataset.agent=p.id;b.title=p.label;b.setAttribute('aria-pressed',String(picked===p.id));
      b.onclick=()=>{pick(p.id);if(window.innerWidth<850)$('agentDetails').scrollIntoView({block:'start'})};
      box.append(b);
    }
    if(!results.length){
      const hint=make('p',agents.length?'No specialists match this filter.':
        'No specialists yet. KEV builds the first ones from recurring experiences. New nodes appear here as he learns.');
      hint.className='agentHint';box.append(hint);
    }
  }
  function details(){
    if(!visible)return;
    const primary=picked||connections.keys().next().value;
    highlights=new Set();
    const pending=primary?[primary]:[];
    while(pending.length){
      const id=pending.pop(), p=graph?.nodes[id];
      if(!p||highlights.has(id))continue;
      highlights.add(id);pending.push(...p.parents);
    }
    $('followLive').setAttribute('aria-pressed',String(!picked&&!filter.value&&!globe.level&&!globe.tracing));
    if(!picked){
      const inView=[...paths.keys()].filter(id=>byId.has(id)).length;
      set('nodeTitle',paths.size?'KEV consulted '+num(paths.size)+(paths.size===1?' specialist':' specialists')+
        (inView<paths.size?' · '+inView+' in view':''):'Central KEV');
      const labels=[...paths.values()].map(v=>'S'+v.id+' · '+heads[v.head]+' · '+percent(v.weight));
      for(const v of connections.values())if(v.head==='signal')labels.push('S'+v.id+' · Future firing · '+percent(v.combined));
      set('nodeInfo',labels.length?labels.join('   /   '):'Following live decisions. Select a dot to trace its inputs and pin it here.');
    }
    for(const row of $('agentList').children){
      row.setAttribute('aria-pressed',String(row.dataset.agent===primary));
    }
    const box=$('agentBody'), node=graph?.nodes[primary], a=node?.agent;
    box.replaceChildren();
    set('agentHeading',node?.kind==='Specialist'?'Specialist S'+idOf(primary):node?'Selected node':'Inside a specialist');
    set('agentState',picked?'Pinned':'Following KEV');
    if(node){
      box.append(make('h3',node.kind==='Specialist'?agentName(node):node.label));
      const v=connections.get(primary);
      if(byId.has(primary))box.append(make('small',globe.caption(byId.get(primary))));
      if(a?.head==='signal'){
        box.append(make('p','Predicts '+a.target+' after '+num(a.lag)+' more observations on this stream. Net gain over its baseline · '+amount(a.bits)+' bits.'));
        if(v){
          box.append(make('p','Baseline '+percent(v.base)+' → forecast '+percent(v.combined)+
            (v.used?' · Eligible for the next observation.':' · Still gathering evidence.')));
          if(v.parent)box.append(link('Used S'+v.parent+' output of '+percent(v.x),key(v.parent)));
        }
      }else if(v){
        const measure=make('p',heads[v.head]+' · '+amount(v.base)+' → '+amount(v.combined)+
          ' across all votes. S'+v.id+' weight '+percent(v.weight)+(data.mixture_mode==='shadow'?' in shadow mode.':'.'));
        measure.className='voting';box.append(measure);
      }else box.append(make('p',node.detail));
      if(a){
        const facts=make('div');facts.className='agentFacts';
        for(const [name,value] of [['Consultations',a.visits],['Real ratings',a.trials],['Specialist depth',a.depth],['Teachers',a.teachers]]){
          const part=make('small',name);part.append(make('b',num(value)));facts.append(part);
        }
        box.append(facts,make('p',(a.origin==='discovery'?'Discovered here':'Imported by '+a.origin)+
          (a.portable?' · Portable':' · Local inputs')+(a.head==='signal'?'':a.earned?' · First advantage at #'+num(a.earned):' · No measured advantage yet')+
          (a.teachable?' · Teaching snapshot saved':'')));
      }
      if(node.kind==='Specialist'&&a?.head!=='signal'){
        const history=data.recent.flatMap(votes).filter(v=>key(v.id)===primary);
        box.append(make('p','In the last '+num(data.recent.length)+' events, KEV consulted this specialist '+
          num(history.length)+' times and gave it weight '+num(history.filter(v=>v.weight>0).length)+' times.'));
        if(node.parents.some(id=>graph.nodes[id]?.kind==='Specialist'))
          box.append(make('small','A parent specialist can supply a shared trigger or an earlier consultation. This link alone does not show that its forecast was used.'));
      }
      box.append(make('label','Inputs and dependencies'));
      for(const input of node.parents)box.append(link(graph.nodes[input]?.label||input,input));
      const children=byId.get(primary)?.children||[];
      if(children.length){
        box.append(make('label','Used by '+num(children.length)+' definitions'));
        for(const child of children.slice(0,8))box.append(link(child.label,child.id));
      }
    }else box.append(make('p',data?.specialists?'KEV is using his general model for this choice. Select a specialist or a dot to inspect its inputs.':'This checkpoint has no agent telemetry.'));
    const log=$('agentHistory');log.replaceChildren(make('label','Recent consultations'));
    const seen=new Set();
    for(const e of [...(data?.recent||[])].reverse()){
      for(const vote of votes(e)){
        if(seen.size>=7||seen.has(vote.id))continue;
        seen.add(vote.id);
        const b=link('S'+vote.id+' · #'+num(e.number),key(vote.id),false);
        b.title=output(e)+' · '+percent(vote.weight)+' weight';
        if(vote.weight)b.className='voting';
        log.append(b);
      }
    }
    if(!seen.size)log.append(make('small','No consultations in the displayed history.'));
    log.append(make('small','Specialists predict outcomes. Only central KEV chooses an action.'));
  }
  function branches(e){
    const rows=e?.reasoning?.alternatives||[], box=$('branchRows');
    box.replaceChildren();set('agentHorizon',e?.reasoning?'Horizon '+e.reasoning.horizon+' steps':'');
    if(!rows.length){
      const hint=make('p',e?.reasoning?.alternatives?'No action menu for this observation.':'This observation has no saved alternatives.');
      hint.className='agentHint';box.append(hint);return;
    }
    function addRow(values,selected=false){
      const row=make('div');if(selected)row.className='selected';
      for(const v of values)row.append(make('span',v));box.append(row);
    }
    addRow(['Available choice','Return','Information','Revision']);
    for(const [action,value,info,change] of rows)
      addRow([(action===e.action?'✓ ':'')+action,amount(value),amount(info),percent(change)],action===e.action);
  }
  return {mount,refresh,details,votes,routes,expand,get connections(){return connections},
          get visible(){return visible},get highlights(){return highlights},
          get paths(){return paths},get arrival(){return arrival},mint,blue,peach};
})();

'use strict';
// Live projection. Never infer propagation or timing from a dependency.
const globe=(()=>{
  const tau=2*Math.PI;
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  const empty=new Map();
  let yaw=.18,pitch=.18,spin=!reduced.matches,drag=null,dirty=true,last=0;
  let level=0,depths=new Map(),specialistsOnly=false,explicit=true,rings=[],tracing=false;
  let origin=[0,0],lastLayerKey='';
  const invalidate=()=>{dirty=true};
  const agentDepth=id=>depths.get(id)||0;
  const resetLevel=()=>{level=0;tracing=false};
  function fit(){
    zoom=1;pan=[0,0];yaw=.18;pitch=.18;invalidate();
  }
  function caption(p){
    const text=p.kind==='Input'?'Supporting input':'Network depth '+p.layer;
    return p.kind==='Specialist'?text+' · '+(p.agent?'Specialist depth ':'Visible specialist depth ')+agentDepth(p.id):text;
  }

  // Determine depth after all parents are present. A later definition may
  // replace an input placeholder in an older published graph.
  function index(nodes){
    depths=new Map();explicit=true;
    const mapped=new Map(),queue=[];
    for(const [id,n] of Object.entries(nodes)){
      const p={id,...n,children:[],remaining:n.parents.length,layer:n.kind==='Input'?0:1};
      mapped.set(id,p);
      if(!p.remaining)queue.push(p);
    }
    for(const p of mapped.values())for(const id of p.parents)mapped.get(id).children.push(p);
    for(const p of queue){
      locate(p,mapped.get(p.parents[0]));
      if(p.kind==='Specialist'){
        if(!p.agent)explicit=false;
        depths.set(p.id,p.agent?.depth??(1+Math.max(0,...p.parents.map(agentDepth))));
      }
      for(const child of p.children){
        child.layer=Math.max(child.layer,p.layer+1);
        if(!--child.remaining)queue.push(child);
      }
    }
    return mapped;
  }

  // Stable angular offsets group definitions around their first recorded
  // input, like the islands in the original globe. Only lines imply links.
  function locate(p,anchor){
    let h=2166136261;
    for(let i=0;i<p.id.length;i++)h=Math.imul(h^p.id.charCodeAt(i),16777619);
    function unit(){
      h=Math.imul(h^(h>>>16),0x7feb352d);
      h=Math.imul(h^(h>>>15),0x846ca68b);
      return ((h^(h>>>16))>>>0)/4294967296;
    }
    let lon=tau*unit(),lat=Math.asin(2*unit()-1);
    if(anchor){
      const direction=lon,offset=.57*Math.sqrt(unit());
      const north=Math.sin(anchor.lat),flat=Math.cos(anchor.lat);
      lat=Math.asin(north*Math.cos(offset)+flat*Math.sin(offset)*Math.cos(direction));
      lon=anchor.lon+Math.atan2(Math.sin(direction)*Math.sin(offset)*flat,
                               Math.cos(offset)-north*Math.sin(lat));
    }
    p.lat=lat;p.lon=lon;
  }
  function arrange(){
    const all=index(graph.nodes),family=filter.value,keep=new Set();
    specialistsOnly=family==='Specialist';
    const pending=[];
    if(tracing){
      if(picked&&!all.has(picked))picked=null;
      if(!picked)for(const v of agentView.routes(data.recent.at(-1))){
        if(all.has('expert/'+v.id))pending.push('expert/'+v.id);
      }
    }else for(const p of all.values()){
      if(p.kind==='Input'||(family&&family!==p.kind))continue;
      if(level&&level!==agentDepth(p.id))continue;
      pending.push(p.id);
    }
    if(picked&&all.has(picked))pending.push(picked);
    while(pending.length){
      const id=pending.pop();
      if(keep.has(id))continue;
      keep.add(id);pending.push(...all.get(id).parents);
    }
    byId=new Map();
    let maximum=1,count=0;
    for(const p of all.values()){
      if(!keep.has(p.id))continue;
      if(p.kind!=='Input')count++;
      p.children=p.children.filter(q=>keep.has(q.id));
      p.shell=specialistsOnly?agentDepth(p.id):p.layer;
      maximum=Math.max(maximum,p.shell);
      byId.set(p.id,p);
    }
    const radius=d=>.29+.71*d/(d+3)*(maximum+3)/maximum;
    rings=[];
    for(let d=1;d<=maximum;d++){
      if(d<=5||d===maximum||d===level)rings.push([d,radius(d)]);
    }
    for(const p of byId.values()){
      p.radius=radius(p.shell);
      p.x=p.radius*Math.cos(p.lat)*Math.sin(p.lon);
      p.y=p.radius*Math.sin(p.lat);
      p.z=p.radius*Math.cos(p.lat)*Math.cos(p.lon);
    }
    groupNodes();
    coverage();
    hovered=null;$('hover').hidden=true;
    set('scope',tracing&&!count&&!byId.size?'No specialists consulted on this choice':
        num(count)+' of '+num(graph.total)+' definitions · '+
        (tracing?num(byId.size-count)+' inputs':num(groups.length)+' groups')+
        ' · '+(specialistsOnly?'Specialist':'Network')+' depth '+(count?maximum:0));
    set('linkKey',tracing?'Recorded inputs':minimum===1?'All intergroup links':'Bundles of '+num(minimum)+'+ links');
    $('flowKey').classList.toggle('tracing',tracing);
    $('trace').setAttribute('aria-pressed',String(tracing));
    invalidate();
  }
  function layers(agents){
    const rows=new Map(),weighted=new Set();
    for(const e of data.recent||[]){
      for(const head of Object.values(e.mixture||{})){
        for(const [id,w] of head.votes)if(w>0)weighted.add('expert/'+id);
      }
    }
    for(const a of agents){
      const d=agentDepth(a.id);
      const row=rows.get(d)||[0,0];
      row[0]++;if(weighted.has(a.id))row[1]++;
      rows.set(d,row);
    }
    const list=[...rows].sort((a,b)=>a[0]-b[0]);
    const key=JSON.stringify([list,filter.value,level,explicit,data.mixture_mode,tracing]);
    if(key===lastLayerKey)return;
    lastLayerKey=key;
    set('layerLabel',explicit?'Specialist depth':'Depth from visible specialist links');
    set('layerLegend',data.mixture_mode==='shadow'?'Stored · shadow weight in last 36 events':'Stored · weighted in last 36 events');
    const box=$('layerButtons');box.replaceChildren();
    const button=(title,d)=>{
      const b=make('button',title);
      b.type='button';
      b.setAttribute('aria-pressed',String(!tracing&&d===level&&(!d?!filter.value:specialistsOnly)));
      b.onclick=()=>{
        tracing=false;
        level=level===d?0:d;
        filter.value=level?'Specialist':'';
        picked=hovered=null;fit();arrange();agentView.refresh();
      };
      box.append(b);return b;
    };
    button('Whole network',0);
    for(const [d,[n,w]] of list){
      const b=button('',d);
      b.append(make('strong','L'+d),document.createTextNode(num(n)+' · '),make('em',num(w)));
      b.title='Show '+num(n)+' specialists at depth '+d+' and their dependencies. '+num(w)+
        ' had a nonzero forecast weight in the latest 36 events.';
    }
    if(!list.length)box.append(make('small','No specialists yet'));
  }
  // Compress dependency depths into four visual shells. Spatial cells limit
  // idle geometry while retaining every address for inspection and firing.
  const shells=Neural.defaults();
  let groups=[],camera=null,scenes=[],turns=0,bundles=[],minimum=1;
  const shellFor=d=>d===0?0:d<=2?1:d<=5?2:3;
  function groupNodes(){
    camera=null;groups=[];scenes=[];bundles=[];
    if(tracing)return;
    const bins=new Map();
    for(const p of byId.values()){
      const L=p.band=shellFor(p.shell);
      // Contract each angular neighborhood around its anchor to leave gaps.
      const step=tau/5,lon=p.lon+.25*L;
      const anchor=Math.round(lon/step)*step;
      const lat=.52*p.lat+Math.sign(p.lat)*(.24+.1*Math.sin(3*anchor+L));
      p.v=Neural.vector(lat*180/Math.PI,(anchor+.53*(lon-anchor)+.12*Math.sin(8*lat+anchor))*180/Math.PI);
      const [x,y,z]=p.v;
      const k=L*100000+Math.round(x*7)*400+Math.round(y*7)*20+Math.round(z*7);
      if(!bins.has(k))bins.set(k,{band:L,index:bins.size,v:[0,0,0],members:[],extent:0});
      const g=p.group=bins.get(k);
      g.members.push(p);
      g.v[0]+=x;g.v[1]+=y;g.v[2]+=z;
    }
    groups=[...bins.values()];
    for(const g of groups){
      const norm=Math.hypot(...g.v);
      g.v=g.v.map(x=>x/norm);
      g.size=Math.min(2,.45+.2*Math.log2(g.members.length));
      for(const {v} of g.members){
        g.extent=Math.max(g.extent,(v[0]-g.v[0])**2+(v[1]-g.v[1])**2+(v[2]-g.v[2])**2);
      }
    }
    // Combine parallel dependencies. A link inside one group is represented
    // by its sheet until the user selects a member or opens Trace inputs.
    const pairs=new Map();
    for(const p of byId.values())for(const id of p.parents){
      const a=byId.get(id).group,b=p.group;
      if(a===b)continue;
      const key=a.index*groups.length+b.index;
      if(!pairs.has(key))pairs.set(key,{a,b,count:0});
      pairs.get(key).count++;
    }
    // Keep all ties at the cutoff. Individual links remain available on
    // inspection and in the per-decision overlay, regardless of density.
    minimum=1;
    if(pairs.size>1800){
      const counts=Array.from(pairs.values(),pair=>pair.count).sort((a,b)=>b-a);
      minimum=counts[1800]+1;
    }
    for(const pair of pairs.values()){
      if(pair.count<minimum)continue;
      const weight=Math.min(7,Math.floor(Math.log2(pair.count)));
      (bundles[weight]??=[]).push(pair);
    }
    scenes=shells.map(l=>Neural.build(l,groups.filter(g=>g.band===l.id),{studio:false}));
  }
  function structure(c,cursor){
    c.save();c.globalCompositeOperation='lighter';
    for(const g of groups)project(g);
    // Faint, stationary links show structure. Brightness encodes multiplicity.
    bundles.forEach((pairs,weight)=>{
      c.beginPath();
      for(const {a,b} of pairs)segment(c,a,b);
      c.strokeStyle='#ffa322';c.lineWidth=.55+.12*weight;
      c.globalAlpha=(cursor?.24:1)*(.11+.04*weight);
      c.stroke();
    });
    for(const g of groups){
      const n=Math.log2(1+g.members.length);
      c.fillStyle=shells[g.band].color;
      c.globalAlpha=(cursor?.26:1)*(g.front>0?.9:.5);
      dot(c,g.screenX,g.screenY,.55+.22*n);
      if(!g.band)Neural.glow(c,g.screenX,g.screenY,4+2*n,'#ffb52e',.1+.075*n);
    }
    const p=byId.get(cursor);
    if(p){
      project(p);
      c.beginPath();
      for(const id of p.parents){
        const a=byId.get(id);project(a);segment(c,a,p);
      }
      c.strokeStyle='#ffda80';c.lineWidth=1.6;c.globalAlpha=.9;c.stroke();
    }
    c.restore();
  }
  function project(p){
    const {ct,st,cp,sp,r}=camera;
    if(!tracing){
      [p.screenX,p.screenY,p.front]=camera.cams.get(p.band).project(p.v,shells[p.band].r);
      return;
    }
    const forward=p.z*ct-p.x*st;
    p.side=p.x*ct+p.z*st;p.up=p.y*cp-forward*sp;
    p.front=p.y*sp+forward*cp;
    p.screenX=origin[0]+p.side*r;p.screenY=origin[1]-p.up*r;
  }

  const flashes=new Map(),decisions=[],whiteTime=420,fadeTime=2400;
  let latest=null;
  function coverage(){
    if(!latest){set('reportCoverage','No reported decision');return}
    let visible=0,missing=0;
    for(const id of latest.ids){
      if(byId.has(id))visible++;
      else if(!Object.hasOwn(graph.nodes,id))missing++;
    }
    const hidden=latest.ids.size-visible-missing;
    set('reportCoverage','Decision '+num(latest.number)+' · '+num(visible)+'/'+num(latest.ids.size)+' reported IDs in view'+
        (hidden?' · '+num(hidden)+' filtered':'')+(missing?' · '+num(missing)+' outside graph':''));
  }
  function observe(d){
    // Reconstruct the short display window from the feed's actual wall times.
    // Polling, reloading, changing filters and resuming cannot replay old events.
    flashes.clear();decisions.length=0;latest=null;
    const now=performance.now();
    for(const e of d.recent){
      if(e.number==null||!Number.isFinite(e.at))continue;
      const ids=new Set(e.active||[]);
      const time=updated-1000*Math.max(0,d.updated-e.at);
      latest={number:e.number,ids,time};
      if(now-time>=whiteTime+fadeTime)continue;
      decisions.push(latest);
      for(const id of ids)flashes.set(id,latest);
    }
    coverage();invalidate();
  }
  function intensity(age){
    const u=Math.max(0,Math.min(1,(age-whiteTime)/fadeTime));
    return 1-u*u*(3-2*u);
  }
  function activity(c,t){
    // Never join two reports across decisions, even when their fades overlap.
    // Consultations (including zero-weight votes) are part of the active sample.
    c.save();
    c.strokeStyle='#ffe384';c.lineWidth=1.6;
    for(const {ids,time} of decisions){
      if(t-time>=whiteTime+fadeTime)continue;
      c.beginPath();
      for(const id of ids){
        const p=byId.get(id);
        if(!p)continue;
        for(const parent of p.parents){
          if(!ids.has(parent))continue;
          const a=byId.get(parent);
          project(a);project(p);segment(c,a,p);
        }
      }
      c.globalAlpha=.9*intensity(t-time);c.stroke();
    }
    // Keep the last published sample inspectable even on a paused history.
    c.strokeStyle='#fff';c.lineWidth=1.15;c.globalAlpha=.95;c.beginPath();
    for(const id of latest?.ids||[]){
      const p=byId.get(id);
      if(!p)continue;
      project(p);
      c.moveTo(p.screenX+4,p.screenY);c.arc(p.screenX,p.screenY,4,0,tau);
    }
    c.stroke();
    for(const [id,{time}] of flashes){
      const age=t-time;
      if(age>=whiteTime+fadeTime){flashes.delete(id);continue}
      const p=byId.get(id);
      if(!p)continue;
      project(p);
      const light=intensity(age),size=1.6+2*light;
      c.fillStyle=tracing?colors[p.kind]:shells[p.band].color;c.globalAlpha=.24*light;
      dot(c,p.screenX,p.screenY,size*2.6);
      c.globalAlpha=light;dot(c,p.screenX,p.screenY,size);
      c.fillStyle='#fff';c.globalAlpha=light**3;dot(c,p.screenX,p.screenY,size);
    }
    c.restore();
  }
  function dot(c,x,y,r){
    c.beginPath();c.arc(x,y,r,0,tau);c.fill();
  }
  function shellGuides(c,r,w){
    c.save();c.lineWidth=.9;
    let labelY=Infinity;
    for(const [d,f] of rings){
      const size=r*f;
      c.strokeStyle=specialistsOnly?'#f9b267':'#f1c18b';
      c.globalAlpha=level===d?.68:.21;
      c.beginPath();c.arc(...origin,size,0,tau);c.stroke();
      if(d<6){
        c.globalAlpha=.13;c.setLineDash([size*.54,size*.16]);
        c.beginPath();
        c.ellipse(...origin,size,Math.max(.1,size*(.12+.10*Math.abs(Math.sin(pitch+d)))),
                  d*1.31+pitch,0,tau);
        c.stroke();c.setLineDash([]);
      }
      if(w>530&&zoom===1&&d<=5){
        const py=origin[1]-size*.72,px=origin[0]+size*.694;
        const tx=Math.min(w-68,origin[0]+r+20);
        labelY=Math.min(labelY-15,py);
        c.globalAlpha=.32;c.beginPath();c.moveTo(px,py);c.lineTo(tx-22,py);c.lineTo(tx,labelY);c.stroke();
        c.globalAlpha=.85;c.fillStyle=c.strokeStyle;c.font='11px monospace';
        c.textAlign='left';c.textBaseline='middle';c.fillText((specialistsOnly?'L':'D')+d,tx+6,labelY);
      }
    }
    c.restore();
  }
  function segment(c,a,b){
    c.moveTo(a.screenX,a.screenY);c.lineTo(b.screenX,b.screenY);
  }
  function connections(c,cursor,trace){
    const focus=[],links=[];
    c.beginPath();
    for(const b of byId.values())for(const id of b.parents){
      const a=byId.get(id);
      if(cursor&&(cursor===a.id||cursor===b.id))focus.push([a,b]);
      else if(trace.has(a.id)&&trace.has(b.id))links.push([a,b]);
      else segment(c,a,b);
    }
    c.strokeStyle='#9fbadc';c.lineWidth=1.35;
    c.globalAlpha=cursor?.04:.65;c.stroke();
    for(const [pairs,color] of [[links,agentView.peach],[focus,'#edffff']]){
      c.globalAlpha=.82;c.lineWidth=1.6;c.strokeStyle=color;c.beginPath();
      for(const [a,b] of pairs)segment(c,a,b);
      c.stroke();
    }
  }
  function landmarks(c,high,cursor,trace,paths,r,w,h){
    const labels=[],slots=[];
    c.textAlign='left';c.textBaseline='middle';c.font='bold 11px monospace';
    for(const p of high){
      const x=p.screenX,y=p.screenY,vote=paths.get(p.id),pickedHere=p.id===cursor;
      const color=vote?.head==='signal'?'#cca4ff':vote?(vote.weight>0&&data.mixture_mode==='active'?agentView.mint:agentView.blue):
        p.kind==='Input'?'#92a9bb':colors[p.kind];
      const size=Math.max(r+.5,pickedHere?6:vote?5:tracing?3.4:2);
      c.fillStyle=color;c.globalAlpha=cursor&&!pickedHere&&!vote&&!trace.has(p.id)?.45:1;
      if(p.kind==='Input')c.fillRect(x-size,y-size,2*size,2*size);
      else dot(c,x,y,size);
      if(pickedHere||vote){
        c.lineWidth=pickedHere?2:vote?1.4:.8;
        c.strokeStyle=pickedHere?'#fff':vote?color:'#e7ffffaa';
        c.beginPath();c.arc(x,y,size+(pickedHere||vote?2.8:1.5),0,tau);c.stroke();
      }
      if(pickedHere||vote||tracing&&high.length<=24)labels.push([p,color,pickedHere,!!vote]);
    }
    // Suppress overlapping labels only. The full list is in the inspector.
    labels.sort((a,b)=>Number(b[2])-Number(a[2])||Number(b[3])-Number(a[3]));
    for(const [p,color,selected] of labels){
      const title=p.kind==='Specialist'?p.label.split(' · ')[0]:p.label.slice(0,23);
      const width=c.measureText(title).width+10;
      const x=p.screenX,y=p.screenY;
      for(const [left,top] of [[x+11,y-9],[x-width-11,y-9],[x-width/2,y-31],[x-width/2,y+13],
                                [x-width/2,y-52],[x-width/2,y+34]]){
        const right=left+width,bottom=top+18;
        if(left<1||right>w-1||top<1||bottom>h-1)continue;
        if(slots.some(([l,t,r,b])=>left<r&&right>l&&top<b&&bottom>t))continue;
        slots.push([left,top,right,bottom]);
        c.globalAlpha=.95;c.fillStyle='#091420';c.fillRect(left,top,width,18);
        c.fillStyle=selected?'#fff':color;c.fillText(title,left+5,top+9);break;
      }
    }
  }

  let onScreen=true,displayTime=0;
  function draw(t){
    requestAnimationFrame(draw);
    if(!onScreen||document.hidden||!graph||!data||data.status==='locked')return;
    const live=data.status==='running'&&!held&&!offline&&t-updated<16000;
    const rotating=spin&&live&&!drag&&!hovered&&!picked;
    if(!dirty&&(t-last<42||(!rotating&&(held||!flashes.size))))return;
    if(rotating){
      if(tracing)yaw+=.00010*Math.min(80,t-last);
      else turns+=Math.min(100,t-last)/1000;
    }
    if(!held)displayTime=t;
    last=t;dirty=false;
    const [c,w,height]=ctx(canvas),h=height-$('key').offsetHeight;
    if(h<=0||w<=0)return;
    origin=[w*.5+pan[0],h*.5+pan[1]+9];
    const r=Math.max(20,Math.min(w*.45,(h-45)*.5))*zoom;
    camera={r,ct:Math.cos(yaw),st:Math.sin(yaw),cp:Math.cos(pitch),sp:Math.sin(pitch)};
    const cursor=hovered||picked,trace=tracing&&agentView.visible?agentView.highlights:empty;
    const paths=tracing&&agentView.visible?agentView.connections:empty;
    c.save();c.beginPath();c.rect(0,0,w,h);c.clip();
    if(tracing)shellGuides(c,r,w);
    else{
      camera.cams=new Map(shells.map(l=>[l.id,Neural.camera(l,turns,yaw,pitch,r/3.5,...origin)]));
      Neural.render(c,scenes,camera.cams,...origin,r/3.5);
      structure(c,cursor);
      Neural.frame(c,w,h);
    }
    const high=tracing?[...byId.values()]:[byId.get(cursor)].filter(Boolean);
    for(const p of high)project(p);
    if(tracing)connections(c,cursor,trace);
    landmarks(c,high,cursor,trace,paths,2,w,h);
    activity(c,displayTime);
    c.restore();
  }

  function nearest(x,y){
    if(!camera)return null;
    let best=null,distance=12*12;
    function consider(p){
      if(!p)return;
      project(p);
      const d=(p.screenX-x)**2+(p.screenY-y)**2;
      if(d<distance){best=p.id;distance=d}
    }
    for(const id of latest?.ids||[])consider(byId.get(id));
    for(const id of flashes.keys())consider(byId.get(id));
    if(best)return best;
    if(tracing)for(const p of byId.values())consider(p);
    else for(const g of groups){
      // Orthographic projection cannot increase a group's bounding radius.
      project(g);
      const dx=g.screenX-x,dy=g.screenY-y;
      if(dx*dx+dy*dy>(12+camera.r*Math.sqrt(g.extent))**2)continue;
      for(const p of g.members)consider(p);
    }
    return best;
  }
  function clearHover(){
    hovered=null;$('hover').hidden=true;invalidate();
  }
  function turn(dx,dy){
    yaw+=dx;pitch=Math.max(-1.55,Math.min(1.55,pitch+dy));clearHover();
  }
  function scale(f,x=origin[0],y=origin[1]){
    const next=Math.max(.45,Math.min(14,zoom*f)),k=next/zoom;
    pan[0]+=(origin[0]-x)*(k-1);pan[1]+=(origin[1]-y)*(k-1);
    zoom=next;clearHover();
  }
  function rotation(value){
    spin=value;
    $('spin').setAttribute('aria-pressed',String(spin));
    $('spin').title='Automatic rotation pauses when held, stopped or inspecting a point';
    invalidate();
  }
  function mount(){
    rotation(spin);
    $('spin').onclick=()=>rotation(!spin);
    reduced.addEventListener('change',()=>rotation(!reduced.matches));
    $('plus').onclick=()=>scale(1.32);
    $('minus').onclick=()=>scale(1/1.32);
    $('trace').onclick=()=>{
      tracing=!tracing;level=0;filter.value='';
      fit();arrange();agentView.refresh();
    };
    canvas.addEventListener('wheel',e=>{
      e.preventDefault();scale(e.deltaY<0?1.13:1/1.13,e.offsetX,e.offsetY);
    },{passive:false});
    canvas.onkeydown=e=>{
      const actions={ArrowLeft:()=>turn(-.14,0),ArrowRight:()=>turn(.14,0),
        ArrowUp:()=>turn(0,-.14),ArrowDown:()=>turn(0,.14),
        '+':()=>scale(1.32),'=':()=>scale(1.32),'-':()=>scale(1/1.32),Home:fit};
      if(Object.hasOwn(actions,e.key)){e.preventDefault();actions[e.key]()}
    };
    canvas.onpointerdown=e=>{
      if(!e.isPrimary||e.button!==0)return;
      canvas.setPointerCapture(e.pointerId);clearHover();
      drag={x:e.offsetX,y:e.offsetY,moved:false,pan:e.shiftKey,id:e.pointerId};
    };
    canvas.onpointermove=e=>{
      if(!e.isPrimary)return;
      const x=e.offsetX,y=e.offsetY;
      if(drag){
        const dx=x-drag.x,dy=y-drag.y;
        if(!drag.moved&&Math.hypot(dx,dy)<4)return;
        drag.moved=true;drag.x=x;drag.y=y;
        if(drag.pan){pan[0]+=dx;pan[1]+=dy;invalidate()}
        else turn(dx*.008,dy*.008);
        return;
      }
      if(e.pointerType==='touch')return;
      const id=nearest(x,y);
      if(id!==hovered)invalidate();
      hovered=id;
      const p=byId.get(id),tip=$('hover');tip.hidden=!p;
      if(!p)return;
      set('hover',p.label+' · '+caption(p)+(p.group?' · '+num(p.group.members.length)+' grouped':'')+(latest?.ids.has(id)?' · Decision '+num(latest.number):flashes.has(id)?' · Decision '+num(flashes.get(id).number):''));
      tip.style.left=Math.max(1,Math.min(x+12,canvas.clientWidth-tip.offsetWidth-2))+'px';
      tip.style.top=Math.max(2,y-tip.offsetHeight-10)+'px';
    };
    canvas.onpointerleave=clearHover;
    canvas.onpointerup=e=>{
      if(!drag||drag.id!==e.pointerId)return;
      if(!drag.moved)selectNode(nearest(e.offsetX,e.offsetY));
      drag=null;invalidate();
    };
    canvas.onlostpointercapture=e=>{if(drag?.id===e.pointerId){drag=null;invalidate()}};
    new IntersectionObserver(([entry])=>{
      onScreen=entry.isIntersecting;
      if(onScreen)invalidate();
    }).observe(canvas);
    const observer=new ResizeObserver(invalidate);
    observer.observe(canvas);observer.observe($('key'));
  }
  return {arrange,observe,caption,draw,fit,invalidate,layers,mount,resetLevel,agentDepth,
          get level(){return level},get tracing(){return tracing}};
})();

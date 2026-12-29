'use strict';
const $=id=>document.getElementById(id),canvas=$('view'),ctx=canvas.getContext('2d');
const {defaults,angles,vector,camera}=Neural;
const D=Math.PI/180,wrap=a=>((a%360+540)%360)-180;
const initial=()=>({layers:defaults(),nodes:Object.create(null),groups:Object.create(null),saved:Object.create(null)});
let cfg=initial(),seed=7,previous='',pulses=[],dirty=true;
const rnd=()=>(seed=seed*16807%2147483647)/2147483647;
const selected=new Set();
function requireValue(ok,message){if(!ok)throw Error(message)}
function name(s){
  requireValue(['string','number'].includes(typeof s)&&/^\w+$/.test(s)&&!Object.hasOwn(Object.prototype,s),'Invalid name '+s);
  return String(s);
}
function layer(id){
  const l=cfg.layers.find(l=>l.id===id);
  requireValue(l,'Unknown layer '+id);
  return l;
}
function coord(at){
  if(typeof at==='string')at=JSON.parse(at);
  requireValue(Array.isArray(at)&&[3,4].includes(at.length)&&at.every(Number.isFinite),'Invalid coordinate');
  layer(at[0]);
  if(at.length===4)return [at[0],...angles(at.slice(1))];
  requireValue(Math.abs(at[1])<=90,'Latitude outside ±90');
  return [at[0],at[1],wrap(at[2])];
}
function style(o){
  const out={};
  if(o.color!==undefined){
    requireValue(/^#[0-9a-f]{6}$/i.test(o.color),'Use #rrggbb');
    out.color=o.color;
  }
  if(o.size!==undefined){
    requireValue(Number.isFinite(o.size)&&o.size>0&&o.size<=30,'Invalid dot size');
    out.size=o.size;
  }
  return out;
}
function node(id,o){
  cfg.nodes[id]={at:coord(o.at),size:1.5,...style(o)};
}
function cluster(id,o){
  const [L,lat,lon]=coord(o.at),size=o.size??18,count=o.count??150;
  requireValue(Number.isInteger(count)&&count>0&&count<=600&&size>0&&size<=180,'Invalid cluster size or count');
  const names=[];
  for(let i=0;i<count;i++){
    const q=Math.sqrt(rnd()),a=rnd()*2*Math.PI,d=size*D*q*(1+.45*Math.sin(3*a+lon)+.25*Math.sin(7*a+lat)),p=lat*D;
    const y=Math.asin(Math.sin(p)*Math.cos(d)+Math.cos(p)*Math.sin(d)*Math.cos(a));
    const x=lon*D+Math.atan2(Math.sin(a)*Math.sin(d)*Math.cos(p),Math.cos(d)-Math.sin(p)*Math.sin(y));
    const key=id.toUpperCase()+'_'+i;
    names.push(key);
    node(key,{at:[L,+(y/D).toFixed(2),+wrap(x/D).toFixed(2)],size:+(.4+rnd()*.6).toFixed(2),color:o.color});
  }
  cfg.groups[id]=names;
}
for(let L=0;L<4;L++)for(let i=0;i<(L?4+L:10);i++){
  cluster('m'+L+'_'+i,{at:[L,Math.asin(rnd()*1.8-.9)/D,rnd()*360-180],size:L?11+rnd()*18:40,count:L?90+L*30:70});
}
for(const [id,at] of Object.entries({A:[0,20,0],B:[1,15,35],C:[1,-30,-60],H:[2,40,-20],F:[2,-10,50],G:[3,25,75],K:[3,-35,20]}))node(id,{at,color:'#ffffff',size:2});
cfg.groups.cortex=['F','G','K'];

function members(t){
  if(Array.isArray(t)||String(t).startsWith('[')){
    const at=coord(t),id=JSON.stringify(at);
    if(!cfg.nodes[id]){node(id,{at,color:'#fff5bb'});dirty=true}
    return [id];
  }
  const key=name(t).toLowerCase(),id=key.toUpperCase();
  if(cfg.groups[key])return cfg.groups[key];
  if(cfg.nodes[id])return [id];
  if(key==='core'||/^(layer)?\d+$/.test(key)){
    const L=layer(key==='core'?0:Number(key.replace('layer',''))).id;
    return Object.keys(cfg.nodes).filter(k=>cfg.nodes[k].at[0]===L);
  }
  throw Error('Unknown node or group '+t);
}
function edit(o){
  switch(o.op){
    case 'layer':{
      requireValue(Number.isInteger(o.id)&&o.id>=0,'Invalid layer ID');
      const old=cfg.layers.find(l=>l.id===o.id);
      const l={id:o.id,r:4.4,speed:.03,tilt:0,color:'#d9a441',...old};
      for(const k of ['r','speed','tilt'])if(o[k]!==undefined)l[k]=o[k];
      if(o.color!==undefined)l.color=style(o).color;
      requireValue([l.r,l.speed,l.tilt].every(Number.isFinite)&&l.r>0,'Invalid layer');
      if(old)Object.assign(old,l);else cfg.layers.push(l);
      break;
    }
    case 'node':node(name(o.id).toUpperCase(),o);break;
    case 'set':{
      const props=style(o);
      for(const id of members(o.target))Object.assign(cfg.nodes[id],props);
      break;
    }
    case 'group':cfg.groups[name(o.name).toLowerCase()]=[...new Set(o.members.flatMap(members))];break;
    case 'cluster':cluster(name(o.name).toLowerCase(),o);break;
    case 'move':{
      const ids=members(o.target),origin=cfg.nodes[ids[0]].at;
      const delta=o.to?coord(o.to).map((v,i)=>v-origin[i]):o.by;
      requireValue(Array.isArray(delta)&&[2,3].includes(delta.length)&&delta.every(Number.isFinite),'Expected [layer,]lat,lon');
      const [dl,dy,dx]=delta.length===2?[0,...delta]:delta;
      const moved=ids.map(id=>{
        const [l,y,x]=cfg.nodes[id].at;
        return [layer(l+dl).id,Math.max(-90,Math.min(90,y+dy)),wrap(x+dx)];
      });
      ids.forEach((id,i)=>cfg.nodes[id].at=moved[i]);break;
    }
    case 'remove':{
      for(const id of members(o.target)){delete cfg.nodes[id];selected.delete(id)}
      delete cfg.groups[String(o.target).toLowerCase()];
      for(const key in cfg.groups)cfg.groups[key]=cfg.groups[key].filter(id=>cfg.nodes[id]);
      break;
    }
    case 'load':{
      const old=cfg,d=o.data;
      try{
        cfg=initial();cfg.layers=[];
        for(const l of d.layers)edit({...l,op:'layer'});
        requireValue(cfg.layers.length,'Missing layers');
        for(const [id,n] of Object.entries(d.nodes))node(id.startsWith('[')?id:name(id).toUpperCase(),n);
        for(const [key,ids] of Object.entries(d.groups||{})){
          requireValue(Array.isArray(ids)&&ids.every(id=>cfg.nodes[id]),'Unknown group member');
          cfg.groups[name(key).toLowerCase()]=[...new Set(ids)];
        }
        for(const [k,v] of Object.entries(d.saved||{}))cfg.saved[name(k)]=String(v);
      }catch(e){cfg=old;throw e}
      selected.clear();pulses=[];previous='';break;
    }
    default:throw Error('Unknown operation '+o.op);
  }
  dirty=true;
}
function parseEdit(s){
  const [,op,target,tail]=s.match(/^(\w+)\s+(\[[^\]]+\]|\w+)\s*(.*)$/)||[];
  const o={op,target,id:op==='layer'?Number(target):target,name:target};
  for(const [,key,val] of tail.matchAll(/(color|size|count|r|speed|tilt)=([^\s]+)/g))o[key]=key==='color'?val:Number(val);
  if(op==='node'||op==='cluster')o.at=tail.match(/\[[^\]]+\]/)?.[0];
  if(op==='group')o.members=tail.replace(/^=\s*/,'').match(/\[[^\]]+\]|\w+/g);
  if(op==='move'){
    if(tail.startsWith('to '))o.to=tail.slice(3);
    else if(tail.startsWith('by '))o.by=tail.slice(3).split(',').map(Number);
  }
  edit(o);
}

const token=t=>Array.isArray(t)?JSON.stringify(t):name(t);
function tree(obj,root=false){
  return Object.entries(obj).map(([k,v])=>token(k)+(v&&Object.keys(v).length?'->('+tree(v)+')':'')).join(root?';':',');
}
function fire(text){
  const assignment=text.match(/^(\w+)\s*=\s*(.*)$/);
  const path=(assignment?assignment[2]:text).replace(/\$(\w+)/g,(_,id)=>{
    requireValue(cfg.saved[id],'No sequence '+id);return cfg.saved[id];
  }).replace(/\bprev\b/g,()=>{requireValue(previous,'No previous command');return previous});
  requireValue(path.length<65536,'Path too long');
  const tokens=path.match(/->|[();,]|\[[^\]]*\]|\w+|\S/g)||[],edges=[];
  let i=0;
  const take=t=>tokens[i]===t&&++i;
  function item(){
    if(take('(')){
      const start=[],end=[];
      do{const part=chain(true);start.push(...part.start);end.push(...part.end)}while(take(',')||take(';'));
      requireValue(take(')'),'Missing )');
      return {start,end};
    }
    requireValue(i<tokens.length,'Missing endpoint');
    const all=members(tokens[i++]);
    requireValue(all.length,'Empty group');
    const ids=all.length<=12?all:Array.from({length:12},(_,j)=>all[Math.floor(j*all.length/12)]);
    return {start:ids,end:ids};
  }
  function term(inner){
    const part=item();
    while(!inner&&take(',')){
      const next=item();
      part.start=part.start.concat(next.start);part.end=part.end.concat(next.end);
    }
    return part;
  }
  function chain(inner){
    let {start,end}=term(inner);
    while(take('->')){
      const next=term(inner);
      requireValue(edges.length+end.length*next.start.length<=4096,'Too many hops');
      for(const a of end)for(const b of next.start)if(a!==b)edges.push([a,b]);
      end=next.end;
    }
    return {start,end};
  }
  while(i<tokens.length){
    if(take(';'))continue;
    chain(false);requireValue(i===tokens.length||take(';'),'Unexpected token '+tokens[i]);
  }
  requireValue(edges.length,'Expected a pathway');
  // Breadth-first arrival times also handle convergence and cyclic paths.
  const starts=new Map(),out=new Map(),dest=new Set();
  for(const [a,b] of edges){
    if(!out.has(a))out.set(a,[]);
    out.get(a).push(b);dest.add(b);
  }
  function visit(queue){
    for(const a of queue)starts.set(a,0);
    for(const a of queue)for(const b of out.get(a)||[])if(!starts.has(b)){
      starts.set(b,starts.get(a)+1);queue.push(b);
    }
  }
  visit([...out.keys()].filter(id=>!dest.has(id)));
  for(const id of out.keys())if(!starts.has(id))visit([id]);
  const now=performance.now()/1000;
  edges.forEach(([a,b],index)=>pulses.push({a,b,start:now+starts.get(a),index}));
  if(assignment)cfg.saved[name(assignment[1])]=path;
  if(!$('auto').checked)previous=path;
  return edges.length;
}
function command(op){
  if(typeof op==='string'){
    const paths=[];
    for(const line of op.split(/\n/).map(x=>x.trim()).filter(Boolean)){
      if(/^(node|set|group|move|cluster|layer|remove)\s/.test(line))parseEdit(line);
      else paths.push(line);
    }
    return paths.length?fire(paths.join(';')):0;
  }
  if(op.op!=='fire'){edit(op);return 0}
  return fire(op.path|| (op.edges?op.edges.map(([a,b])=>token(a)+'->'+token(b)).join(';'):tree(op.tree,true)));
}
function send(message){
  $('auto').checked=false;
  if(demo){pulses=[];demo=false}
  const results=[].concat(message?.ops??message).map(op=>{
    try{return {ok:true,fired:command(op)}}catch(e){return {ok:false,error:e.message}}
  });
  const fired=results.reduce((s,r)=>s+(r.fired||0),0);
  $('msg').textContent=results.find(r=>!r.ok)?.error||(fired?'Firing '+fired+' connections':'Updated');
  return results;
}
function run(text){
  try{
    const t=text.trim();
    return send(t.startsWith('{')?JSON.parse(t):t)[0];
  }catch(e){$('msg').textContent=e.message;return {ok:false,error:e.message}}
}
window.brain={send,run,data:()=>structuredClone(cfg),load:data=>send({ops:[{op:'load',data}]})[0]};

let demo=true,time=0,prev=0,next=0,zoom=1,yaw=0,pitch=.18,grab=null,scenes=[],cams=new Map();
let points=[],positions=new Map(),pinch=0;
const pointers=new Map();
const tint=id=>cfg.nodes[id].color||layer(cfg.nodes[id].at[0]).color;
function rebuild(){
  const perLayer=new Map(cfg.layers.map(l=>[l.id,[]]));
  points=Object.entries(cfg.nodes).map(([id,n])=>{
    const [L,lat,lon]=n.at;
    const p={id,L,v:vector(lat,lon),color:selected.has(id)?'#67eaff':tint(id),size:n.size};
    perLayer.get(L).push(p);
    return p;
  });
  scenes=cfg.layers.map(l=>Neural.build(l,perLayer.get(l.id)));
  const ids=[...selected];
  $('sel').textContent=ids.length===1?ids[0]+'  ['+cfg.nodes[ids[0]].at.map(x=>+x.toFixed(2)).join(', ')+']':
    ids.length?ids.length+' points selected':'Click a cluster, then click again for one dot. Shift adds to the selection. Drag to move.';
  if(ids.length){$('col').value=tint(ids[0]);$('size').value=cfg.nodes[ids[0]].size}
  $('stats').textContent=cfg.layers.length+' LAYERS  /  '+points.length.toLocaleString()+' DOTS';
  dirty=false;
}
function draw(ms){
  requestAnimationFrame(draw);
  if(!dirty&&ms-prev<32)return;
  const w=canvas.clientWidth,h=canvas.clientHeight,dpr=Math.min(devicePixelRatio,1.5);
  if(!w||!h)return;
  if(dirty)rebuild();
  if($('spin').checked&&!pointers.size)time+=Math.min(.1,(ms-prev)/1000);
  prev=ms;
  if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){
    canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
  }
  ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);
  const r=Math.min(w*.44,h*.416)*zoom/Math.max(...cfg.layers.map(l=>l.r));
  cams=new Map(cfg.layers.map(l=>[l.id,camera(l,time,yaw,pitch,r,w/2,h/2)]));
  Neural.render(ctx,scenes,cams,w/2,h/2,r);
  const now=ms/1000;
  if($('auto').checked&&now>next){
    demo=true;next=now+4;
    try{fire('A->(B->(H,C),F->(G,K))')}catch{$('auto').checked=false}
  }
  $('mode').textContent=$('auto').checked?'DEMO  /  AUTO':'STUDIO  /  MANUAL';
  positions.clear();
  const radii=new Map(cfg.layers.map(l=>[l.id,l.r]));
  for(const p of points){
    const pos=cams.get(p.L).project(p.v,radii.get(p.L));
    positions.set(p.id,pos);
    const [x,y,z]=pos;
    const label=/^[A-Z][A-Z0-9]{0,5}$/.test(p.id),active=selected.has(p.id)&&selected.size<24;
    const size=p.size*(active?3:label?2:.9);
    if(label||active)Neural.glow(ctx,x,y,15,p.color,.9);
    ctx.globalAlpha=label||active?1:z>0?.78:.33;
    ctx.fillStyle=p.color;ctx.beginPath();ctx.arc(x,y,size,0,Math.PI*2);ctx.fill();
    if(label){
      ctx.font='bold 13px monospace';ctx.fillStyle='#1a0b01';ctx.fillRect(x+6,y-21,9*p.id.length+8,18);
      ctx.fillStyle='#fff2c5';ctx.fillText(p.id,x+10,y-8);
    }
  }
  ctx.globalAlpha=1;
  pulses=pulses.filter(({a,b,start,index})=>{
    if(!positions.has(a)||!positions.has(b)||now-start>2.8)return false;
    Neural.signal(ctx,positions.get(a),positions.get(b),now-start,index,'#ffbf42');
    return true;
  });
  Neural.frame(ctx,w,h);
}
const limit=v=>Math.max(.4,Math.min(5,v));
canvas.onpointerdown=e=>{
  canvas.setPointerCapture(e.pointerId);
  pointers.set(e.pointerId,e);
  if(pointers.size>1){pinch=0;grab=null;return}
  let best=16,id;
  for(const [k,[x,y,z]] of positions){
    const d=Math.hypot(x-e.offsetX,y-e.offsetY)+(z<0?2:0)-(/^[A-Z][A-Z0-9]{0,5}$/.test(k)?4:0);
    if(d<best){best=d;id=k}
  }
  const again=selected.has(id);
  grab={id,again,moved:0,back:id&&positions.get(id)[2]<0};
  if(!again&&!e.shiftKey)selected.clear();
  if(id&&!again){
    const group=!e.altKey&&Object.values(cfg.groups).reverse().find(ids=>ids.includes(id));
    for(const key of group||[id])selected.add(key);
  }
  dirty=true;
};
canvas.onpointermove=e=>{
  const o=pointers.get(e.pointerId);
  if(!o)return;
  pointers.set(e.pointerId,e);
  if(pointers.size===2){
    const [a,b]=pointers.values(),d=Math.hypot(a.clientX-b.clientX,a.clientY-b.clientY);
    if(pinch)zoom=limit(zoom*d/pinch);
    pinch=d;return;
  }
  if(!grab)return;
  const dx=e.clientX-o.clientX,dy=e.clientY-o.clientY;
  grab.moved+=Math.hypot(dx,dy);
  if(!grab.id){yaw+=dx*.007;pitch=Math.max(-1.55,Math.min(1.55,pitch+dy*.007));return}
  if(grab.moved<4||!cfg.nodes[grab.id])return;
  const [L,lat,lon]=cfg.nodes[grab.id].at;
  const [y,x]=angles(cams.get(L).inverse(e.offsetX,e.offsetY,grab.back));
  for(const id of selected){
    const at=cfg.nodes[id].at;
    at[1]=Math.max(-90,Math.min(90,at[1]+y-lat));at[2]=wrap(at[2]+x-lon);
  }
  dirty=true;
};
canvas.onpointerup=canvas.onpointercancel=e=>{
  pointers.delete(e.pointerId);
  if(grab?.again&&grab.moved<4&&!e.shiftKey&&cfg.nodes[grab.id]){
    selected.clear();selected.add(grab.id);dirty=true;
  }
  grab=null;
};
canvas.onwheel=e=>{e.preventDefault();zoom=limit(zoom*Math.exp(-e.deltaY*.001))};
$('run').onclick=()=>run($('cmd').value);
$('cmd').onkeydown=e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey))$('run').click()};
$('col').oninput=$('size').oninput=e=>{
  for(const id of selected)Object.assign(cfg.nodes[id],e.target.id==='col'?{color:e.target.value}:{size:+e.target.value});
  dirty=true;
};
$('grp').onclick=()=>{
  if(!selected.size){$('msg').textContent='Select nodes first';return}
  send({ops:[{op:'group',name:$('gname').value.trim(),members:[...selected]}]});
};
$('show').onclick=()=>$('json').value=JSON.stringify(cfg,null,1);
$('apply').onclick=()=>{
  try{brain.load(JSON.parse($('json').value))}catch(e){$('msg').textContent=e.message}
};
if(matchMedia('(prefers-reduced-motion:reduce)').matches)$('spin').checked=$('auto').checked=false;
const stream=new EventSource('/api/events');
stream.onopen=()=>$('stream').textContent='API CONNECTED';
stream.onerror=()=>$('stream').textContent='RECONNECTING';
stream.onmessage=e=>send(JSON.parse(e.data));
requestAnimationFrame(draw);

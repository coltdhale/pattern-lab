'use strict';
// Read-only adaptation of the supplied neural globe. Camera angles, shell
// guides and the KEV marker belong to the viewer. Every node, edge and
// consultation comes from the same revision of the resident's two feeds.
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
    hovered=null;$('hover').hidden=true;
    set('scope',tracing&&!count&&!byId.size?'No specialists consulted on this choice':
        num(count)+' of '+num(graph.total)+' definitions · '+
        (tracing?num(byId.size-count)+' inputs':num(groups.length)+' groups')+
        ' · '+(specialistsOnly?'Specialist':'Network')+' depth '+(count?maximum:0));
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
  // Bin in model space so the same neighbors stay together as the globe turns.
  // Only inspection and activity need the original individual coordinates.
  let groups=[],camera=null,fieldYaw,fieldPitch;
  function groupNodes(){
    const bins=new Map();
    camera=null;fieldYaw=null;
    if(!tracing)for(const p of byId.values()){
      const key=225*Math.round(p.x*7)+15*Math.round(p.y*7)+Math.round(p.z*7);
      let g=bins.get(key);
      if(!g){
        g={x:0,y:0,z:0,red:0,green:0,blue:0,mass:0,members:[]};
        bins.set(key,g);
      }
      g.x+=p.x;g.y+=p.y;g.z+=p.z;g.members.push(p);
      const rgb=parseInt(colors[p.kind].slice(1),16),weight=p.kind==='Input'?.35:1;
      g.red+=weight*(rgb>>16);g.green+=weight*((rgb>>8)&255);g.blue+=weight*(rgb&255);
      g.mass+=weight;
    }
    groups=[...bins.values()];
    for(const g of groups){
      const n=g.members.length;
      g.x/=n;g.y/=n;g.z/=n;
      g.red/=g.mass;g.green/=g.mass;g.blue/=g.mass;
      g.mass=Math.min(6,Math.log2(1+g.mass));
      let extent=0;
      for(const p of g.members)extent=Math.max(extent,(p.x-g.x)**2+(p.y-g.y)**2+(p.z-g.z)**2);
      g.extent=Math.sqrt(extent);
    }
  }

  // A small density texture keeps the blending cost independent of display DPI.
  const field=document.createElement('canvas'),mid=32,unit=26;
  field.width=field.height=2*mid;
  const painter=field.getContext('2d'),pixels=painter.createImageData(field.width,field.height);
  const sums=new Float32Array(pixels.data.length);
  function project(p){
    const {ct,st,cp,sp,r}=camera;
    const forward=p.z*ct-p.x*st;
    p.side=p.x*ct+p.z*st;p.up=p.y*cp-forward*sp;
    p.front=p.y*sp+forward*cp;
    p.screenX=origin[0]+p.side*r;p.screenY=origin[1]-p.up*r;
  }
  function paintField(c,r){
    if(fieldYaw!==yaw||fieldPitch!==pitch){
      fieldYaw=yaw;fieldPitch=pitch;sums.fill(0);
      for(const g of groups){
        project(g);
        const x=mid+unit*g.side,y=mid-unit*g.up;
        const strength=g.mass*(.68+.32*g.front);
        for(let j=Math.floor(y-5);j<=y+5;j++)for(let i=Math.floor(x-5);i<=x+5;i++){
          const f=1-((i+.5-x)**2+(j+.5-y)**2)/25;
          if(f<=0)continue;
          const k=4*(j*field.width+i),weight=f*f*f*strength;
          sums[k]+=weight*g.red;sums[k+1]+=weight*g.green;sums[k+2]+=weight*g.blue;
          sums[k+3]+=weight;
        }
      }
      const rgba=pixels.data;
      for(let k=0;k<sums.length;k+=4){
        const density=sums[k+3];
        if(!density){rgba[k+3]=0;continue}
        const light=density/(density+3);
        for(let i=k;i<k+3;i++)rgba[i]=(sums[i]/density-150)*1.35+110+40*light;
        rgba[k+3]=205*light;
      }
      painter.putImageData(pixels,0,0);
    }
    const half=mid*r/unit;
    c.imageSmoothingEnabled=true;
    c.drawImage(field,origin[0]-half,origin[1]-half,2*half,2*half);
  }

  const flashes=new Map(),whiteTime=420,fadeTime=2400;
  let born,lastNumber=-1;
  function observe(d){
    if(born!==d.born||d.events<lastNumber){
      born=d.born;lastNumber=-1;flashes.clear();
    }
    // The feed is a sliding window. A heartbeat must never relight old events.
    const now=performance.now();
    for(const e of d.recent){
      if(e.number==null||e.number<=lastNumber)continue;
      lastNumber=e.number;
      const time=e===d.recent.at(-1)&&now-updated<16000?now:updated-1000*Math.max(0,d.updated-e.at);
      if(now-time>=whiteTime+fadeTime)continue;
      for(const id of e.active||[])flashes.set(id,time);
      if(e.skill)flashes.set('skill/'+e.skill,time);
      if(e.rule)flashes.set('roles/sequence/'+e.rule,time);
    }
    invalidate();
  }
  function activity(c,t){
    for(const [id,time] of flashes){
      const age=t-time;
      if(age>=whiteTime+fadeTime){flashes.delete(id);continue}
      const p=byId.get(id);
      if(!p)continue;
      if(!tracing)project(p);
      const u=Math.max(0,(age-whiteTime)/fadeTime);
      const intensity=1-u*u*(3-2*u),size=1.6+2*intensity;
      c.fillStyle=colors[p.kind];c.globalAlpha=.24*intensity;
      dot(c,p.screenX,p.screenY,size*2.6);
      c.globalAlpha=intensity;dot(c,p.screenX,p.screenY,size);
      c.fillStyle='#fff';c.globalAlpha=intensity**3;dot(c,p.screenX,p.screenY,size);
    }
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
  function routes(c,paths,size,phase){
    const [x,y]=origin;
    for(const [id,v] of paths){
      const p=byId.get(id);if(!p)continue;
      const use=v.weight>0&&data.mixture_mode==='active';
      c.strokeStyle=c.fillStyle=v.head==='signal'?'#cca4ff':use?agentView.mint:agentView.blue;
      c.globalAlpha=.97;c.lineWidth=use?2.65:1.6;
      if(!use)c.setLineDash([5,4]);
      c.beginPath();c.moveTo(p.screenX,p.screenY);c.lineTo(x,y);c.stroke();c.setLineDash([]);
      if(phase<1){
        const u=phase*(1-size/Math.max(size,Math.hypot(x-p.screenX,y-p.screenY)));
        c.shadowColor=c.fillStyle;c.shadowBlur=9;
        dot(c,p.screenX+(x-p.screenX)*u,p.screenY+(y-p.screenY)*u,3.6);c.shadowBlur=0;
      }
    }
    c.fillStyle='#0a272b';c.strokeStyle=agentView.mint;c.lineWidth=1.6;c.globalAlpha=.97;
    dot(c,x,y,size);c.stroke();
    c.beginPath();c.arc(x,y,size+4,0,tau);c.globalAlpha=.3;c.stroke();
    c.globalAlpha=1;c.fillStyle='#9ffce1';c.font='bold 12px system-ui';
    c.textAlign='center';c.textBaseline='middle';c.fillText('KEV',x,y);
  }
  function landmarks(c,high,cursor,trace,paths,r,w,h,hub){
    const labels=[],slots=[[origin[0]-hub,origin[1]-hub,origin[0]+hub,origin[1]+hub]];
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
    const phase=tracing&&live&&!reduced.matches?Math.max(0,(t-agentView.arrival)/1250):1;
    if(!dirty&&(t-last<42||(!rotating&&phase>=1&&(held||!flashes.size))))return;
    if(rotating)yaw+=.00010*Math.min(80,t-last);
    if(!held)displayTime=t;
    last=t;dirty=false;
    const [c,w,height]=ctx(canvas),h=height-$('key').offsetHeight;
    if(h<=0||w<=0)return;
    origin=[w*.5+pan[0],h*.5+pan[1]+9];
    const r=Math.max(20,Math.min(w*.45,(h-45)*.5))*zoom,hub=w>440?22:18;
    camera={r,ct:Math.cos(yaw),st:Math.sin(yaw),cp:Math.cos(pitch),sp:Math.sin(pitch)};
    const cursor=hovered||picked,trace=tracing&&agentView.visible?agentView.highlights:empty;
    const paths=tracing&&agentView.visible?agentView.connections:empty;
    c.save();c.beginPath();c.rect(0,0,w,h);c.clip();
    shellGuides(c,r,w);
    const high=tracing?[...byId.values()]:[byId.get(cursor)].filter(Boolean);
    for(const p of high)project(p);
    if(tracing)connections(c,cursor,trace);
    else paintField(c,r);
    routes(c,paths,hub,phase);
    landmarks(c,high,cursor,trace,paths,2,w,h,hub);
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
    for(const id of flashes.keys())consider(byId.get(id));
    if(best)return best;
    if(tracing)for(const p of byId.values())consider(p);
    else for(const g of groups){
      // Orthographic projection cannot increase a group's bounding radius.
      const dx=origin[0]+camera.r*g.side-x,dy=origin[1]-camera.r*g.up-y;
      if(dx*dx+dy*dy>(12+camera.r*g.extent)**2)continue;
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
      set('hover',p.label+' · '+caption(p));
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

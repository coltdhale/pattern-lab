'use strict';
const byId=id=>document.getElementById(id);
const element=(tag,value)=>{const node=document.createElement(tag);node.textContent=value;return node;};
async function updateShared(){
  try{
    const response=await fetch('/shared/live.json',{cache:'no-store',signal:AbortSignal.timeout(4000)});
    if(!response.ok)throw new Error('Feed unavailable');
    const data=await response.json(), world=data.world;
    byId('sharedStatus').textContent=data.status==='running'?(Date.now()/1000-data.updated<20?'Live':'Stale'):data.status;
    byId('sharedTick').textContent='Step '+world.tick;
    byId('sharedClock').textContent=new Date(data.updated*1000).toLocaleTimeString();
    const grid=byId('sharedGrid');grid.replaceChildren();
    grid.style.gridTemplateColumns='repeat('+world.width+', minmax(0,1fr))';
    for(let y=0;y<world.height;y++)for(let x=0;x<world.width;x++){
      const actors=Object.entries(world.actors).filter(([,a])=>a.position[0]===x&&a.position[1]===y).map(([n])=>n.toUpperCase());
      const objects=Object.entries(world.objects).filter(([,p])=>p[0]===x&&p[1]===y).map(([n])=>n);
      grid.append(element('div',actors.concat(objects).join(' · ')||'·'));
    }
    const actors=byId('sharedActors'), events=byId('sharedEvents');actors.replaceChildren();events.replaceChildren();
    for(const [name,event] of Object.entries(data.actors)){
      const box=element('div','');box.className='sharedActor';
      box.append(element('h3','Learner '+name.toUpperCase()),element('p','Chose '+event.decision.action),element('p','Carrying '+(event.after.hand||'nothing')));
      actors.append(box);
      const message=event.sent?(event.delivered?'Sent “'+event.sent+'”':'Message held by control'):'No message';
      events.append(element('p',name.toUpperCase()+' · '+message+' · '+(event.feedback.reward==null?'':('feedback '+event.feedback.reward))));
    }
  }catch(error){byId('sharedStatus').textContent='Feed unavailable';}
}
updateShared();setInterval(updateShared,2000);

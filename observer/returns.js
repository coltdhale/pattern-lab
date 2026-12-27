'use strict';
const el = id => document.getElementById(id);
const names = {
  visible:'Forecast visible', withheld:'Forecast withheld', reference:'Original planner',
  noBell:'Bell sightings removed', noBox:'Box sightings removed', restored:'History restored', earlier:'Before memory fix',
  recall:'Recall alone', prospective:'Route symbols', intent:'Persistent route', masked:'Hidden route symbols'
};
const groups={far:'Other room',near:'Same room',unseen:'Unfamiliar label'};
const stages=['Entered the right room','Reached the item','Picked it up','Returned with it','Delivered it'];
const options=(node, entries, selected)=>{
  node.replaceChildren(...entries.map(([key,title])=>new Option(title,key)));
  if(entries.some(([key])=>key===selected))node.value=selected;
};
function bar(label, number, total, bright=false) {
  const row=document.createElement('div'), name=document.createElement('span');
  const track=document.createElement('div'), fill=document.createElement('div'), amount=document.createElement('b');
  row.className='comparison'+(bright?' highlight':'');
  name.textContent=label;
  amount.textContent=number+' / '+total+' · '+Math.round(number*100/total)+'%';
  fill.style.width=(number*100/total)+'%';
  track.append(fill);row.append(name,track,amount);return row;
}
async function start(){
  const response=await fetch('/returns.json');
  if(!response.ok)throw Error('Missing results');
  const data=await response.json();
  const series=el('series'),group=el('group'),arm=el('arm');
  options(series,Object.keys(data).map(id=>[id,'Schedule '+id]));
  const runs=()=>data[series.value].runs;
  const selected=id=>runs()[id].groups[group.value];
  function breakdown(){
    const r=selected(arm.value);
    el('stages').replaceChildren(...stages.map((name,i)=>bar(name,r.stages[i],r.assigned,i===4)));
    el('failures').textContent=r.wrong+' incorrect exchanges · '+(r.assigned-r.stages[4]-r.wrong)+
      ' expired requests · '+(r.choices/r.assigned).toFixed(1)+' choices per request on average.';
  }
  function render(){
    const ids=Object.keys(names).filter(k=>runs()[k] && selected(k));
    options(arm, ids.map(k=>[k,names[k]]),arm.value);
    el('bars').replaceChildren(...ids.map(k=>{
      const row=selected(k);
      return bar(names[k],row.stages[4],row.assigned,k==='visible');
    }));
    const gain=['visible','withheld'].map(k=>selected(k).stages[4]/selected(k).assigned);
    const delta=Math.round((gain[0]-gain[1])*100);
    el('finding').textContent='Difference with the forecast available · '+(delta>0?'+':'')+delta+' percentage points.';
    breakdown();
  }
  function schedule(){
    const items=Object.keys(runs().visible.groups).filter(k=>k.startsWith('far/'));
    options(group,[...Object.entries(groups),...items.map(k=>[k,'Other room · '+k.slice(4)])],group.value);
    render();
  }
  series.onchange=schedule;group.onchange=render;arm.onchange=breakdown;schedule();
}
start().catch(()=>{el('bars').textContent='The recorded results are unavailable.'});

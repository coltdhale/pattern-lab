'use strict';
// Screen positions and animation belong to the viewer. Every action and
// all persistent floor positions come from the supervisor's snapshot.
const playView=(()=>{
  const el=id=>document.getElementById(id);
  const board=el('land'), g=board.getContext('2d');
  const mint='#ffb534', gold='#ffbd68', dark='#0c0804';
  const themes=[
    ['#c5d99b','#1d1c0e','#292813','#54562d'],
    ['#edbfa4','#201313','#341d17','#653927'],
    ['#ffb65d','#281607','#412307','#804514'],
    ['#ffe393','#221a09','#36290e','#785821']
  ];
  const names={read:'English book',practice:'Movement challenge',listen:'Pulse exercise'};
  let s,selected=null,frame,previousStep;
  const zone=i=>Math.floor(i/24)*2+Number(i%8>3);
  const center=i=>[60+(i%8)*94+(i%8>3?42:0),74+Math.floor(i/8)*71+(i>=24?50:0)];
  function box(x,y,w,h,r,color,stroke){
    g.beginPath();g.roundRect(x,y,w,h,r);g.fillStyle=color;g.fill();
    if(stroke){g.lineWidth=1.6;g.strokeStyle=stroke;g.stroke()}
  }
  function dot(x,y,r,c){g.beginPath();g.arc(x,y,r,0,7);g.fillStyle=c;g.fill()}
  function path(points,color,w=2){
    g.beginPath();for(const [x,y] of points)g.lineTo(x,y);
    g.lineWidth=w;g.strokeStyle=color;g.stroke();
  }
  function label(t,x,y,color,size=15,align='center'){
    g.fillStyle=color;g.textAlign=align;g.font='600 '+size+'px system-ui,sans-serif';g.fillText(t,x,y)
  }
  function token(k,x,y,small){
    g.save();g.translate(x,y);if(small)g.scale(.68,.68);
    const white='#fff3d3';
    g.shadowColor='#050301';g.shadowBlur=5;g.shadowOffsetY=3;
    if(names[k]){
      box(-23,-22,46,44,10,'#0c0804','#ffdb86');g.shadowBlur=g.shadowOffsetY=0;
      if(k==='read'){
        box(-15,-10,14,21,3,'#eadbff');box(1,-10,14,21,3,'#bda0ff');
        for(let i=-5;i<=5;i+=5)path([[-12,i],[-5,i]],'#7555a7',2)
      }else if(k==='practice'){
        for(const [i,c] of [[15,'#ff977f'],[10,white],[5,'#f46d55']])dot(0,0,i,c)
      }else{
        path([[-16,0],[-8,0],[-4,-13],[3,14],[7,0],[16,0]],'#8bcfff',3)
      }
    }else if(k==='rope'){
      for(let i=0;i<3;i++){
        g.beginPath();g.ellipse(i*4-6,0,10,15,-.55,0,7);g.strokeStyle='#efb878';g.lineWidth=4;g.stroke();
      }
      path([[8,6],[18,13],[20,10]],gold,4)
    }else if(k==='bell'){
      dot(0,13,5,white);dot(0,-15,4,gold);box(-12,-13,24,24,11,gold);box(-16,6,32,6,3,white)
    }else if(k==='drum'){
      box(-16,-10,32,24,6,'#dc645b');box(-17,-12,34,7,4,white);
      path([[-14,-3],[-7,12],[0,-3],[7,12],[14,-3]],gold,3)
    }else if(k==='harp'){
      path([[-15,-12],[16,-12],[9,14],[-15,-12]],gold,5);
      for(let i=0;i<3;i++)path([[-6+i*6,-12],[-6+i*6,-4+i*6]],white)
    }else if(k==='toy'){
      dot(-12,-11,7,gold);dot(12,-11,7,gold);dot(0,1,16,'#edaa70');
      dot(0,7,6,white);dot(-6,-2,2,dark);dot(6,-2,2,dark)
    }else{
      box(-15,-14,30,29,4,'#db9156',white);path([[-14,-8],[14,-8]],white,4);path([[0,-12],[0,14]],white,5)
    }
    g.restore();
  }
  function bot(x,y,name,accent,scale){
    const kev=name==='KEV';
    g.save();g.translate(x,y);g.scale(scale,scale);
    g.shadowBlur=kev?18:8;g.shadowColor=accent;
    box(-22,-17,44,28,10,kev?'#fff1d6':accent);g.shadowBlur=0;
    box(-18,-13,36,19,7,dark);
    for(const i of [-1,1]){
      box(9*i-2,-9,5,10,2.5,accent);
      box(8*i-4,14,8,8,3,'#d4bd99')
    }
    path([[0,-17],[0,-24]],'#efd8b3',3);dot(0,-25,4,accent);
    box(-13,8,26,10,4,kev?'#d4bd99':accent);box(-5,10,10,4,2,'#096477');
    box(-23,21,46,18,6,dark);label(name,0,35,accent,15);
    g.restore()
  }
  function paint(x,y){
    g.setTransform(2,0,0,2,0,0);g.clearRect(0,0,820,554);g.lineJoin=g.lineCap='round';
    for(const [i,name] of s.rooms.entries()){
      const [ink,shade,tile,edge]=themes[i], x=9+(i%2)*418, y=7+Math.floor(i/2)*263;
      box(x,y,385,252,15,shade,edge);
      label(name,x+14,y+23,ink,18,'left');
      const n=s.visited.filter(id=>zone(id)===i).length;
      label(n+' / 12',x+370,y+22,'#efd8b3',15,'right');
      for(let j=0;j<12;j++){
        const id=(i%2)*4+Math.floor(i/2)*24+j%4+Math.floor(j/4)*8;
        const [a,b]=center(id);
        box(a-45,b-33,90,66,8,tile,selected===id?'#ffffff':edge);
        if(s.visited.includes(id))dot(a-34,b-22,3,ink);
        const plot=s.farm?.beds[id];
        if(plot){
          box(a-35,b-23,70,45,7,plot.moisture?'#634f44':'#896644');
          for(let k=-1;k<=1;k++){
            const px=a+k*19;
            path([[px,b-17],[px,b+17]],'#483935',3);
            if(!plot.planted)continue;
            const tip=b+9-plot.growth*6,leaf=plot.lost?'#9a8b76':'#90ef94';
            dot(px,b+10,3,gold);
            if(plot.growth){
              path([[px,b+10],[px,tip]],leaf,2);
              dot(px-3,tip+2,4,leaf);dot(px+4,tip,4,leaf);
              if(plot.growth>2&&!plot.lost)dot(px,tip-3,5,plot.growth===4?'#ff7c66':'#ffe48a');
            }
          }
          if(plot.moisture)box(a-33,b+16,plot.moisture*11,4,2,'#5ebdfa');
        }else if(i===0){
          path([[a+24,b+21],[a+30,b+25],[a+35,b+16]],'#386657',2);
        }else if(i===1){
          for(let k=0;k<2;k++)path([[a+15,b+19+k*5],[a+34,b+19+k*5]],edge,2)
        }else if(i===2){
          box(a+24,b+16,10,9,2,edge)
        }else{
          path([[a+22,b+18],[a+27,b+21],[a+32,b+18],[a+37,b+21]],edge,2)
        }
      }
    }
    for(const d of s.doors){
      const [ax,ay]=center(d.a),[bx,by]=center(d.b);
      g.save();g.translate((ax+bx)/2,(ay+by)/2);if(ax===bx)g.rotate(Math.PI/2);
      if(d.open){
        box(-25,-16,50,32,3,'#2a655c');
        for(const t of [-16,16])path([[-20,t],[20,t]],mint,4);
        for(const t of [-12,0,12])dot(t,0,2,mint);
      }else{
        box(-11,-24,22,48,4,'#875533',gold);
        path([[-5,-18],[-5,18]],'#c7804f',3);dot(5,1,3,'#fff2ac')
      }
      g.restore();
    }
    if(!s.light)box(0,0,820,554,0,'#0a07035e');
    for(let i=1;i<s.trail.length;i++){
      g.globalAlpha=.45*i/s.trail.length;
      path([center(s.trail[i-1]),center(s.trail[i])],mint,5)
    }
    g.globalAlpha=1;
    const supplies={...s.stations,...s.items};
    for(const [key,tile] of Object.entries(supplies)){
      const [a,b]=center(tile),busy=Object.values(s.inhabitants).some(p=>p.tile===tile)||tile===s.tile;
      token(key,a+(busy?28:0),b+(busy?-13:0),busy)
    }
    for(const [name,actor] of Object.entries(s.inhabitants)){
      const [a,b]=center(actor.tile), together=s.tile===actor.tile;
      bot(a+(together?20:0),b-3,name,name==='Ada'?'#ffc275':'#d0a9ff',together?.66:.82)
    }
    const company=Object.values(s.inhabitants).some(a=>a.tile===s.tile);
    box(x-44,y-33,88,66,9,'#ffb5342b',mint);
    bot(x-(company?17:0),y-6,'KEV',mint,company?.84:1)
  }
  function describe(){
    const t=selected??s.tile;
    const occupants=Object.entries(s.inhabitants).filter(([,a])=>a.tile===t).map(([k,a])=>k+' holds the '+a.item);
    const contents=Object.entries({...s.items,...s.stations}).filter(([,id])=>id===t).map(([k])=>names[k]||k);
    if(s.farm?.beds[t])contents.push('Farm bed');
    const info=[s.rooms[zone(t)],'tile '+(t+1),...occupants,...contents];
    if(t===s.tile)info.push(s.detail||'KEV');
    else if(!occupants.length&&!contents.length)info.push(s.visited.includes(t)?'Visited':'Unexplored');
    el('look').textContent=info.join(' · ')+(selected===null?'':' · Tap again to follow KEV');
  }
  board.width=1640;board.height=1108;
  board.onclick=e=>{
    if(!s)return;
    let nearest=null,best=Infinity;
    for(let i=0;i<s.width*s.height;i++){
      const [x,y]=center(i);
      const d=Math.hypot(820*e.offsetX/board.clientWidth-x,554*e.offsetY/board.clientHeight-y);
      if(d<best){nearest=i;best=d}
    }
    selected=selected===nearest?null:nearest;
    paint(...center(s.tile));describe();
  };
  el('how').onclick=()=>el('guide').showModal();
  el('closeGuide').onclick=()=>el('guide').close();
  return {show(next){
    const animate=s && next.steps===previousStep+1 && !matchMedia('(prefers-reduced-motion: reduce)').matches;
    const [a,b]=center(animate?s.tile:next.tile);
    s=next;previousStep=s.steps;const [x,y]=center(s.tile);
    cancelAnimationFrame(frame);
    const t0=performance.now();
    function slide(now){
      const f=1-Math.pow(1-Math.min(1,(now-t0)/410),3);
      paint(a+(x-a)*f,b+(y-b)*f);if(f<1)frame=requestAnimationFrame(slide)
    }
    if(animate)frame=requestAnimationFrame(slide);else paint(x,y);
    el('steps').textContent=s.steps.toLocaleString();
    el('day').textContent='Day '+s.day+' · '+(s.light?'Sunlight':'Night');
    el('day').style.color=s.light?gold:'#adbeff';
    el('coverage').textContent=s.visited.length+' / '+s.width*s.height;
    el('discoveries').textContent=s.discoveries;
    el('hand').textContent=s.hand||'Nothing';
    const chat=s.last_chat;
    el('exchange').hidden=!chat;
    if(chat)el('exchange').textContent='Last chat · '+chat.question+'  '+(chat.answer==='wait'?'KEV stayed silent.':chat.answer);
    board.setAttribute('aria-label','KEV in the '+s.rooms[zone(s.tile)]+', tile '+(s.tile+1)+'. '+s.detail);
    describe();
  }};
})();

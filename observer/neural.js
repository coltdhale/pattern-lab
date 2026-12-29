// Orthographic 3D scene shared by the resident monitor and the editable sandbox.
'use strict';
const Neural=(()=>{
  const D=Math.PI/180, tau=2*Math.PI;
  const defaults=()=>[.8,1.7,2.6,3.5].map((r,id)=>({id,r,
    speed:[.16,-.07,.045,-.025][id],tilt:[0,.25,-.2,.1][id],
    color:['#fff0c0','#ffc04d','#ff9a1f','#e8741a'][id]}));
  const noise=i=>{const x=Math.sin(i*127.1+51.2)*43758.545;return x-Math.floor(x)};
  function vector(lat,lon,r=1){
    const a=lat*D,b=lon*D;
    return [r*Math.cos(a)*Math.sin(b),r*Math.sin(a),r*Math.cos(a)*Math.cos(b)];
  }
  function angles([x,y,z]){
    if(!Math.hypot(x,y,z))throw Error('Direction must be nonzero');
    return [Math.atan2(y,Math.hypot(x,z))/D,Math.atan2(x,z)/D];
  }
  const scale=(p,r)=>p.map(x=>x*r);
  const add=(p,v,r)=>p.map((x,i)=>x+r*v[i]);
  const cross=([a,b,c],[x,y,z])=>[b*z-c*y,c*x-a*z,a*y-b*x];
  const unit=p=>scale(p,1/(Math.hypot(...p)||1));
  function camera(l,time,yaw,pitch,r,x,y){
    const a=l.speed*time,b=l.tilt||0;
    const ca=Math.cos(a),sa=Math.sin(a),cb=Math.cos(b),sb=Math.sin(b);
    const cy=Math.cos(yaw),sy=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch);
    function transform([u,v,w]){
      const i=u*ca+w*sa,k=w*ca-u*sa,j=v*cb-k*sb,h=k*cb+v*sb;
      const z=h*cy-i*sy;
      return [i*cy+h*sy,j*cp-z*sp,z*cp+j*sp];
    }
    const A=transform([1,0,0]),B=transform([0,1,0]),C=transform([0,0,1]);
    return {
      phase:a,
      project([i,j,k],f=1){
        return [x+r*f*(A[0]*i+B[0]*j+C[0]*k),y-r*f*(A[1]*i+B[1]*j+C[1]*k),
                f*(A[2]*i+B[2]*j+C[2]*k)];
      },
      inverse(px,py,back){
        let i=(px-x)/(r*l.r),j=(y-py)/(r*l.r);
        const h=Math.max(1,Math.hypot(i,j));i/=h;j/=h;
        const k=(back?-1:1)*Math.sqrt(Math.max(0,1-i*i-j*j));
        return [A,B,C].map(v=>v[0]*i+v[1]*j+v[2]*k);
      }
    };
  }

  // Shared, slightly irregular sphere tessellation. Each triangle has exactly
  // one owner (or none), even across the longitude seam and at the poles.
  const mesh=[],cells=new Map(),cell=([x,y,z])=>Math.floor(x*5)*400+Math.floor(y*5)*20+Math.floor(z*5);
  const rows=40,cols=80;
  const grid=Array.from({length:rows+1},(_,j)=>Array.from({length:cols},(_,i)=>{
    const n=j*cols+i;
    return vector(-90+(j+(j&&j<rows?.55*(noise(n)-.5):0))*180/rows,
                  (i+.6*(noise(-n)-.5))*360/cols);
  }));
  for(const j of [0,rows])grid[j].fill(grid[j][0]);
  for(let j=0;j<rows;j++)for(let i=0;i<cols;i++){
    const a=grid[j],b=grid[j+1],k=(i+1)%cols;
    for(const tri of [[a[i],a[k],b[i]],[b[i],a[k],b[k]]]){
      const mid=unit(add(add(tri[0],tri[1],1),tri[2],1)),key=cell(mid);
      if(!cells.has(key))cells.set(key,[]);
      cells.get(key).push(mesh.length);
      mesh.push({tri,mid,rough:.78+.44*noise(mesh.length)});
    }
  }
  function build(l,dots,{studio=true}={}){
    const batches=new Map(),indices=new Map(),vertices=[];
    function idx(v){
      if(!indices.has(v)){indices.set(v,vertices.length);vertices.push(scale(v,l.r))}
      return indices.get(v);
    }
    function batch(color,width,alpha){
      const key=color+'/'+width+'/'+alpha;
      if(!batches.has(key))batches.set(key,{color,width,alpha,lines:[]});
      return batches.get(key).lines;
    }
    const surfaces=new Map();
    const best=new Float32Array(mesh.length).fill(Infinity),owners=[];
    // Decorative geometry belongs only to the editable demo.
    const occupied=new Set();
    for(const d of dots){
      const p=d.v,k=cell(p),color=d.color||l.color;
      const reach=Math.min(.158,.072+.041*d.size);
      for(let x=-400;x<=400;x+=400)for(let y=-20;y<=20;y+=20)for(let z=-1;z<=1;z++){
        const list=cells.get(k+x+y+z);
        if(!list)continue;
        for(const i of list){
          const {mid,rough}=mesh[i];
          const dist=(p[0]-mid[0])**2+(p[1]-mid[1])**2+(p[2]-mid[2])**2;
          if(dist<best[i]&&dist*rough*rough<reach*reach){best[i]=dist;owners[i]=color}
        }
      }
      if(!studio)continue;
      const bin=cell(scale(p,2));
      if(occupied.has(bin))continue;
      occupied.add(bin);
      const n=bin+l.id*17,h=noise(n);
      const east=unit([p[2],0,-p[0]]),north=cross(p,east);
      const a=scale(p,.98+.04*h),b=add(a,east,(.012+.072*h*h)*d.size);
      batch(h>.85&&color===l.color?'#ffcd60':color,h>.85?2:1,.95).push(idx(a),idx(b));
      if(noise(n+7)>.44){
        const c=add(b,north,.018+.08*noise(n+4));
        batch(color,.85,.78).push(idx(b),idx(c),idx(c),idx(add(c,east,.038)));
      }
      if(noise(n+3)>.7)batch(color,1,.92).push(idx(a),idx(scale(a,1.04+.15*noise(n+5)**4)));
    }
    owners.forEach((color,i)=>{
      const [a,b,c]=mesh[i].tri;
      if(a===b||a===c||b===c)return;
      if(!surfaces.has(color))surfaces.set(color,new Map());
      const edges=surfaces.get(color);
      const center=idx(mesh[i].mid);
      for(const [u,v] of [[idx(a),idx(b)],[idx(b),idx(c)],[idx(c),idx(a)]]){
        const key=Math.min(u,v)*65536+Math.max(u,v);
        if(edges.has(key))edges.get(key).other=center;
        else edges.set(key,{u,v,center});
      }
    });
    function arc(axis,start,length,rad,width,alpha,color,wobble=0){
      const u=unit(cross(axis,Math.abs(axis[1])>.95?[1,0,0]:[0,1,0])),v=cross(axis,u);
      const lines=batch(color,width,alpha);
      let prev;
      const steps=Math.ceil(length*16);
      for(let i=0;i<=steps;i++){
        const t=start+length*i/steps;
        const p=add(add(scale(u,rad*Math.cos(t)),v,rad*Math.sin(t)),axis,wobble*Math.sin(t*5+start));
        const next=idx(p);
        if(i)lines.push(prev,next);
        prev=next;
      }
    }
    if(studio&&dots.length)for(let i=0;i<7;i++){
      const p=dots[Math.floor(noise(i+9)*dots.length)].v;
      arc(p,noise(i)*tau,1.1+3*noise(i+2),.93+.025*i,i%3?.8:1.45,.65,l.color);
    }
    const inner=[];
    if(studio&&l.id===0)for(let i=0;i<54;i++){
      inner.push({start:vertices.length,rate:(i%2?-1:1)*(.6+(i%13)*.13)});
      const axis=vector(80*Math.sin(i*2.3),i*137);
      arc(axis,i*.6,tau,.16+.067*(i%13),i%4?.8:1.45,.65,i%3?'#ff9817':'#fff3ac',.065);
    }
    return {l,vertices,inner,surfaces,studio,batches:[...batches.values()].sort((a,b)=>a.width-b.width)};
  }
  function glow(c,x,y,r,color,alpha){
    const g=c.createRadialGradient(x,y,0,x,y,r);
    g.addColorStop(0,color);g.addColorStop(.35,color+'60');g.addColorStop(1,color+'00');
    c.globalAlpha=alpha;c.fillStyle=g;c.fillRect(x-r,y-r,2*r,2*r);
  }
  // Only trace exposed edges and the moving horizon. Filling thousands of
  // tiny triangle subpaths made software canvas rasterization expensive.
  function sheets(c,screen,surfaces){
    for(const [color,edges] of surfaces){
      c.fillStyle=c.strokeStyle=color;
      for(const front of [false,true]){
        const next=new Map();
        for(const {u,v,center,other} of edges.values()){
          const first=(screen[center][2]>0)===front;
          const second=other!==undefined&&(screen[other][2]>0)===front;
          if(first===second)continue;
          const a=first?u:v,b=first?v:u;
          if(!next.has(a))next.set(a,[]);
          next.get(a).push(b);
        }
        c.beginPath();
        for(let [start] of next){
          const origin=screen[start];
          c.moveTo(origin[0],origin[1]);
          let i=start;
          do{
            const links=next.get(i),j=links.pop();
            if(!links.length)next.delete(i);
            c.lineTo(screen[j][0],screen[j][1]);
            i=j;
          }while(i!==start||next.has(i));
          c.closePath();
        }
        c.globalAlpha=front?.165:.065;c.fill();
        c.lineWidth=.7;c.globalAlpha=front?.49:.15;c.stroke();
      }
    }
  }
  function render(c,scenes,cams,x,y,scale){
    c.save();c.globalCompositeOperation='lighter';
    for(const {l,vertices,batches,surfaces,inner,studio} of scenes){
      const cam=cams.get(l.id),screen=new Array(vertices.length);
      const fixed=inner[0]?.start??vertices.length;
      for(let i=0;i<fixed;i++)screen[i]=cam.project(vertices[i]);
      // Nested loop shells turn against each other inside layer zero.
      for(let j=0;j<inner.length;j++){
        const {start,rate}=inner[j],end=inner[j+1]?.start??vertices.length;
        const a=cam.phase*rate,cs=Math.cos(a),sn=Math.sin(a);
        for(let i=start;i<end;i++){
          const [u,v,w]=vertices[i];
          screen[i]=cam.project([u*cs-v*sn,u*sn+v*cs,w]);
        }
      }
      if(studio&&!l.id){
        glow(c,x,y,scale*l.r*1.85,'#ff7208',.85);
        glow(c,x,y,scale*l.r*.86,'#fff295',.9);
      }
      sheets(c,screen,surfaces);
      for(const {lines,width,color,alpha} of batches){
        for(const front of [false,true]){
          c.beginPath();
          for(let i=0;i<lines.length;i+=2){
            const a=screen[lines[i]],b=screen[lines[i+1]];
            if((a[2]>0)!==front)continue;
            c.moveTo(a[0],a[1]);c.lineTo(b[0],b[1]);
          }
          c.globalAlpha=alpha*(front?1:.39);
          c.strokeStyle=color;c.lineWidth=width;c.stroke();
          if(front&&width>=1.4){
            c.globalAlpha=.09;c.lineWidth=width*3.6;c.stroke();
          }
        }
      }
    }
    c.restore();
  }
  function signal(c,a,b,age,seed,color){
    if(age<0||age>2.8)return;
    const dx=b[0]-a[0],dy=b[1]-a[1],d=Math.hypot(dx,dy)||1;
    let x,y;
    c.save();c.globalCompositeOperation='lighter';
    const fade=Math.min(1,(2.8-age)/1.8);
    c.beginPath();
    for(let i=0;i<=48;i++){
      const t=Math.min(i/48,age);
      const bend=Math.sin(t*Math.PI)*(.19*d*(seed%2?1:-1)+4*Math.sin(t*19+seed)+1.8*Math.sin(t*43));
      x=a[0]+t*dx-dy/d*bend;y=a[1]+t*dy+dx/d*bend;
      c.lineTo(x,y);
      if(t>=age)break;
    }
    c.strokeStyle=color;c.globalAlpha=.21*fade;c.lineWidth=5;c.stroke();
    c.globalAlpha=fade;c.lineWidth=1.35;c.stroke();
    glow(c,x,y,15,color,fade);glow(c,x,y,6,'#ffffff',fade);
    c.restore();
  }
  function frame(c,w,h){
    c.save();c.strokeStyle='#ad6720';c.fillStyle='#ffad34';c.lineWidth=1;
    for(let i=0;i<2;i++){
      c.translate(w,h);c.rotate(Math.PI);
      c.beginPath();c.moveTo(14,49);c.lineTo(14,27);c.lineTo(29,12);c.lineTo(w*.31,12);c.stroke();
      for(let k=0;k<21;k++)c.fillRect(32+k*5,15,3,k%5?2:5);
      c.fillRect(w*.32,11,w*.09,2);
    }
    c.restore();
  }
  return {defaults,vector,angles,camera,build,render,signal,frame,glow};
})();

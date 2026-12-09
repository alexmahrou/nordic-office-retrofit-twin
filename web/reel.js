// Native canvas capture of the live app. No desktop, browser chrome, or private account data.
export function createReel(source,api){
 const W=1080,H=1350,cv=document.createElement('canvas'),lastScene=document.createElement('canvas');
 cv.width=lastScene.width=W;cv.height=lastScene.height=H;
 const c=cv.getContext('2d',{alpha:false}),ls=lastScene.getContext('2d',{alpha:false});
 const AM='#ffd08a',BL='#93dff4',INK='#edf8ff',SUB='#adc6d8';
 const times=[0,5.05,12,18.0,24.7,32.2],end=39.5;
 let state=null;
 const FT2=10.7639104167,KBTU=3.412141633;
 const usArea=x=>Math.round(x*FT2).toLocaleString('en-US');
 function solarChart(d,h,show,gap){
  const x=135,y=979,w=855,height=200, floor=y+height;
  const base=d.baseline.map(v=>v*KBTU);
  const proposed=base.map((v,i)=>Math.max(0,v-d.blocked[i]*KBTU));
  const peak=Math.max(200,Math.ceil(Math.max(...base)/200)*200);
  const xx=i=>x+w*i/23, yy=value=>floor-height*value/peak;
  for(let i=0;i<=4;i++){
    const q=peak*i/4, py=yy(q);
    c.strokeStyle='#31485f'; c.lineWidth=1; c.beginPath();c.moveTo(x,py);c.lineTo(x+w,py);c.stroke();
    tx(String(q),x-59,py+8,23,SUB);
  }
  for(const [j,label] of [[0,'12 AM'],[6,'6 AM'],[12,'Noon'],[18,'6 PM'],[23,'11 PM']]){
    c.textAlign=j===0?'left':j===23?'right':'center';tx(label,xx(j),floor+35,24,SUB);c.textAlign='left';
  }
  const q=show?ease((gap-3.10)/.85):0;
  const v=base.map((b,i)=>b+q*(proposed[i]-b));
  c.beginPath();
  base.forEach((b,i)=>i?c.lineTo(xx(i),yy(b)):c.moveTo(xx(i),yy(b)));
  for(let i=23;i>=0;i--) c.lineTo(xx(i),yy(v[i]));
  c.closePath();c.fillStyle='#e89b503d';c.fill();
  function trace(points,col){c.beginPath();points.forEach((b,i)=>i?c.lineTo(xx(i),yy(b)):c.moveTo(xx(i),yy(b)));c.strokeStyle=col;c.lineWidth=5;c.lineJoin='round';c.stroke();}
  if(show)trace(v,AM);
  trace(base,BL);
  c.beginPath();c.moveTo(xx(h),y);c.lineTo(xx(h),floor);c.strokeStyle='#879fb5';c.lineWidth=2;c.setLineDash([6,7]);c.stroke();c.setLineDash([]);
  for(const [n,col] of (show?[[base[h],BL],[v[h],AM]]:[[base[h],BL]])){
    c.beginPath();c.arc(xx(h),yy(n),8,0,6.3);c.fillStyle=col;c.fill();c.strokeStyle='#101e30';c.lineWidth=3;c.stroke();
  }
  tx('kBtu per hour',75,949,25,SUB,650);
  tx('Existing',530,949,26,BL,750);
  if(show)tx('With shades',740,949,26,AM,750);
  tx(show?Math.round(base[h])+' → '+Math.round(proposed[h])+' kBtu at 8 AM UTC':'At 8 AM UTC: '+Math.round(base[h])+' kBtu without shades',75,1262,30,show?AM:BL,750);
 }
 const ease=x=>{x=Math.max(0,Math.min(1,x));return x*x*(3-2*x);};
 function tx(s,x,y,size=37,col=INK,weight=600){c.font=weight+' '+size+'px "Segoe UI",sans-serif';c.fillStyle=col;c.fillText(s,x,y);}
 function box(x,y,w,h,color,rad=16){c.fillStyle=color;c.beginPath();c.roundRect(x,y,w,h,rad);c.fill();}
 function bar(x,y,w,h,p,color){box(x,y,w,h,'#314a61',h/2);box(x,y,Math.max(h,w*p),h,color,h/2);c.fillStyle=color;c.beginPath();c.arc(x+w*p,y+h/2,12,0,6.29);c.fill();}
 function line(x,y,w){c.strokeStyle='#456078';c.beginPath();c.moveTo(x,y);c.lineTo(x+w,y);c.stroke();}
 function chip(s,x,y,w,active){box(x,y,w,50,active?'#21465b':'#142232',8);tx(s,x+15,y+33,26,active?BL:SUB,700);}
 function top(k,title,meta){
   tx('NORDIC OFFICE   /   RETROFIT STUDY',65,91,27,BL,720);
   tx(title,65,165,63,INK,760);
   if(meta)tx(meta,66,215,29,SUB,630);
 }
 function fade(start,end,from,to,v){return from+(to-from)*ease((v-start)/(end-start));}
 function render(t){
  if(!state?.recording)return;
  const v=(t-state.start)/1000;if(v<0)return;
  const plan=state.data.big,small=state.data.small,d=state.data.day;
  const k=Math.max(0,times.findLastIndex(x=>v>=x)),gap=v-times[k];
  if(k!==state.cut){state.cut=k;api.cut(k,state.data);}
  api.tick(k,gap,state.data);
  c.fillStyle='#101c2c';c.fillRect(0,0,W,H);
  const bg=c.createLinearGradient(0,0,0,1075);bg.addColorStop(0,'#2e4b5d');bg.addColorStop(1,'#152538');
  c.fillStyle=bg;c.fillRect(0,0,W,1075);
  c.drawImage(source,0,87,W,920);
  if(k<2&&gap>1.09){ls.drawImage(cv,0,0);}
  if(k===1&&gap<1.05||k===2&&gap<1.8){
    c.globalAlpha=1-ease(gap/(k===1?1.05:1.8));c.drawImage(ls.canvas,0,0);c.globalAlpha=1;
  }
  // Blend context and study without claiming spatial registration.
  const scrim=c.createLinearGradient(0,0,0,1075);
  scrim.addColorStop(0,'rgba(8,17,28,0.90)');scrim.addColorStop(.23,'rgba(8,17,28,0)');
  scrim.addColorStop(.69,'rgba(13,24,37,0)');scrim.addColorStop(1,'rgba(13,24,37,1)');
  c.fillStyle=scrim;c.fillRect(0,0,W,1075);
  if(k<2){
    top(k,k===0?'From globe to window':'Järvenpää, Finland',k===0?'FINLAND  /  60.47° N, 25.09° E':'3,427 mapped buildings  ·  streets, railway and lake');
    tx('Gold pin = the weather reference',65,1087,36,AM);
    tx('Mapped district, not the site of the reference office.',65,1151,34,INK);
    tx('Overture Maps · © OpenStreetMap contributors',65,1223,26,SUB);
  } else if(k<=3){
    const high=k===3&&gap>=3.0,show=k===3;
    const a=high?plan:small;
    top(k,'Which windows to shade?','Feasibility study  /  265 modeled openings  ·  Public reference design');
    if(k===2&&gap<2.65)tx('Switching from map to reference model',66,271,26,AM);
    box(47,987,986,296,'#101e30',18);
    tx('DESIGN CONTROLS',74,1032,26,BL,750);
    tx('Panel budget',76,1092,34,INK);tx(usArea(a.budget)+' sq ft',428,1092,38,AM,770);
    tx('Max winter sun loss',595,1092,29,INK);tx('20%',917,1092,35,BL,700);
    bar(78,1117,425,10,k===3?fade(2.2,3.0,.20,.67,gap):.20,AM);
    bar(598,1117,392,10,.333,BL);
    chip('Existing',76,1174,144,!show);chip('Proposal',231,1174,150,show);
    tx(show?a.rows.length+' windows selected':'Window openings highlighted',414,1210,31,show?AM:BL,700);
  }else if(k===4){
    const before=gap<3.1,h=8;
    top(k,'What changes over a day?','June 21, 2024  /  Historical weather, UTC time');
    box(47,842,986,455,'#101e30',18);
    tx('MODELED DIRECT SUN AT THE WINDOWS',75,895,30,INK,750);
    solarChart(d,h,!before,gap);
  }else{
    top(k,'A scope to send for pricing','One window at a time  ·  source IDs preserved');
    box(47,903,986,378,'#101e30',18);
    tx(plan.rows.length+' windows  ·  '+usArea(plan.metrics.area)+' sq ft of shade panels',77,968,43,AM,760);
    line(77,993,914);
    tx('WINDOW ID',78,1035,24,BL);tx('PANEL',398,1035,24,BL);tx('AREA',851,1035,24,BL);
    for(const [i,r] of plan.rows.slice(0,3).entries()){
      const y=1085+i*50;tx('#'+r.tag,79,y,34);tx(r.name,398,y,34);tx((r.area*FT2).toFixed(1)+' sq ft',827,y,33);
    }
    tx('Panel quantities for pricing, not a savings forecast.',78,1252,29,BL,680);
  }
  box(65,1313,950,4,'#38546a',2);box(65,1313,Math.max(4,950*Math.min(1,v/end)),4,AM,2);
  if(v>=end){state.recording=false;state.rec.stop();}
 }
 async function start(){
  if(state)return;
  const b=document.getElementById('make-reel');b.textContent='Preparing the walkthrough…';b.disabled=true;
  try{
   const data=await api.prepare();
   const stream=cv.captureStream(30);
   const mimeType=['video/webm;codecs=vp8','video/webm'].find(x=>MediaRecorder.isTypeSupported(x));
   if(!mimeType)throw Error('This browser cannot record WebM');
   const chunks=[],rec=new MediaRecorder(stream,{mimeType,videoBitsPerSecond:6900000});
   state={recording:true,start:performance.now()+100,cut:-1,rec,data};
   rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
   rec.onerror=()=>{b.textContent='Recording failed';b.disabled=false;state=null;api.finish();};
   rec.onstop=()=>{
    const blob=new Blob(chunks,{type:'video/webm'}),out=document.getElementById('reel-download');
    out.href=URL.createObjectURL(blob);out.download='Nordic-Retrofit-Walkthrough.webm';out.hidden=false;
    b.textContent='Walkthrough rendered';api.finish();state=null;
    stream.getTracks().forEach(t=>t.stop());
   };
   rec.start();b.textContent='Recording the 40-second walkthrough…';
  }catch(e){state=null;api.finish();b.disabled=false;b.textContent='Could not render: '+e.message;}
 }
 return {render,start};
}

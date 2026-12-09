// Native canvas capture of the live app. No desktop, browser chrome, or private account data.
export function createReel(source,api){
 const W=1080,H=1350,cv=document.createElement('canvas'),lastScene=document.createElement('canvas');
 cv.width=lastScene.width=W;cv.height=lastScene.height=H;
 const c=cv.getContext('2d',{alpha:false}),ls=lastScene.getContext('2d',{alpha:false});
 const AM='#ffd08a',BL='#93dff4',INK='#edf8ff',SUB='#adc6d8';
 const times=[0,5.05,12,18.0,24.7,32.2],end=39.5;
 let state=null;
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
    top(k,'Which windows to shade?','265 modeled openings  ·  Public reference design');
    if(k===2&&gap<2.65)tx('Switching from map to reference model',66,271,26,AM);
    box(47,987,986,296,'#101e30',18);
    tx('DESIGN CONTROLS',74,1032,26,BL,750);
    tx('Panel budget',76,1092,34,INK);tx(show?a.budget+' m²':'25 m²',428,1092,38,AM,770);
    tx('Max winter sun loss',595,1092,29,INK);tx('20%',917,1092,35,BL,700);
    bar(78,1117,425,10,k===3?fade(2.2,3.0,.20,.67,gap):.20,AM);
    bar(598,1117,392,10,.333,BL);
    chip('Existing',76,1174,144,!show);chip('Proposal',231,1174,150,show);
    tx(show?a.rows.length+' windows selected':'Window openings highlighted',414,1210,31,show?AM:BL,700);
  }else if(k===4){
    const before=gap<3.1,h=8;
    top(k,'Check the same hour','June 21, 2024  ·  08:00–09:00 UTC');
    box(47,971,986,304,'#101e30',18);
    chip('Existing',73,1003,146,before);chip('Proposal',231,1003,163,!before);
    tx(Math.round(before?d.baseline[h]:d.baseline[h]-d.blocked[h])+' kWh at the openings',74,1131,48,before?BL:AM,750);
    const m=Math.max(...d.baseline);
    for(let i=0;i<24;i++){const hh=7+55*d.baseline[i]/m;box(76+38*i,1222-hh,30,hh,i===h?AM:'#345670',3);}
    tx('Modeled direct sun, not a utility-bill estimate.',75,1264,26,SUB);
  }else{
    top(k,'From design to scope','One window at a time  ·  source IDs preserved');
    box(47,903,986,378,'#101e30',18);
    tx(plan.rows.length+' windows  ·  '+plan.metrics.area.toFixed(1)+' m² of shade panels',77,968,43,AM,760);
    line(77,993,914);
    tx('WINDOW ID',78,1035,24,BL);tx('PANEL',398,1035,24,BL);tx('AREA',851,1035,24,BL);
    for(const [i,r] of plan.rows.slice(0,3).entries()){
      const y=1085+i*50;tx('#'+r.tag,79,y,34);tx(r.name,398,y,34);tx(r.area.toFixed(2)+' m²',827,y,33);
    }
    tx('Export: CSV schedule + OpenUSD proposal',78,1252,31,BL,680);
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

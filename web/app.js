import * as T from 'three';
import {createReel} from './reel.js';
import {solarChart,KBTU,SQFT,FT,IN,DNI_US} from './solar-chart.js';
import {globe} from './sky.js';
import {district} from './district.js';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const $=x=>document.getElementById(x),fmt=n=>Math.round(n).toLocaleString('en-US');
const vector=(a)=>new T.Vector3(a[0],a[2],-a[1]);
const sides={All:'Whole building',NW:'Northwest',NE:'Northeast',SE:'Southeast',SW:'Southwest'};
const mount=$('viewer'),panelGroup=new T.Group(),meshWindows=new Map(),geoWindows=new Map(),panelMeshes=[],occluders=[];
const app={catalog:null,plan:null,view:true,heat:false,selected:null,model:null, cameraMotion:null,liveToken:0,query:null,scopeMove:false};
const scene=new T.Scene();
scene.fog=new T.FogExp2(0x192c40,.0034);
let gpu;
try {gpu=new T.WebGLRenderer({alpha:true,antialias:true,powerPreference:'high-performance'});}
catch(e){$('load').textContent='WebGL is unavailable in this browser. Try Chrome or Edge with graphics acceleration enabled.'; throw e;}
gpu.shadowMap.enabled=true;gpu.outputColorSpace=T.SRGBColorSpace;gpu.toneMapping=T.ACESFilmicToneMapping;gpu.toneMappingExposure=1.20;
gpu.setPixelRatio(Math.min(window.devicePixelRatio,1.55));mount.append(gpu.domElement);
const camera=new T.PerspectiveCamera(40,1,.1,750);
camera.position.set(97,57,-4);
const orbit=new OrbitControls(camera,gpu.domElement);
orbit.enableDamping=true;orbit.dampingFactor=.11;orbit.maxDistance=230;orbit.minDistance=2.2;
orbit.target.set(45,10,-54);orbit.maxPolarAngle=Math.PI*.482;orbit.update();
orbit.addEventListener('start',()=>{app.cameraMotion=null;});
scene.add(new T.HemisphereLight(0xc4dcfb,0x526173,2.05));
const key=new T.DirectionalLight(0xffe1bd,2.4); key.position.set(38,75,22);scene.add(key);
const rim=new T.DirectionalLight(0x75b9ef,1.1);rim.position.set(-60,30,-95);scene.add(rim);
scene.add(panelGroup);
const ground=new T.Mesh(new T.PlaneGeometry(420,420),new T.MeshBasicMaterial({color:0x1b2e43,transparent:true,opacity:.64}));
ground.rotateX(-Math.PI/2);ground.position.set(42,.13,-54);scene.add(ground);
const grid=new T.GridHelper(260,52,0x475d70,0x30465b);
grid.position.set(42,.18,-54);grid.material.transparent=true;grid.material.opacity=.55;scene.add(grid);
const shellMat=new T.MeshStandardMaterial({color:0xbbc9d3,metalness:.12,roughness:.64});
const windowMat=new T.MeshStandardMaterial({color:0x3f819c,metalness:.53,roughness:.31});
const panelMat=new T.MeshStandardMaterial({color:0xf8a13b,emissive:0xd56415,emissiveIntensity:.54,side:T.DoubleSide,roughness:.53,metalness:.08});
const selectedMat=new T.MeshStandardMaterial({color:0xffedb7,emissive:0xc85c18,emissiveIntensity:.95,side:T.DoubleSide,roughness:.47});
const windowSelected=new T.MeshStandardMaterial({color:0xc5f9ff,emissive:0x00b4e8,emissiveIntensity:.8,doubleSide:true});
const edgeMat=new T.LineBasicMaterial({color:0xffd495,transparent:true,opacity:.76});
const resize=()=>{const w=mount.clientWidth,h=mount.clientHeight;if(!w||!h)return;gpu.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();};
new ResizeObserver(resize).observe(mount);resize();
const geo=globe(gpu,gpu.domElement,()=>{toggleGlobe(false);toggleDistrict(true);});
const city=district(gpu,gpu.domElement,{
  loaded(d){
    $('district-count').textContent=fmt(d.buildings.length)+' footprints · '+fmt(d.roads.length)+' transport segments';
    $('city-source').textContent='Overture '+d.release+' · '+fmt(d.stats['Overture height']||0)+' source heights';
  },
  error(){ $('district-count').textContent='Could not load the district. The underlying study is still available.'; },
  pick(b){
    $('city-name').textContent=b?.name||(!b?'No building selected':b.kind.replaceAll('_',' '));
    $('city-result').textContent=b?(b.height*FT).toFixed(1)+' ft · '+b.how.replace('3.1 m','10.2 ft')+' · '+fmt(b.area*SQFT)+' sq ft footprint · '+fmt(Math.hypot(...b.c)*FT)+' ft from pin':'Click a footprint to inspect it.';
    $('city-id').textContent=b?'Overture ID: '+b.id+(b.sources.length?' · '+b.sources.join(', '):''):'';
    $('city-focus').disabled=!b;
  },
  enter(){toggleDistrict(false);frame();setReplay(true);}
});
let last=0, reel=null;
gpu.setAnimationLoop(t=>{
  if(geo.active||city.active){if(t-last>26){(geo.active?geo:city).draw(t,camera.aspect);if(reel)reel.render(t);last=t;}return;}
  if(app.cameraMotion){const m=app.cameraMotion;const f=Math.min(1,(t-m.start)/780);const a=1-Math.pow(1-Math.max(0,f),3);
    camera.position.copy(m.from).lerp(m.to,a);orbit.target.copy(m.targetFrom).lerp(m.target,a);camera.lookAt(orbit.target);if(f>=1)app.cameraMotion=null;
  } else orbit.update();
  if(t-last>26){gpu.render(scene,camera);if(reel)reel.render(t);last=t;}
});
function move(target,offset){
  app.cameraMotion={from:camera.position.clone(),targetFrom:orbit.target.clone(),target,to:target.clone().add(offset),start:performance.now()};
}
function frame(mode='view'){
  if(!app.catalog)return;
  const scope=$('scope').value,level=$('level').value;
  let pos=new T.Vector3(46,11,-55);
  let off=new T.Vector3(52,48,67);
  if(scope!=='All'){const list=app.catalog.windows.filter(w=>w.aspect===scope&&(level==='All'||level===w.level));
    if(list.length){pos=list.reduce((a,w)=>a.add(vector(w.orig)),new T.Vector3()).multiplyScalar(1/list.length).add(new T.Vector3(0,1.4,0));
      const a=list[0];const dist=(scope==='SE'||scope==='NW')?75:42;
      off=new T.Vector3(a.n[0]*dist+a.u[0]*10,dist*.27,-a.n[1]*dist-a.u[1]*10);
    }
  }
  if(mode==='top')off=new T.Vector3(0,122,.2);
  move(pos,off);
}
function focus(w){
  const pos=vector(w.orig).add(new T.Vector3(0,w.h*.55,0));
  move(pos,new T.Vector3(w.n[0]*12+w.u[0]*3,5,-w.n[1]*12-w.u[1]*3));
}
function stageLabel(){
  const scope=$('scope').value,level=$('level').value;
  $('view-title').textContent=sides[scope]+(level==='All'?'':' · L'+level.slice(-2));
}
function setView(on){app.view=on;panelGroup.visible=on;$('before').setAttribute('aria-pressed',String(!on));$('after').setAttribute('aria-pressed',String(on));drawReplay();}
function clearPanels(){
  while(panelGroup.children.length){const m=panelGroup.children[0];m.children.forEach(e=>e.geometry.dispose());if(m.userData.heatMat)m.userData.heatMat.dispose();m.geometry.dispose();m.removeFromParent();}
  panelMeshes.length=0;
}
function redraw(){
  clearPanels();if(!app.plan)return;
  const high=Math.max(1,...app.plan.rows.map(r=>r.summer));
  for(const r of app.plan.rows)for(const q of r.panels){
    const geo=new T.BufferGeometry();
    geo.setAttribute('position',new T.Float32BufferAttribute(q.flatMap(p=>[p[0],p[2],-p[1]]),3));geo.setIndex([0,1,2,0,2,3]);geo.computeVertexNormals();
    let mt=panelMat;
    const p=new T.Mesh(geo,mt);p.userData.tag=r.tag;
    if(app.heat){
      const hue=.57*(1-Math.pow(r.summer/high,.8));
      const c=new T.Color().setHSL(hue,.93,.52);
      mt=panelMat.clone();mt.color.copy(c);mt.emissive.copy(c).multiplyScalar(.3);p.material=mt;p.userData.heatMat=mt;
    }
    p.add(new T.LineSegments(new T.EdgesGeometry(geo),edgeMat));panelGroup.add(p);panelMeshes.push(p);
  }
  setView(app.view);refreshHighlights();drawReplay();
}
function refreshHighlights(){
  for(const mesh of panelMeshes)mesh.material=mesh.userData.tag===app.selected?selectedMat:(mesh.userData.heatMat||panelMat);
  for(const [id,mesh] of meshWindows)mesh.material=id===app.selected?windowSelected:windowMat;
}
function pick(tag,shouldFocus=false){
  if(!geoWindows.has(tag))return;
  const w=geoWindows.get(tag), r=app.plan?.rows.find(x=>x.tag===tag);
  const changed=app.selected!==tag;
  app.selected=tag;$('targets').value=r?tag:'';
  $('identity').textContent=sides[w.aspect]+' · '+w.level.replace('_',' ')+' · Revit #'+tag+(r?' | '+r.name+' '+fmt(r.depth*IN)+' in. deep, '+fmt(r.summer*KBTU)+' kBtu summer sun blocked':' | Original window');
  if(changed){app.liveToken++;$('live-info').textContent='';}
  $('live').disabled=false;refreshHighlights();
  if(shouldFocus)focus(w);
  if(replay.on)drawReplay();
}
let start;
gpu.domElement.addEventListener('pointerdown',e=>{start=[e.clientX,e.clientY];});
gpu.domElement.addEventListener('pointerup',e=>{
  if(geo.active||city.active||!start||Math.hypot(start[0]-e.clientX,start[1]-e.clientY)>5)return;
  const rect=gpu.domElement.getBoundingClientRect(),rc=new T.Raycaster();
  rc.setFromCamera(new T.Vector2(2*(e.clientX-rect.left)/rect.width-1,1-2*(e.clientY-rect.top)/rect.height),camera);
  const hits=rc.intersectObjects([...meshWindows.values(),...(app.view?panelMeshes:[])],false);
  if(hits.length){
    const hit=hits[0];rc.far=hit.distance-.12;
    if(!rc.intersectObjects(occluders,false).length)pick(hit.object.userData.tag);
  }
});
const query=()=>new URLSearchParams({budgetSqFt:$('budget').value,winter:$('winter').value,scope:$('scope').value,level:$('level').value});
const labels=()=>{$('budget-label').value=fmt(+$('budget').value)+' sq ft';$('budget').setAttribute('aria-valuetext',$('budget-label').value);$('winter-label').value=$('winter').value+'%';stageLabel();};
async function get(url){const r=await fetch(url);const j=await r.json();if(!r.ok)throw new Error(j.error||'Local service failed');return j;}
const seasonal=solarChart(get);
let generation=0;
async function generate(){
  const ticket=++generation,q=query();$('generate').disabled=true;$('case-text').textContent='Evaluating panel options…';
  try {
    const a=await get('/api/plan?'+q);
    if(ticket!==generation)return;
    app.plan=a;app.query=q;app.view=true;redraw();seasonal.refresh(q);
    const pct=(val,total)=>total>0?(100*val/total).toFixed(1)+'%':'—';
    $('summer').textContent=pct(a.metrics.summerCheck,a.total.summerCheck);
    $('winter-result').textContent=pct(a.metrics.winterCheck,a.total.winterCheck);
    $('case-text').textContent=a.rows.length+' of '+a.eligible+' windows · '+fmt(a.metrics.area*SQFT)+' sq ft of panels · '+fmt(a.metrics.summerCheck*KBTU)+' kBtu summer sun blocked';
    const list=$('targets');list.replaceChildren(new Option('Pick a panel in 3D',''));
    const counts={};for(const r of a.rows){list.add(new Option(sides[r.scope]+' / #'+r.tag+' · '+fmt(r.summer*KBTU)+' kBtu',r.tag));counts[r.scope]=(counts[r.scope]||0)+1;}
    const bins=$('distribution');bins.replaceChildren();
    for(const s of Object.keys(counts)){const b=document.createElement('button');b.textContent=s+' · '+counts[s];b.onclick=()=>{$('scope').value=s;labels();frame();generate();};bins.append(b);}
    for(const [id,f] of [['csv','csv'],['usd','usd']]){const el=$(id);el.href='/api/download?'+q+'&format='+f;el.removeAttribute('aria-disabled');}
    if(app.selected)pick(app.selected);
    if(replay.on)fetchReplay();
  } catch(e){if(ticket===generation)$('case-text').textContent=e.message;}
  finally{if(ticket===generation)$('generate').disabled=false;}
}
async function lookup(){
  const tag=app.selected;if(!tag)return;
  const token=++app.liveToken;$('live').disabled=true;$('live-info').textContent='Querying one Autodesk element…';
  try{
    const a=await get('/api/live?'+new URLSearchParams({tag}));
    if(token!==app.liveToken)return;
    const el=$('live-info'),label=document.createElement('strong');label.textContent=a.bytes+' bytes · live match';
    el.replaceChildren(label,document.createElement('br'),document.createTextNode(a.name+' · Mark '+(a.properties.Mark?.value||'—')+' · revision '+a.revision));
  }catch(e){if(token===app.liveToken)$('live-info').textContent=e.message;}
  finally{if(token===app.liveToken)$('live').disabled=false;}
}
$('targets').onchange=e=>{if(e.target.value){setView(true);pick(e.target.value,true);}};
$('generate').onclick=generate;$('live').onclick=lookup;$('frame').onclick=()=>frame();$('top').onclick=()=>frame('top');
$('before').onclick=()=>setView(false);$('after').onclick=()=>setView(true);
$('mode').onclick=()=>{app.heat=!app.heat;$('mode').setAttribute('aria-pressed',String(app.heat));$('legend-text').textContent=app.heat?'Color by summer sunlight blocked':'Generated panels';redraw();};
function toggleGlobe(on){
  document.querySelector('.stage').classList.toggle('geographic',on);
  $('globe-ui').hidden=!on;orbit.enabled=!on;
  if(on){if(replay.on)setReplay(false);geo.open();}
  else geo.close();
}
function toggleDistrict(on){
  $('district-hud').hidden=!on;$('district-details').hidden=!on;
  document.body.classList.toggle('district-view',on);
  orbit.enabled=!on;
  if(on){if(replay.on)setReplay(false);city.open();}
  else city.close();
}
$('district-button').onclick=()=>toggleDistrict(true);
$('city-study').onclick=()=>{toggleDistrict(false);frame();setReplay(true);};
$('city-globe').onclick=()=>{toggleDistrict(false);toggleGlobe(true);};
$('city-aerial').onclick=()=>city.aerial();$('city-low').onclick=()=>city.low();$('city-focus').onclick=()=>city.focus();
$('city-blue').onclick=()=>{const b=$('city-blue'),n=b.getAttribute('aria-pressed')!=='true';b.setAttribute('aria-pressed',String(n));city.theme(n);};
$('globe').onclick=()=>toggleGlobe(true);
$('close-globe').onclick=()=>toggleGlobe(false);
$('enter-site').onclick=()=>geo.enter();
document.addEventListener('keydown',e=>{if(e.key==='Escape'){if(geo.active)toggleGlobe(false);else if(city.active)toggleDistrict(false);}});
const replay={on:false,data:null,timer:null,token:0};
const weatherColor=new Map();
const originalTint=key.position.clone();
const replayClock=i=>String(i).padStart(2,'0')+':00';
function halt(){
  if(replay.timer)clearInterval(replay.timer);
  replay.timer=null;$('replay-play').textContent='Play';
}
function tintWindows(i){
  const data=replay.data;
  for(const [tag,m] of meshWindows){
    if(tag===app.selected||!data.windows[tag])continue;
    const [all,cut]=data.windows[tag];
    const energy=app.view?all[i]-cut[i]:all[i];
    if(!weatherColor.has(tag))weatherColor.set(tag,windowMat.clone());
    const mat=weatherColor.get(tag);
    const x=Math.min(1,Math.max(0,energy/2.4));
    mat.color.set(0x286587).lerp(new T.Color(0xff9138),x);
    mat.emissive.copy(mat.color).multiplyScalar(.12+x*.42);m.material=mat;
  }
}
function setReplay(on){
  replay.on=on;$('replay').hidden=!on;$('replay-toggle').setAttribute('aria-pressed',String(on));
  if(on){if(app.plan)fetchReplay();}
  else {replay.token++;halt();key.position.copy(originalTint);key.intensity=2.4;refreshHighlights();}
}
async function fetchReplay(){
  const n=++replay.token;
  replay.data=null;halt();
  $('replay-time').textContent='Loading weather…';$('replay-values').textContent='';$('replay-window').textContent='';$('replay-bars').replaceChildren();
  try{
    const q=new URLSearchParams(app.query);
    q.set('date',$('replay-date').value);
    const d=await get('/api/replay?'+q);
    if(!replay.on||n!==replay.token)return;
    replay.data=d;
    const denominator=Math.max(1,...d.baseline);
    const bars=$('replay-bars');
    d.baseline.forEach((v,i)=>{
      const bar=document.createElement('span');bar.style.height=(7+91*v/denominator)+'%';bar.dataset.hour=i;bar.title=replayClock(i)+' UTC';
      bar.addEventListener('click',()=>{$('replay-hour').value=i;drawReplay();});
      bars.append(bar);
    });
    drawReplay();
  }catch(e){if(replay.on&&n===replay.token)$('replay-time').textContent=e.message;}
}
function drawReplay(){
  const d=replay.data;if(!replay.on||!d)return;
  const i=+$('replay-hour').value;
  const base=d.baseline[i],cut=d.blocked[i];
  $('replay-time').textContent=replayClock(i)+'–'+replayClock((i+1)%24)+' UTC  ·  '+Math.round(d.dni[i]*DNI_US)+' Btu/h·ft² direct sun';
  $('replay-values').textContent=((app.view?base-cut:base)*KBTU).toFixed(1)+' kBtu at openings'+(app.view?' · '+(cut*KBTU).toFixed(1)+' kBtu blocked':' · existing');
  const w=d.windows[app.selected];
  $('replay-window').textContent=w?'Window #'+app.selected+': '+((app.view?w[0][i]-w[1][i]:w[0][i])*KBTU).toFixed(2)+' kBtu': 'Warm color = more direct sun';
  for(const bar of $('replay-bars').children)bar.classList.toggle('active',+bar.dataset.hour===i);
  key.position.copy(vector(d.sun[i]).multiplyScalar(80));key.intensity=.12+d.dni[i]/329;
  tintWindows(i);
}
$('replay-toggle').onclick=()=>setReplay(!replay.on);
$('replay-hour').oninput=()=>{halt();drawReplay();};
$('replay-date').onchange=fetchReplay;
$('replay-play').onclick=()=>{
  if(replay.timer){halt();return;}
  if(!replay.data)return;
  $('replay-play').textContent='Pause';
  replay.timer=setInterval(()=>{$('replay-hour').value=(+$('replay-hour').value+1)%24;drawReplay();},420);
};
$('method').onclick=()=>$('details').showModal();
$('budget').oninput=labels;$('winter').oninput=labels;$('scope').onchange=()=>{labels();frame();generate();};$('level').onchange=()=>{labels();frame();generate();};
for(const b of document.querySelectorAll('[data-budget]'))b.onclick=()=>{$('budget').value=b.dataset.budget;labels();generate();};
const loaded=new GLTFLoader().loadAsync('/nordic.glb',ev=>{if(ev.total>0)$('load').lastChild.textContent='Loading the full building · '+Math.round(ev.loaded/ev.total*100)+'%';});
try{
  const [g,c]=await Promise.all([loaded,get('/api/catalog')]);app.catalog=c;app.model=g.scene;
  for(const w of c.windows)geoWindows.set(w.tag,w);
  g.scene.traverse(m=>{
    if(!m.isMesh)return;
    if(!m.geometry.getAttribute('normal'))m.geometry.computeVertexNormals();
    const k=m.name;
    if(k.startsWith('w_')){m.userData.tag=k.slice(2);m.material=windowMat;meshWindows.set(m.userData.tag,m);}
    else if(k==='IfcWall'||k==='IfcWallStandardCase'||k==='IfcSlab'||k==='IfcRoof'||k==='IfcCurtainWall'){occluders.push(m);}
    if(k==='IfcWall'||k==='IfcWallStandardCase')m.material=shellMat;
  });
  scene.add(g.scene);
  $('load').hidden=true;
  $('service').lastElementChild.textContent='Local twin ready';
  $('footprint').textContent=fmt(c.meshCount)+' BIM meshes · '+fmt(c.windows.length)+' windows';
  $('geometry-size').textContent='· '+(c.usdBytes/1e6).toFixed(1)+' MB source';
  frame();await generate();
  const view=new URLSearchParams(location.search);if(view.has('tour'))toggleGlobe(true);else if(view.has('district'))toggleDistrict(true);
  if(view.has('reel'))setupReel();
}catch(e){$('load').textContent='Could not open local twin: '+e.message;console.error(e);}





function setupReel(){
  const b=$('make-reel');b.hidden=false;b.disabled=false;b.textContent='Render continuous walkthrough';
  const middle=new T.Vector3(46,10.5,-55);
  let switched=false,w=null;
  const verts=[];
  for(const q of geoWindows.values()){
    const pt=(f,y)=>vector([q.orig[0]+q.u[0]*f+q.n[0]*.045,q.orig[1]+q.u[1]*f+q.n[1]*.045,q.orig[2]+y]);
    const pad=.018,half=q.w/2+pad;
    const corners=[pt(-half,-pad),pt(half,-pad),pt(half,q.h+pad),pt(-half,q.h+pad)];
    for(let j=0;j<4;j++)verts.push(...corners[j],...corners[(j+1)%4]);
  }
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(verts,3));
  const frames=new T.LineSegments(g,new T.LineBasicMaterial({color:0x71dbff,transparent:true,opacity:.65,depthWrite:false,toneMapped:false}));
  frames.visible=false;scene.add(frames);
  const showPlan=data=>{$('budget').value=Math.round(data.budget*SQFT);labels();app.plan=data;app.view=true;redraw();};
  function snap(eye,aim){app.cameraMotion=null;camera.position.copy(eye);orbit.target.copy(aim);camera.lookAt(aim);}
  function offset(x,y,z){snap(middle.clone().add(new T.Vector3(x,y,z)),middle);}
  reel=createReel(gpu.domElement,{
    async prepare(){
      const [small,big,day]=await Promise.all([get('/api/plan?budget=25'),get('/api/plan?budget=80'),get('/api/replay?budget=80&date=2024-06-21')]);
      await city.open();city.close();await geo.open();geo.close();
      orbit.enabled=false;gpu.setSize(1080,920,false);camera.aspect=1080/920;camera.updateProjectionMatrix();
      return {small,big,day};
    },
    cut(k,data){
      switched=false;
      if(k===0){toggleGlobe(true);return;}
      if(k===1){if(!city.active){toggleGlobe(false);toggleDistrict(true);}city.theme(true);return;}
      if(k===2){
        toggleGlobe(false);toggleDistrict(false);orbit.enabled=false;
        showPlan(data.small);setView(false);offset(52,43,83);frames.visible=true;return;
      }
      if(k===3){showPlan(data.small);return;}
      if(k===4){showPlan(data.big);setView(false);setReplay(true);return;}
      if(k===5){
        if(replay.on)setReplay(false);showPlan(data.big);
        w=geoWindows.get(data.big.rows[0].tag);pick(w.tag);
      }
    },
    tick(k,t,data){
      if(k===0&&t>3.67&&!city.active&&geo.active)geo.enter();
      if(k===1&&t>1.15&&!switched){switched=true;city.low();}
      if(k===2){
        const a=Math.min(1,t/6);
        offset(52+9*a,43-13*a,83-12*a);
        frames.material.opacity=.18+.52*a;
      }
      if(k===3){
        const a=Math.min(1,t/6.7);
        offset(61-7*a,30-4*a,71+5*a);
        if(t>3&&!switched){switched=true;showPlan(data.big);}
      }
      if(k===4){
        const a=Math.min(1,t/7.5);
        offset(54-2*a,26-1*a,76-4*a);
        if(t>3.1&&!switched){switched=true;setView(true);}
      }
      if(k===5&&w){
        const a=Math.min(1,t/4.2),e=a*a*(3-2*a);
        const target=vector(w.orig).add(new T.Vector3(0,w.h*.57,0));
        const ahead=new T.Vector3(w.n[0]*21+w.u[0]*4,7,-w.n[1]*21-w.u[1]*4);
        const eye0=middle.clone().add(new T.Vector3(52,25,72));
        snap(eye0.lerp(target.clone().add(ahead),e),middle.clone().lerp(target,e));
      }
    },
    finish(){
      frames.visible=false;orbit.enabled=true;resize();frame();if(replay.on)setReplay(false);
    }
  });
  b.onclick=()=>reel.start();
}

import * as T from 'three';
import {canopy} from './trees.js';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
const deg=Math.PI/180;
function outline(rings){
  const xy=values=>values.map(([x,z])=>new T.Vector2(x,-z));
  const s=new T.Shape(xy(rings[0]));
  for(const h of rings.slice(1))s.holes.push(new T.Path(xy(h)));
  return s;
}
function fill(entries,material,y){
  const g=entries.map(e=>new T.ShapeGeometry(outline(e.rings)).rotateX(-Math.PI/2).translate(0,y,0));
  if(!g.length)return new T.Group();
  const out=new T.Mesh(mergeGeometries(g),material);g.forEach(x=>x.dispose());out.receiveShadow=true;return out;
}
function strips(entries,material,y){
  const points=[];
  for(const {line,width} of entries){
    for(let i=1;i<line.length;i++){
      const [x,z]=line[i-1],[a,b]=line[i],d=Math.hypot(a-x,b-z);
      if(!d)continue;const s=-(b-z)*width/(2*d),t=(a-x)*width/(2*d);
      points.push(x+s,y,z+t,a+s,y,b+t,a-s,y,b-t,x+s,y,z+t,a-s,y,b-t,x-s,y,z-t);
    }
  }
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(points,3));g.computeVertexNormals();
  const m=new T.Mesh(g,material);m.receiveShadow=true;return m;
}
const daylight={fog:0x284662,ground:0x374b50,sky:0xb4dafd,key:0xffd0a8,energy:3.05,ambient:1.8};
const bluehour={fog:0x111f3e,ground:0x243944,sky:0x7cafff,key:0x7ba6ff,energy:1.1,ambient:.85};
export function district(renderer,canvas,{loaded,pick,error,enter}){
  const scene=new T.Scene();
  const camera=new T.PerspectiveCamera(43,1,2,8500);
  const controls=new OrbitControls(camera,canvas);controls.enabled=false;controls.enableDamping=true;controls.maxPolarAngle=Math.PI*.477;controls.minDistance=55;controls.maxDistance=6800;
  const ambient=new T.HemisphereLight(0xb4dafd,0x596051,1.85);
  const sun=new T.DirectionalLight(0xffd0a8,3.05);
  sun.position.set(-1200,640,450);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);
  Object.assign(sun.shadow.camera,{left:-1750,right:1750,top:1750,bottom:-1750,near:5,far:4700});
  sun.shadow.bias=-.00045;sun.shadow.normalBias=1.3;
  scene.add(ambient,sun);
  const mGround=new T.MeshStandardMaterial({color:0x374b50,roughness:.95});
  const ground=new T.Mesh(new T.PlaneGeometry(9500,9500),mGround);ground.rotation.x=-Math.PI/2;ground.position.y=-.25;ground.receiveShadow=true;scene.add(ground);
  const mLake=new T.MeshStandardMaterial({color:0x17758f,roughness:.30,metalness:.25});
  const mGreen=new T.MeshStandardMaterial({color:0x215748,roughness:.95});
  const mRoad=new T.MeshStandardMaterial({color:0x778896,roughness:.82,side:T.DoubleSide});
  const mRail=new T.MeshStandardMaterial({color:0xe29b58,roughness:.74,side:T.DoubleSide});
  const masonry=new T.MeshStandardMaterial({vertexColors:true,roughness:.72,metalness:.09});
  const trace=new T.Mesh(new T.CylinderGeometry(10,10,105,20,1,true),new T.MeshBasicMaterial({color:0xffac52,transparent:true,opacity:.36,depthWrite:false,side:T.DoubleSide,toneMapped:false}));
  trace.position.set(0,54,0);scene.add(trace);
  const pin=new T.Mesh(new T.IcosahedronGeometry(13,1),new T.MeshBasicMaterial({color:0xffd285,toneMapped:false}));pin.position.set(0,110,0);scene.add(pin);
  const ripple=new T.Mesh(new T.RingGeometry(45,48,80),new T.MeshBasicMaterial({color:0xffbd6a,transparent:true,opacity:.92,side:T.DoubleSide,toneMapped:false}));
  ripple.rotation.x=-Math.PI/2;ripple.position.y=1.2;scene.add(ripple);
  const selection=new T.Group();scene.add(selection);
  const ranges=[];
  let data,block,loading,motion,down,selected=null;
  function resetColor(theme){
    scene.fog=new T.FogExp2(theme.fog,.00042);scene.background=new T.Color(theme.fog);
    mGround.color.set(theme.ground);ambient.color.set(theme.sky);ambient.intensity=theme.ambient;sun.color.set(theme.key);sun.intensity=theme.energy;
  }
  resetColor(daylight);
  function go(to,aim,ms=1400){
    motion={from:camera.position.clone(),aim0:controls.target.clone(),to,aim,t:performance.now(),ms};
  }
  controls.addEventListener('start',()=>{motion=null;});
  function drawBuildings(d){
    const stacks=[];let last=0;
    for(const [i,b] of d.buildings.entries()){
      const shape=outline(b.rings);
      const g=new T.ExtrudeGeometry(shape,{depth:b.height,steps:1,bevelEnabled:false}).rotateX(-Math.PI/2);
      const material=new T.Color(b.kind==='industrial'?0x6b9ca3:(b.kind==='commercial'?0xa6a7aa:0x90afa8));
      material.offsetHSL((((i*7919)%997)/997-.5)*.056,0,(((i*2903)%613)/613-.5)*.22);
      const size=g.getAttribute('position').count;
      if(!size){g.dispose();continue;}
      const colors=new Float32Array(size*3);const normals=g.getAttribute('normal');
      for(let j=0;j<size;j++){
        const light=normals.getY(j)>.55?1.19:.79;
        colors.set([material.r*light,material.g*light,material.b*light],j*3);
      }
      g.setAttribute('color',new T.BufferAttribute(colors,3));
      last+=size/3;ranges.push({last,b});stacks.push(g);
    }
    const merged=mergeGeometries(stacks);stacks.forEach(g=>g.dispose());
    block=new T.Mesh(merged,masonry);block.castShadow=true;block.receiveShadow=true;scene.add(block);
    scene.add(canopy(d),fill(d.land,mGreen,.04),fill(d.water,mLake,.16),
      strips(d.roads.filter(x=>x.mode==='road'),mRoad,.27),
      strips(d.roads.filter(x=>x.mode==='rail'),mRail,.34));
  }
  function choose(b){
    while(selection.children.length){const o=selection.children[0];o.geometry.dispose();o.removeFromParent();}
    selected=b;
    if(!b){pick(null);return;}
    const g=new T.ExtrudeGeometry(outline(b.rings),{depth:b.height+.28,bevelEnabled:false}).rotateX(-Math.PI/2);
    const edges=new T.EdgesGeometry(g);g.dispose();
    selection.add(new T.LineSegments(edges,new T.LineBasicMaterial({color:0xffbd60,toneMapped:false})));
    pick(b);
  }
  const api={active:false,async open(){
    api.active=true;controls.enabled=true;
    camera.position.set(1530,1530,2220);controls.target.set(0,0,390);controls.update();
    api.aerial();
    if(!loading){
      loading=fetch('/district.json').then(r=>{if(!r.ok)throw Error('Neighborhood unavailable');return r.json();}).then(d=>{drawBuildings(d);data=d;loaded(d);})
      .catch(e=>{loading=null;error(e);});
    } else if(data)loaded(data);
    return loading;
  },close(){api.active=false;motion=null;controls.enabled=false;},aerial(){go(new T.Vector3(935,1040,1470),new T.Vector3(-60,0,510),1800);},
  low(){go(new T.Vector3(415,130,445),new T.Vector3(-10,6,0),1600);},
  focus(){if(selected)go(new T.Vector3(selected.c[0]+74,selected.height+45,selected.c[1]+81),new T.Vector3(selected.c[0],selected.height/2,selected.c[1]),950);},
  theme(blue){resetColor(blue?bluehour:daylight);},
  draw(t,aspect){
    if(camera.aspect!==aspect){camera.aspect=aspect;camera.updateProjectionMatrix();}
    if(motion){const a=Math.min(1,(t-motion.t)/motion.ms),f=a*a*(3-2*a);
      camera.position.copy(motion.from).lerp(motion.to,f);controls.target.copy(motion.aim0).lerp(motion.aim,f);camera.lookAt(controls.target);
      if(a>=1)motion=null;
    }else controls.update();
    pin.rotation.y=t/1400;ripple.scale.setScalar(1+.13*Math.sin(t/480));
    renderer.render(scene,camera);
  }};
  canvas.addEventListener('pointerdown',e=>{if(api.active)down=[e.clientX,e.clientY];});
  canvas.addEventListener('pointerup',e=>{
    if(!api.active||!block||!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>6)return;
    const r=canvas.getBoundingClientRect(),rc=new T.Raycaster();
    rc.setFromCamera(new T.Vector2(2*(e.clientX-r.left)/r.width-1,1-2*(e.clientY-r.top)/r.height),camera);
    const hits=rc.intersectObjects([pin,block],false);
    if(!hits.length)return;
    if(hits[0].object===pin){enter();return;}
    const n=hits[0].faceIndex;
    let a=0,z=ranges.length-1;
    while(a<z){const c=(a+z)>>1;if(n<ranges[c].last)z=c;else a=c+1;}
    choose(ranges[a].b);
  });
  return api;
}

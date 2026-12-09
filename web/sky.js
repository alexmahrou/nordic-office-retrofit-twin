import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
const d=Math.PI/180, lat=60.47472, lon=25.09493;
export const site=(r)=>new T.Vector3(r*Math.cos(lat*d)*Math.cos(lon*d),r*Math.sin(lat*d),-r*Math.cos(lat*d)*Math.sin(lon*d));
function earthTexture(features){
  const cv=document.createElement('canvas');cv.width=2048;cv.height=1024;
  const c=cv.getContext('2d'),X=x=>cv.width*(x+180)/360,Y=y=>cv.height*(90-y)/180;
  c.fillStyle='#0b253a';c.fillRect(0,0,cv.width,cv.height);
  for(const f of features){
    const polys=f.geometry?.type==='Polygon'?[f.geometry.coordinates]:f.geometry?.type==='MultiPolygon'?f.geometry.coordinates:[];
    for(const poly of polys){
      c.beginPath();
      for(const ring of poly){ring.forEach(([x,y],i)=>i?c.lineTo(X(x),Y(y)):c.moveTo(X(x),Y(y)));c.closePath();}
      c.fillStyle='#426c78';c.fill('evenodd');c.strokeStyle='#78a2ab';c.lineWidth=.65;c.stroke();
    }
  }
  c.strokeStyle='rgba(150,200,214,.2)';c.lineWidth=.85;c.beginPath();
  for(let x=-180;x<=180;x+=15){c.moveTo(X(x),0);c.lineTo(X(x),cv.height);}
  for(let y=-75;y<=75;y+=15){c.moveTo(0,Y(y));c.lineTo(cv.width,Y(y));}
  c.stroke();
  const tex=new T.CanvasTexture(cv);tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=4;
  return tex;
}
export function globe(renderer,dom,onEnter){
  const scene=new T.Scene(),camera=new T.PerspectiveCamera(38,1,.1,100);
  const ctrl=new OrbitControls(camera,dom);ctrl.enabled=false;ctrl.enableDamping=true;ctrl.enablePan=false;ctrl.minDistance=4.8;ctrl.maxDistance=15;
  const world=new T.Mesh(new T.SphereGeometry(2.35,96,64),new T.MeshBasicMaterial({color:0x214251,toneMapped:false}));
  const shell=new T.Mesh(new T.SphereGeometry(2.4,96,64),new T.MeshBasicMaterial({color:0x5dcbfc,side:T.BackSide,transparent:true,opacity:.35,toneMapped:false}));
  scene.add(world,shell);
  const pin=new T.Mesh(new T.SphereGeometry(.073,20,16),new T.MeshBasicMaterial({color:0xffc867,toneMapped:false}));
  pin.position.copy(site(2.39));scene.add(pin);
  const rings=new T.Mesh(new T.RingGeometry(.087,.107,48),new T.MeshBasicMaterial({color:0xffd480,side:T.DoubleSide,toneMapped:false}));
  rings.position.copy(site(2.43));
  rings.quaternion.setFromUnitVectors(new T.Vector3(0,0,1),rings.position.clone().normalize());scene.add(rings);
  const stars=[];
  for(let i=0;i<440;i++){const f=(i+.5)/440, z=2*f-1, q=i*2.39996323, r=22*Math.sqrt(1-z*z);stars.push(r*Math.cos(q),22*z,r*Math.sin(q));}
  const starGeo=new T.BufferGeometry();starGeo.setAttribute('position',new T.Float32BufferAttribute(stars,3));
  scene.add(new T.Points(starGeo,new T.PointsMaterial({color:0x8194a9,size:.055,sizeAttenuation:true,toneMapped:false})));
  let rising=null,exiting=false,textureLoading=null,press;
  const api={active:false, async open(){
    api.active=true;exiting=false;ctrl.enabled=true;ctrl.target.set(0,0,0);camera.position.set(7.7,3.9,3.1);ctrl.update();
    if(!textureLoading){
      textureLoading=fetch('/world.geojson').then(r=>{if(!r.ok)throw Error('Map data unavailable');return r.json();}).then(f=>{
        world.material.color.set(0xffffff);world.material.map=earthTexture(f.features);world.material.needsUpdate=true;
      }).catch(()=>{textureLoading=null;document.getElementById('globe-status').textContent='Map data unavailable. You can still open the study.';});
    }
    return textureLoading;
  },close(){api.active=false;exiting=false;rising=null;ctrl.enabled=false;},enter(){
    if(exiting)return;exiting=true;ctrl.enabled=false;
    rising={time:performance.now(),from:camera.position.clone(),to:site(2.73),aim:site(2.31)};
  },draw(t,aspect){
    camera.aspect=aspect;camera.updateProjectionMatrix();
    if(rising){
      const f=Math.min(1,(t-rising.time)/1160),a=f*f*(3-2*f);
      camera.position.copy(rising.from).lerp(rising.to,a);camera.lookAt(rising.aim.clone().multiplyScalar(a));
      if(f>=1){api.close();onEnter();}
    }else ctrl.update();
    const s=1+.18*Math.sin(t/275);rings.scale.setScalar(s);
    renderer.render(scene,camera);
  }};
  dom.addEventListener('pointerdown',e=>{if(api.active)press=[e.clientX,e.clientY];});
  dom.addEventListener('pointerup',e=>{
    if(!api.active||exiting||!press||Math.hypot(e.clientX-press[0],e.clientY-press[1])>6)return;
    const r=dom.getBoundingClientRect(),p=pin.position.clone().project(camera);
    const front=pin.position.dot(camera.position)>pin.position.lengthSq();
    if(front&&Math.hypot(e.clientX-(r.left+(p.x+1)*r.width/2),e.clientY-(r.top+(1-p.y)*r.height/2))<31)api.enter();
  });
  return api;
}

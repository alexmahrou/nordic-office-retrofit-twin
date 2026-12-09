import * as T from 'three';
const between=(x,z,ring)=>{
  let inside=false;
  for(let i=0,j=ring.length-1;i<ring.length;j=i++){
    const [a,b]=ring[i],[c,d]=ring[j];
    if((b>z)!==(d>z)&&x<(c-a)*(z-b)/(d-b)+a)inside=!inside;
  }
  return inside;
};
const inPoly=(x,z,rings)=>between(x,z,rings[0])&&!rings.slice(1).some(p=>between(x,z,p));
export function canopy(data){
  const stand=[];
  let state=18795;
  const rand=()=>{state=(Math.imul(1664525,state)+1013904223)>>>0;return state/4294967296;};
  const bins=new Map(),cell=32;
  for(const b of data.buildings){
    const ring=b.rings[0],xs=ring.map(p=>p[0]),zs=ring.map(p=>p[1]);
    const minx=Math.min(...xs),maxx=Math.max(...xs),minz=Math.min(...zs),maxz=Math.max(...zs);
    for(let i=Math.floor(minx/cell);i<=Math.floor(maxx/cell);i++)
      for(let j=Math.floor(minz/cell);j<=Math.floor(maxz/cell);j++){
        const k=i+','+j;if(!bins.has(k))bins.set(k,[]);bins.get(k).push(b.rings);
      }
  }
  for(const p of data.land.filter(p=>p.kind==='forest')){
    const ring=p.rings[0],xs=ring.map(p=>p[0]),zs=ring.map(p=>p[1]);
    const minx=Math.min(...xs),maxx=Math.max(...xs),minz=Math.min(...zs),maxz=Math.max(...zs);
    for(let u=minx;u<maxx;u+=13)for(let v=minz;v<maxz;v+=13){
      const x=u+rand()*13,z=v+rand()*13,k=Math.floor(x/cell)+','+Math.floor(z/cell);
      if(!inPoly(x,z,p.rings)||(bins.get(k)||[]).some(r=>inPoly(x,z,r)))continue;
      if(data.water.some(q=>inPoly(x,z,q.rings)))continue;
      stand.push([x,z,4+rand()*7,.88+rand()*.4]);
    }
  }
  const group=new T.Group(),dummy=new T.Object3D(),color=new T.Color();
  // Illustrative trees only within mapped forest envelopes; not surveyed tree locations.
  const trees=new T.InstancedMesh(new T.ConeGeometry(2.6,10,6,1),new T.MeshStandardMaterial({color:0xa1d0b2,roughness:.92}),stand.length);
  trees.userData.description='Illustrative canopy inside mapped ESA WorldCover forest';
  trees.receiveShadow=true;
  for(let i=0;i<stand.length;i++){
    const [x,z,h,s]=stand[i];dummy.position.set(x,h/2,z);dummy.scale.set(s,h/10,s);dummy.rotation.set(0,rand()*6.28,0);dummy.updateMatrix();
    trees.setMatrixAt(i,dummy.matrix);trees.setColorAt(i,color.setHSL(.35+rand()*.09,.31,.20+rand()*.13));
  }
  group.add(trees);return group;
}

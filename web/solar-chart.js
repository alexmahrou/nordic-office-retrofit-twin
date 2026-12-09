/** Daily before/after graph for actual held-out seasonal aperture data. */
const ns='http://www.w3.org/2000/svg';
export const KBTU=3.412141633;
export const SQFT=10.7639104167;
export const FT=3.280839895;
export const IN=39.3700787402;
export const DNI_US=.3169983306;
const integer=new Intl.NumberFormat('en-US',{maximumFractionDigits:0});
const dateFormat=new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric',timeZone:'UTC'});
const get=id=>document.getElementById(id);
const label=i=>dateFormat.format(new Date(i+'T00:00:00Z'));
const show=n=>integer.format(n);

function el(name,props={},text){
  const node=document.createElementNS(ns,name);
  for(const [k,v] of Object.entries(props))node.setAttribute(k,String(v));
  if(text!==undefined)node.textContent=text;
  return node;
}

export function solarChart(request){
  const plot=get('solar-plot'),slider=get('solar-day'),status=get('solar-status');
  const seasons=[get('solar-summer'),get('solar-winter')];
  const coords={left:34,right:297,top:12,bottom:95};
  let sequence=0,season='summer',query=null,active=null;
  const state=name=>{ for(const b of seasons)b.setAttribute('aria-pressed',String(b.id==='solar-'+name)); };
  function setIndex(raw){
    if(!active)return;
    const {n,d,px,py,rule,points}=active;
    const k=Math.min(n-1,Math.max(0,Number(raw)||0));
    slider.value=k;
    slider.setAttribute('aria-valuetext',label(d.dates[k])+', '+show(d.proposedKwh[k]*KBTU)+' kBtu with proposal');
    const x=px(k);
    rule.setAttribute('x1',x);rule.setAttribute('x2',x);
    for(const [j,list] of [d.baselineKwh,d.proposedKwh].entries()){
      points[j].setAttribute('cx',x);points[j].setAttribute('cy',py(list[k]*KBTU));
    }
    get('solar-selected-date').textContent=label(d.dates[k]);
    get('solar-daily-existing').textContent=show(d.baselineKwh[k]*KBTU);
    get('solar-daily-proposed').textContent=show(d.proposedKwh[k]*KBTU);
    get('solar-daily-blocked').textContent=show(d.blockedKwh[k]*KBTU);
  }
  function render(d){
    const n=d.dates.length,{left,right,top,bottom}=coords;
    const high=Math.max(1,...d.baselineKwh)*KBTU;
    const step=10**Math.floor(Math.log10(high/3));
    const interval=[1,2,2.5,5,10].map(x=>x*step).find(x=>3*x>=high);
    const ymax=interval*3;
    const px=i=>left+(right-left)*i/(n-1);
    const py=v=>bottom-(bottom-top)*v/ymax;
    const point=(v,i)=>px(i).toFixed(1)+','+py(v*KBTU).toFixed(1);
    const above=d.baselineKwh.map(point),below=d.proposedKwh.map(point);
    const g=el('g');
    for(let i=0;i<=3;i++){
      const value=interval*i,y=py(value);
      g.append(el('line',{x1:left,x2:right,y1:y,y2:y,class:'solar-grid'}));
      g.append(el('text',{x:left-5,y:y+3,'text-anchor':'end',class:'solar-axis'},show(value)));
    }
    const ticks=[0,...d.dates.map((key,i)=>key.endsWith('-01')?i:-1).filter(i=>i>0),n-1];
    for(const [j,i] of ticks.entries()){
      const edge=j===0?'start':j===ticks.length-1?'end':'middle';
      g.append(el('text',{x:px(i),y:111,'text-anchor':edge,class:'solar-axis'},label(d.dates[i])));
    }
    g.append(el('polygon',{points:above.concat([...below].reverse()).join(' '),class:'solar-band'}));
    g.append(el('polyline',{points:above.join(' '),class:'solar-existing'}));
    g.append(el('polyline',{points:below.join(' '),class:'solar-proposal'}));
    const rule=el('line',{y1:top,y2:bottom,class:'solar-rule'});
    const points=[el('circle',{r:3,class:'solar-dot-before'}),el('circle',{r:3,class:'solar-dot-after'})];
    g.append(rule,...points);
    plot.replaceChildren(g);
    active={d,n,px,py,rule,points};
    slider.max=n-1;slider.disabled=false;
    const peak=d.blockedKwh.indexOf(Math.max(...d.blockedKwh));
    setIndex(peak);
    status.textContent=show(d.totalBlockedKwh*KBTU)+' kBtu of direct sun blocked';
    plot.setAttribute('aria-label','2024 '+d.season+' daily modeled solar exposure, existing versus proposal, in kBtu per day.');
  }
  async function refresh(q){
    query=q;
    const id=++sequence;
    active=null;slider.disabled=true;
    plot.replaceChildren();
    status.textContent='Loading daily weather series…';
    for(const name of ['solar-selected-date','solar-daily-existing','solar-daily-proposed','solar-daily-blocked'])get(name).textContent='–';
    try {
      const search=new URLSearchParams(q);search.set('season',season);
      const d=await request('/api/timeseries?'+search);
      if(id===sequence)render(d);
    }catch(e){if(id===sequence)status.textContent='Daily weather series unavailable.';}
  }
  for(const b of seasons)b.onclick=()=>{season=b.id.endsWith('summer')?'summer':'winter';state(season);if(query)refresh(query);};
  slider.oninput=()=>setIndex(slider.value);
  function pointer(e){
    if(!active)return;
    const rect=plot.getBoundingClientRect();
    const scale=Math.min(rect.width/305,rect.height/118);
    const x=(e.clientX-rect.left-(rect.width-305*scale)/2)/scale;
    setIndex(Math.round((x-coords.left)/(coords.right-coords.left)*(active.n-1)));
  }
  plot.addEventListener('pointermove',e=>{if(e.pointerType==='mouse')pointer(e);});
  plot.addEventListener('pointerdown',pointer);
  return {refresh};
}

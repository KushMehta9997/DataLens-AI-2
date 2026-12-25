import {useEffect,useRef} from 'react';
import {ArrowDownRight,ArrowRight,ScanLine,ShieldCheck,BarChart3,Workflow} from 'lucide-react';

/** A procedural, depth-sorted data lens. No external assets or network calls. */
function DataSculpture(){
 const canvas=useRef<HTMLCanvasElement>(null);
 useEffect(()=>{
  const el=canvas.current;if(!el)return;const ctx=el.getContext('2d');if(!ctx)return;
  const media=matchMedia('(prefers-reduced-motion: reduce)');let frame=0,w=1,h=1,ratio=1,last=0,phase=0,mx=0,my=0,px=0,py=0;
  const points=Array.from({length:1150},(_,i)=>{
   const y=1-2*(i+.5)/1150,r=Math.sqrt(1-y*y),a=i*Math.PI*(3-Math.sqrt(5));
   return {x:r*Math.cos(a),y,z:r*Math.sin(a),i};
  });
  function resize(){const b=el!.getBoundingClientRect();w=Math.max(1,b.width);h=Math.max(1,b.height);ratio=Math.min(devicePixelRatio||1,2);el!.width=Math.round(w*ratio);el!.height=Math.round(h*ratio);if(media.matches)draw(performance.now());}
  function move(e:PointerEvent){const b=el!.getBoundingClientRect();mx=(e.clientX-b.left)/w-.5;my=(e.clientY-b.top)/h-.5;}
  function leave(){mx=0;my=0;}
  function draw(t:number){
   if(!media.matches&&t-last<28){frame=requestAnimationFrame(draw);return;}
   const dt=last?Math.min(t-last,100):0;last=t;if(!media.matches)phase+=dt*.00037;
   px+=(mx-px)*.06;py+=(my-py)*.06;
   const c=ctx!,cx=w*.51,cy=h*.49,R=Math.min(w*.36,h*.33),ry=phase+px*.7,rx=-.24+py*.5;
   c.setTransform(ratio,0,0,ratio,0,0);c.clearRect(0,0,w,h);
   const glow=c.createRadialGradient(cx,cy,R*.15,cx,cy,R*1.85);glow.addColorStop(0,'rgba(29,85,248,.24)');glow.addColorStop(.55,'rgba(31,78,202,.09)');glow.addColorStop(1,'rgba(0,0,0,0)');c.fillStyle=glow;c.fillRect(0,0,w,h);
   function project(x:number,y:number,z:number){const xx=x*Math.cos(ry)+z*Math.sin(ry),zz=-x*Math.sin(ry)+z*Math.cos(ry),yy=y*Math.cos(rx)-zz*Math.sin(rx),depth=y*Math.sin(rx)+zz*Math.cos(rx),k=3.6/(3.6-depth);return {x:cx+xx*R*k,y:cy+yy*R*k,z:depth,k};}
   // Elliptical orbital paths sit around the point cloud, suggesting dimensional analysis.
   for(let ring=0;ring<3;ring++){c.beginPath();for(let i=0;i<=180;i++){const a=i/180*Math.PI*2,tilt=.55+ring*.55;const p=project(Math.cos(a)*1.28,Math.sin(a)*Math.sin(tilt)*1.28,Math.sin(a)*Math.cos(tilt)*1.28);i?c.lineTo(p.x,p.y):c.moveTo(p.x,p.y);}c.strokeStyle=ring===1?'rgba(104,163,255,.35)':'rgba(95,140,255,.15)';c.lineWidth=1;c.stroke();}
   const projected=points.map(v=>({...project(v.x*(1+.05*Math.sin(v.y*12+phase*3)),v.y,v.z*(1+.05*Math.sin(v.y*12+phase*3))),i:v.i})).sort((a,b)=>a.z-b.z);
   for(const p of projected){const strength=(p.z+1)/2,lit=.25+strength*.72;const rr=(.65+strength*1.06)*p.k;c.beginPath();c.arc(p.x,p.y,rr,0,Math.PI*2);c.fillStyle=p.i%17===0?'rgba(226,240,255,'+lit+')':'rgba('+Math.round(54+strength*79)+','+Math.round(112+strength*79)+',255,'+lit+')';c.fill();}
   // Small traveling satellites make the surrounding rings feel alive.
   for(let i=0;i<5;i++){const a=phase*(i%2?1:-1)*1.7+i*1.257,tilt=.55+(i%3)*.55;const p=project(Math.cos(a)*1.28,Math.sin(a)*Math.sin(tilt)*1.28,Math.sin(a)*Math.cos(tilt)*1.28);c.beginPath();c.arc(p.x,p.y,3.1*p.k,0,Math.PI*2);c.shadowBlur=13;c.shadowColor='#78aaff';c.fillStyle='#e3efff';c.fill();c.shadowBlur=0;}
   if(!media.matches)frame=requestAnimationFrame(draw);
  }
  const obs=new ResizeObserver(resize);obs.observe(el);el.addEventListener('pointermove',move);el.addEventListener('pointerleave',leave);
  const motion=()=>{cancelAnimationFrame(frame);last=0;draw(performance.now());};media.addEventListener('change',motion);resize();if(!media.matches)frame=requestAnimationFrame(draw);
  return()=>{cancelAnimationFrame(frame);obs.disconnect();el.removeEventListener('pointermove',move);el.removeEventListener('pointerleave',leave);media.removeEventListener('change',motion);};
 },[]);
 return <div className="sculpture" aria-hidden="true"><div className="sculpture-grid"/><canvas ref={canvas}/><div className="sculpture-halo"/><span className="sculpture-tag tag-one"><i/> SIGNAL / 01</span><span className="sculpture-tag tag-two">RAW → REFINED</span><div className="sculpture-data"><span>OBJECTIVE 02</span><strong>CLARITY<span>_</span></strong><div className="signal-bars">{Array.from({length:16},(_,i)=><i key={i} style={{height:12+((i*19)%34)+'px',animationDelay:i*.07+'s'}}/>)}</div></div><span className="sculpture-corner">01 — 02<br/>INTELLIGENCE SYSTEM</span></div>
}
export default function Welcome({onEnter}:{onEnter:()=>void}){
 return <main className="welcome-shell"><div className="welcome-grid"/><header className="welcome-header"><div className="welcome-brand"><span className="brand-icon"><ScanLine size={27}/></span><span>DataLens<span className="brand-ai">.AI</span></span></div><span className="welcome-version"><i/> LOCAL INTELLIGENCE / 2.0</span></header><section className="welcome-main"><div className="welcome-copy"><div className="welcome-kicker"><span>01</span> WELCOME TO YOUR DATA WORKSPACE</div><h1><span>DataLens<span className="welcome-dot">.</span></span><span className="welcome-headline">See beyond<br/>the numbers.</span></h1><p>Turn raw data into meaningful insights. Explore what matters, transform what needs to change, and make better decisions with confidence.</p><button className="enter-button" onClick={onEnter}><span>Enter workspace</span><span className="enter-arrow"><ArrowRight size={22}/></span></button><div className="welcome-private"><ShieldCheck size={17}/> Your data stays yours. Built for clarity.</div></div><DataSculpture/></section><footer className="welcome-footer"><div className="welcome-track"><BarChart3 size={20}/><span><b>01 / Explore & Understand</b><small>Find the story in your data.</small></span></div><div className="welcome-track"><Workflow size={20}/><span><b>02 / Prepare & Transform</b><small>Make your data ready for what's next.</small></span></div><span className="welcome-index">DESIGNED FOR THE CURIOUS <ArrowDownRight size={18}/></span></footer></main>
}
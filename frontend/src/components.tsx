import { useEffect,useRef,useState } from 'react';
import { ArrowUpRight, ArrowLeft, ArrowRight, Check, CircleAlert, Download, LoaderCircle, Sparkles, ShieldCheck, Search, X } from 'lucide-react';
import type { ChartSpec, Insight, InsightResponse, Preview, Quality, Session, Value } from './types';
import { request,sessionPath } from './api';
export const fmt=(n:number)=>new Intl.NumberFormat('en-US').format(n);
export const pct=(n:number)=>n.toFixed(1)+'%';
export function val(v:Value|undefined){if(v===null||v===undefined||v==='')return '—';if(typeof v==='number')return Number.isInteger(v)?fmt(v):new Intl.NumberFormat('en-US',{maximumFractionDigits:4}).format(v);return String(v)}
export function ErrorBox({message,onDismiss}:{message:string;onDismiss?:()=>void}){return <div className="error-box" role="alert"><CircleAlert size={18}/><span>{message}</span>{onDismiss&&<button className="icon-button" onClick={onDismiss} aria-label="Dismiss error"><X size={17}/></button>}</div>}
export function Busy({label='Working…'}:{label?:string}){return <span className="busy"><LoaderCircle className="spin" size={17}/>{label}</span>}
export function LoadingPanel({title,detail}:{title:string;detail:string}){return <div className="loading-panel stage-enter" role="status" aria-live="polite"><div className="loading-copy"><span className="loader-orb" aria-hidden="true"><i/><i/><i/><b/></span><div><strong>{title}</strong><p>{detail}</p></div><span className="micro loader-status"><i/> PROCESSING</span></div><div className="loading-track" role="progressbar" aria-label={title}><i/><b/></div></div>}
export type GuideStage={title:string;detail:string};
export function GuideSteps({steps,step,max,onChange,disabled=false}:{steps:GuideStage[];step:number;max:number;onChange:(n:number)=>void;disabled?:boolean}){return <div className="guide" aria-label="Guided progress"><div className="guide-head"><span className="micro">YOUR PROGRESS</span><span>Step {step} of {steps.length}</span></div><div className="guide-track" role="progressbar" aria-label="Current step" aria-valuemin={0} aria-valuemax={steps.length} aria-valuenow={step}><i style={{width:(step/steps.length*100)+'%'}}/></div><nav className="guide-steps" style={{gridTemplateColumns:'repeat('+steps.length+', minmax(0, 1fr))'}}>{steps.map((v,i)=><button key={v.title} disabled={disabled||i+1>max} className={'guide-step '+(step===i+1?'current':i+1<step?'completed':'')} aria-current={step===i+1?'step':undefined} onClick={()=>onChange(i+1)}><span className="guide-number">{i+1<step?<Check size={15}/>:String(i+1).padStart(2,'0')}</span><span><b>{v.title}</b><small>{v.detail}</small></span></button>)}</nav></div>}
export function StageNav({back,next,nextLabel='Continue',disabled=false}:{back?:()=>void;next?:()=>void;nextLabel?:string;disabled?:boolean}){return <div className="stage-nav">{back?<button className="btn outline" onClick={back} disabled={disabled}><ArrowLeft size={17}/> Back</button>:<span/>}{next&&<button className="btn primary" onClick={next} disabled={disabled}>{nextLabel}<ArrowRight size={17}/></button>}</div>}
export function FieldTag({kind}:{kind:string}){return <span className={'field-tag type-'+kind}>{kind}</span>}
export function StatCards({q,showDuplicates=true}:{q:Quality;showDuplicates?:boolean}){
  const list=[['ROWS',fmt(q.rows),'Individual records'],['COLUMNS',fmt(q.columns),'Information fields'],['COMPLETENESS',pct(q.completeness),fmt(q.missing)+' missing cells'],['DUPLICATES',fmt(q.duplicates),'Repeated records']];
  return <div className="stat-grid">{list.slice(0,showDuplicates?4:3).map(([t,n,s],i)=><div className={'stat '+(i===2?'stat-highlight':'')} key={t}><span className="micro">{t}</span><strong>{n}</strong><small>{s}</small></div>)}</div>
}
export function TablePreview({data,title='Sample rows'}:{data:Preview;title?:string}){
  return <section className="panel table-panel"><div className="panel-title"><div><span className="micro">DATA PREVIEW</span><h3>{title}</h3></div><span className="count-chip">{data.rows.length} preview rows</span></div><div className="table-scroll"><table><thead><tr><th>#</th>{data.columns.map((c,i)=><th key={i}>{c}</th>)}</tr></thead><tbody>{data.rows.map((row,i)=><tr key={i}><td className="row-index">{i+1}</td>{row.map((v,j)=><td key={j} title={String(v??'Missing')} className={v===null||v===''?'missing':''}>{val(v)}</td>)}</tr>)}</tbody></table></div><p className="panel-foot">A bounded preview. Downloads contain all eligible records, not just these rows.</p></section>
}
export function ChartCard({spec}:{spec:ChartSpec}){
  const node=useRef<HTMLDivElement>(null),plotRef=useRef<any>(null);const [error,setError]=useState(false),[ready,setReady]=useState(false);
  useEffect(()=>{let cancelled=false;let observer:ResizeObserver|undefined;const el=node.current;if(!el)return;
    import('plotly.js-dist-min').then(async(mod)=>{if(cancelled)return;const Plotly=mod.default;plotRef.current=Plotly;const traces=spec.traces.map(t=>t.type==='scatter'&&t.mode==='lines+markers'?{...t,line:{...(t.line as object),color:'#69a6ff'}}:t);await Plotly.react(el,traces,{autosize:true,height:268,paper_bgcolor:'#171719',plot_bgcolor:'#171719',margin:{l:52,r:16,b:55,t:15},font:{family:'Segoe UI, Arial, sans-serif',color:'#e8e8eb',size:12},xaxis:{title:{text:spec.x_label,font:{size:11}},gridcolor:'#35353b',automargin:true,zeroline:false},yaxis:{title:{text:spec.y_label,font:{size:11}},gridcolor:'#35353b',automargin:true,zeroline:false},showlegend:false,hoverlabel:{bgcolor:'#111',font:{color:'#fff'}},colorway:['#69a6ff','#f1f1f2','#90909b']},{responsive:true,displaylogo:false,displayModeBar:'hover',modeBarButtonsToRemove:['lasso2d','select2d']});
      if(cancelled)return;setReady(true);observer=new ResizeObserver(()=>{if(el.clientWidth>0)try{Plotly.Plots.resize(el)}catch{}});observer.observe(el);
    }).catch(()=>{if(!cancelled)setError(true)});
    return()=>{cancelled=true;observer?.disconnect();if(plotRef.current&&el)plotRef.current.purge(el)}
  },[spec])
  return <article className="panel chart-card"><div className="panel-title"><h3>{spec.title}</h3><ArrowUpRight size={17}/></div>{error?<p className="chart-error">Chart could not render. Try another selection.</p>:<div className="plot-frame">{!ready&&<div className="chart-loading" role="status"><Busy label="Loading chart"/><div className="loading-track"><i/></div></div>}<div className="plot" ref={node} aria-label={spec.title}/></div>}<p className="panel-foot">{spec.note}</p></article>
}
export function InsightCards({items,ai=false}:{items:Insight[];ai?:boolean}){
 return <div className="insight-grid stage-enter">{items.map((v,i)=><article key={i} className="insight-card"><div className="insight-index"><span>{ai?'AI':'FINDING'} / {v.evidence}</span><ArrowUpRight size={15}/></div><h3>{v.title}</h3><p>{v.detail}</p><div className="insight-action"><b>WHAT TO DO NEXT</b><p>{v.action}</p></div></article>)}</div>
}
export function InsightGenerator({session,workflow,initial=[]}:{session:Session;workflow:'a'|'b';initial?:Insight[]}){
 const [data,setData]=useState<InsightResponse|null>(null),[consent,setConsent]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
 async function generate(ai:boolean){setBusy(true);setError('');try{setData(await request<InsightResponse>(sessionPath(session.session_id,'insights'),{workflow,use_ai:ai,consent:ai&&consent}))}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 const local=data?.local||initial;
 function saveInsights(){
   const blocks=[...local,...(data?.ai||[])].map((v,i)=>'## '+(i+1)+'. '+v.title+'\nEvidence: '+v.evidence+'\n\n'+v.detail+'\n\nNext action: '+v.action);
   const md='# DataLens insight report\n'+(data?.provider||'Local analytics')+'\n\n'+blocks.join('\n\n')+'\n';
   const url=URL.createObjectURL(new Blob([md],{type:'text/markdown;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='datalens-insights.md';a.click();setTimeout(()=>URL.revokeObjectURL(url),500);
 }
 return <section className="insight-area"><div className="section-head"><div><span className="micro"><Sparkles size={14}/> INSIGHT ENGINE</span><h2>{workflow==='b'?'Practical next steps':'What your data is telling you'}</h2><p>{workflow==='b'?'Find out how to use your cleaned data for business or model training.':'Short findings based on the actual numbers, with a suggested next step.'}</p></div><button className="btn primary" disabled={busy} onClick={()=>generate(false)}>{busy?<Busy label="Analyzing"/>:<><Sparkles size={17}/> {workflow==='b'?'Generate insights':'Refresh insights'}</>}</button></div>
 {busy&&<LoadingPanel title="Finding useful insights" detail="Reviewing the available evidence and preparing clear next steps."/>}{error&&<ErrorBox message={error}/>}
 {local.length>0?<><InsightCards items={local}/><div className="insight-export"><button className="btn outline small" onClick={saveInsights}><Download size={15}/> Download insights report</button></div></>:<div className="empty-card"><Sparkles size={28}/><p>Your insights are ready to generate. No external AI is required.</p></div>}
 <div className="ai-strip"><div><ShieldCheck size={20}/><div><b>Optional Gemini interpretation</b><p>{session.gemini_configured?'Only redacted aggregate counts and type statistics are sent. No raw rows, labels or column names.':'Gemini key is not configured. All local analytics and exports still work.'}</p></div></div><div className="ai-actions"><label className="check-label"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)} disabled={!session.gemini_configured}/> Allow redacted metrics</label><button className="btn outline small" disabled={!consent||!session.gemini_configured||busy} onClick={()=>generate(true)}><Sparkles size={15}/> Ask Gemini</button></div></div>
 {data&&<p className="status-note" role="status">{data.status}</p>}{data?.ai.length? <InsightCards items={data.ai} ai/>:null}
 </section>
}
export function DownloadLink({session,kind,label,primary=false}:{session:Session;kind:string;label:string;primary?:boolean}){
 return <a className={'btn '+(primary?'primary':'outline')} href={'/api'+sessionPath(session.session_id,'download/'+kind)} download><Download size={17}/>{label}</a>
}
export function SearchInput({value,onChange,placeholder}:{value:string;onChange:(s:string)=>void;placeholder:string}){return <div className="search-input"><Search size={17}/><input value={value} onChange={e=>onChange(e.target.value)} placeholder={placeholder} aria-label={placeholder}/>{value&&<button className="icon-button" onClick={()=>onChange('')} aria-label="Clear search"><X size={15}/></button>}</div>}


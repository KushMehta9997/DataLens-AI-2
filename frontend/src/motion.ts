import {flushSync} from 'react-dom';
let activeTransition:{skipTransition:()=>void;finished:Promise<void>}|null=null;
/** Keep existing React state mounted, and animate the actual visual change. */
export function navigateMotion(update:()=>void){
 const doc=document as Document & {startViewTransition?:(callback:()=>void)=>{skipTransition:()=>void;finished:Promise<void>}};
 if(!doc.startViewTransition||matchMedia('(prefers-reduced-motion: reduce)').matches){update();return;}
 activeTransition?.skipTransition();
 try{
  const t=doc.startViewTransition(()=>{flushSync(update);});
  activeTransition=t;t.finished.catch(()=>{}).finally(()=>{if(activeTransition===t)activeTransition=null;});
 }catch{update();}
}

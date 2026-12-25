export async function request<T>(path:string,body?:unknown,method?:string):Promise<T>{
  const isForm=body instanceof FormData;
  const init:RequestInit={method:method || (body===undefined?'GET':'POST'),headers:isForm||body===undefined?{}:{'Content-Type':'application/json'},body:body===undefined?undefined:isForm?body:JSON.stringify(body)};
  let response:Response;
  try{response=await fetch('/api'+path,init)}catch{throw new Error('Unable to connect to the local DataLens server. Start it and try again.')}
  if(!response.ok){const err=await response.json().catch(()=>({detail:'Request failed'}));const detail=err.detail;throw new Error(typeof detail==='string'?detail:Array.isArray(detail)?detail.map((v:any)=>v.msg).join('; '):'Something went wrong. Try again.')}
  return response.json() as Promise<T>;
}
export const sessionPath=(sid:string,part:string)=>'/session/'+encodeURIComponent(sid)+'/'+part;


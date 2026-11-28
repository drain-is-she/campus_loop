export const API=process.env.NEXT_PUBLIC_API_URL||'http://localhost:8000';
export const getSession=()=>{if(typeof window==='undefined')return null;try{return JSON.parse(localStorage.getItem('campusloop-session')||'null')}catch{return null}};
export const setSession=(value:any)=>{localStorage.setItem('campusloop-session',JSON.stringify(value));window.dispatchEvent(new Event('campusloop-auth'))};
export async function api(path:string,options:RequestInit={}){
  const s=getSession();const headers:any={...(options.headers||{})};
  if(!(options.body instanceof FormData))headers['Content-Type']='application/json';
  if(s?.token)headers.Authorization=`Bearer ${s.token}`;
  if(s?.demoUser)headers['X-Demo-User']=String(s.demoUser);
  const res=await fetch(API+path,{...options,headers,cache:'no-store'});
  if(!res.ok){let msg=`Request failed (${res.status})`;try{const data=await res.json();msg=typeof data.detail==='string'?data.detail:JSON.stringify(data.detail)}catch{}throw new Error(msg)}
  if(res.status===204)return null;return res.json();
}
export const qs=(values:Record<string,any>)=>{const p=new URLSearchParams();Object.entries(values).forEach(([k,v])=>{if(v!==undefined&&v!==null&&v!=='')p.set(k,String(v))});return p.toString()};

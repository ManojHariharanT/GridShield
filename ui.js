export const $=id=>document.getElementById(id), esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])), icon=(i,cls='')=>`<svg class="icon ${cls}" aria-hidden="true"><use href="/assets/icons.svg#${i}"/></svg>`;
export const state={source:localStorage.source==='demo'?'demo':'upload',user:null,health:{},csrf:'',recent:null,selected:null,records:[],search:'',page:'',draws:[],format:localStorage.format||'pdf'};
export const write=()=>state.user.role!=='Viewer',admin=()=>state.user.role==='Administrator',pct=(x,d=1)=>(100*x).toFixed(d)+'%',fmt=(x,d=2)=>x==null?'—':Number(x).toLocaleString('en',{maximumFractionDigits:d}),stamp=x=>new Date(x).toLocaleString('en-GB',{dateStyle:'medium',timeStyle:'short'}),iso=d=>d.split('/').map(v=>v.padStart(2,'0')).join('-'),css=v=>getComputedStyle(document.documentElement).getPropertyValue('--'+v).trim()
export const tag=(txt,c='')=>`<span class="tag ${c}">${esc(txt)}</span>`,decision=r=>r.flagged?tag('Review recommended','bad'):tag('No alert','good'),tile=(i,c='')=>`<span class="tile ${c}">${icon(i)}</span>`,button=(i,label,attr='',cls='')=>`<button class="${cls}" ${attr}>${i?icon(i):''}${esc(label)}</button>`,tool=(i,label,attr='')=>button(i,'',`aria-label="${label}" title="${label}" type="button" ${attr}`,'ghost'),
link=(page,label,i='',cls='link')=>`<a class="button ${cls}" href="#${page}">${i?icon(i):''}${esc(label)}</a>`,
options=(pairs,active)=>pairs.map(v=>{let [key,label]=Array.isArray(v)?v:[v,v];return `<option value="${esc(key)}" ${String(key)===String(active)?'selected':''}>${esc(label)}</option>`}).join(''),
head=(title,desc='',actions='')=>`<div class="between"><div><h1>${esc(title)}</h1>${desc?`<p>${esc(desc)}</p>`:''}</div><div class="row">${actions}</div></div>`,
card=(title,body,actions='')=>`<section class="card stack">${title?`<div class="between"><h3>${esc(title)}</h3><div class="row">${actions}</div></div>`:''}${body}</section>`,
empty=(i,t,p,action='')=>`<div class="empty">${tile(i)}<strong>${esc(t)}</strong><p>${esc(p)}</p>${action}</div>`,
table=(heads,rows)=>`<div class="scroll" tabindex="0"><table><thead><tr>${heads.map(x=>`<th>${x}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(x=>`<td>${x??'—'}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`,
stats=pairs=>`<div class="grid">${pairs.map(([k,v])=>`<div class="inset"><p>${esc(k)}</p><h3>${esc(v)}</h3></div>`).join('')}</div>`,
lines=pairs=>pairs.map(([k,v])=>`<div class="between"><span class="sub">${esc(k)}</span><b>${esc(v)}</b></div>`).join(''),
source=()=>`<select aria-label="Record source" data-source>${options([['upload','Uploaded records'],['demo','Demonstration']],state.source)}</select>`,
on=(id,fn,evt='click')=>{if($(id))$(id).addEventListener(evt,e=>Promise.resolve().then(()=>fn(e)).catch(fail))};
let timer;
export function toast(s){clearTimeout(timer);$('notice').textContent=s;$('notice').hidden=false;timer=setTimeout(()=>$('notice').hidden=true,5000)}
export function fail(e){let node=$('modal').open?$('dialogError'):$('error');if(node){node.hidden=false;node.textContent=e.message;node.scrollIntoView({block:'nearest'})}else toast(e.message)}
export function dialog(title,body,submit,accept='Save changes'){const m=$('modal');m.innerHTML=`<form class="stack"><div class="between"><h2>${esc(title)}</h2>${tool('x','Close','id="dismiss"')}</div>${body}<p role="alert" hidden class="message bad" id="dialogError"></p><div class="row end"><button type="button" class="plain" id="cancel">Cancel</button><button>${esc(accept)}</button></div></form>`;$('dismiss').onclick=$('cancel').onclick=()=>m.close();m.querySelector('form').onsubmit=async e=>{e.preventDefault();const b=e.submitter;b.disabled=true;try{await submit(Object.fromEntries(new FormData(e.target)));m.close()}catch(err){fail(err)}finally{b.disabled=false}};m.showModal()}
export async function api(path,data,method=data===undefined?'GET':'POST'){
const r=await fetch(path,{method,headers:{'Content-Type':'application/json','X-CSRF-Token':state.csrf},body:data===undefined?undefined:JSON.stringify(data)});
if(r.status===401&&state.user){location.reload();throw Error('Session expired. Sign in again.')}
if(!r.ok)throw Error((await r.json().catch(()=>({}))).error||'Request failed. Check the local server.')
return r.headers.get('Content-Disposition')?r.blob():r.json()}
export function save(blob,name){const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1500)}
export async function report(kind,params={},format=state.format){save(await api('/api/reports',{source:state.source,kind,format,...params}),`GridShield-${kind}.${format}`)}
export function show(html){$('main').innerHTML=`<div id="error" class="message bad" role="alert" hidden></div>`+html}
export function go(page){if(location.hash==='#'+page)state.render();else location.hash=page}
export function clearCharts(){state.draws.forEach(c=>c.destroy());state.draws=[]}
export const recordButton=r=>button('',r.consumer_id,`data-record="${r.id}"`,'link')
export const statuses=['Pending review','Under investigation','Meter issue identified','Confirmed irregularity','No irregularity found','Closed']
export const roles=['Administrator','Electricity Officer','Viewer']
export const samples=[['normal','Sample A','Routine usage'],['alert','Sample B','Review recommended'],['missed','Sample C','Missed theft example']]

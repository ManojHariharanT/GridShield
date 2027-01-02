import {$,esc,api,state as s,write,admin,button,tool,link,icon,decision,tag,tile,fmt,pct,stamp,source,card,empty,lines,stats,table,options,head,on,go,toast,show,fail,recordButton,report,dialog,statuses,roles} from './ui.js'
export {performancePage,about,help} from './reference.js'
const field=(name,label,type='text',v='',extra='')=>`<label>${label}<input name="${name}" type="${type}" value="${esc(v)}" ${extra}></label>`
export function records(){
 let chosen=new Set(),page=0,sort='id',dir=-1
 show(head('Consumer Records','Review saved screenings and compare a consumer’s previous results.',source())+
 card('',`<form class="row filters" id="filters"><label class="flex">Consumer ID<input type="search" id="search" value="${esc(s.search)}" placeholder="Filter references"></label><label>From<input type="date" id="start"></label><label>To<input type="date" id="end"></label><label>Decision<select id="decision">${options([['','All'],[0,'No alert'],[1,'Review recommended']])}</select></label><label>Investigation<select id="status">${options([['','All'],'None',...statuses])}</select></label></form>
 <div class="between"><b id="matches"></b><div class="row"><select id="format" aria-label="Export format">${options(['csv','json','pdf'],s.format)}</select>${button('download','Export selected','id="selected" disabled','alt')}</div></div>
 <div id="rows"></div><div class="between"><small id="pages"></small><div class="row">${button('chevron-left','Previous','id="prev"','plain')}${button('chevron-right','Next','id="next"','plain')}</div></div>`))
 s.search=''
 function redraw(){
 const from=$('start').value,to=$('end').value,filter=$('search').value.trim().toLowerCase(),flag=$('decision').value,status=$('status').value
 const list=s.records.filter(x=>x.consumer_id.toLowerCase().includes(filter)&&(!from||x.analysis_date.slice(0,10)>=from)&&(!to||x.analysis_date.slice(0,10)<=to)&&(!flag||x.flagged==flag)&&(!status||(x.status||'None')===status))
 list.sort((a,b)=>dir*(typeof a[sort]==='number'?a[sort]-b[sort]:String(a[sort]).localeCompare(String(b[sort]))))
 const slice=list.slice(page*10,page*10+10)
 $('matches').textContent=list.length+' results · '+chosen.size+' selected'
 $('pages').textContent=`Page ${page+1} of ${Math.max(1,Math.ceil(list.length/10))} · dates in UTC`
 $('prev').disabled=!page;$('next').disabled=page*10+10>=list.length;$('selected').disabled=!chosen.size
 const cols=[['consumer_id','Consumer ID'],['analysis_date','Analysis date (UTC)'],['average','Mean'],['observed_days','Available'],['missing_days','Missing'],['score','Score'],['flagged','Decision'],['status','Investigation'],['model_version','Model']]
 $('rows').innerHTML=slice.length?table(['<input id="all" aria-label="Select page" type="checkbox">',...cols.map(([key,t])=>button('arrow-up-down',t,`data-sort="${key}"`,'link')),'Actions'],slice.map(x=>[`<input type="checkbox" aria-label="Select record ${x.id}" data-select="${x.id}" ${chosen.has(x.id)?'checked':''}>`,recordButton(x),x.analysis_date.slice(0,16).replace('T',' '),fmt(x.average),x.observed_days,pct(x.missing_days/x.timesteps),pct(x.score,2),decision(x),x.status||'None',esc(x.model_version),tool('file-down','PDF',`data-pdf="${x.id}"`)+(admin()?tool('trash-2','Delete analysis',`data-delete="${x.id}"`):'')])):empty('search','No matching analyses','Change the filters or select another record source.')
 if($('all'))$('all').checked=slice.every(x=>chosen.has(x.id))
 $('rows').onclick=async e=>{let d=e.target.closest('button,input')?.dataset;if(!d)return
 if(d.sort){sort=d.sort;dir*=-1;redraw()}
 if(d.select||e.target.id==='all'){for(const id of d.select?[+d.select]:slice.map(x=>x.id)){if(e.target.checked)chosen.add(id);else chosen.delete(id)}redraw()}
 if(d.pdf)report('individual',{id:+d.pdf},'pdf').catch(fail)
 if(d.delete)dialog('Delete this analysis?','<p>This also removes its readings, notes and case history. The audit event remains.</p>',async()=>{await api('/api/analyses/'+d.delete,{},'DELETE');s.selected=s.recent=null;await s.render()},'Delete permanently')}
 }
 $('filters').onsubmit=e=>e.preventDefault();on('filters',()=>{page=0;redraw()},'input')
 on('prev',()=>{page--;redraw()});on('next',()=>{page++;redraw()});on('selected',()=>report('bulk',{ids:[...chosen]},$('format').value));redraw()
}


export async function users(){
 const {users}=await api('/api/users')
 show(head('User Management','Only administrators can create local accounts.',button('plus','Add user','id="new"'))+card('Workspace accounts',table(['Username','Email','Role','Status','Last login',''],users.map(u=>[esc(u.username),esc(u.email),u.role,tag(u.is_active?'Active':'Disabled',u.is_active?'good':''),u.last_login?stamp(u.last_login):'Never',button('pencil','Edit',`data-edit="${u.id}"`,'plain')]))))
 function edit(u){dialog(u?'Edit '+u.username:'Create local account',
 (u?`<label>Status<select name="is_active">${options([[1,'Active'],[0,'Disabled']],u.is_active)}</select></label>`:field('username','Username','text','','required')+field('email','Email','email','','required'))+
 `<label>Role<select name="role">${options(roles,u?.role||'Viewer')}</select></label>`+field('password',u?'New password (leave blank to keep current)':'Password','password','',`autocomplete="new-password" minlength="12" ${u?'':'required'}`)+`<small>Use 12 or more characters. Editing an account ends all its sessions.</small>`,async d=>{await api('/api/users',{...d,id:u?.id});if(u?.id===s.user.id)location.reload();else await users()},u?'Update user':'Create account')}
 on('new',()=>edit());document.querySelectorAll('[data-edit]').forEach(b=>b.onclick=()=>edit(users.find(x=>x.id==b.dataset.edit)))
}
export async function settings(){
 const h=s.health,d=admin()?await api('/api/settings'):null
 show(head('Settings','GridShield 2.0 · Local workspace')+`<div class="two">${card('Preferences',`<label>Appearance<select id="mode">${options(['light','dark'],localStorage.theme)}</select></label><label>Default report format<select id="default">${options(['pdf','csv','json'],s.format)}</select></label><p>Preferences are stored on this browser.</p>`)}
 ${card('System diagnostics',lines([['Model',h.version],['Status',h.message],['Review threshold',h.ready?pct(h.threshold,5):'Unavailable'],['Daily inputs',h.timesteps],['Database',s.dashboard.database],['Raw upload retention',s.dashboard.retention+' days']]),link('performance','Model versions','cpu'))}</div>`+
 (d?`<div class="two">${card('Data retention',`<p>Raw uploads are opt-in. Expired readings are removed on the next API request. Summaries and separate backups remain.</p><label>Retention days<input id="days" type="number" min="1" max="3650" value="${d.retention}"></label>${button('save','Apply retention','id="apply"','alt')}`)}
 ${card('Local backups',`<p>Database · ${fmt(d.bytes/1024)} KB. Store backups securely. They contain account hashes and saved analyses.</p>${button('database','Create backup','id="backup"')}${d.backups.length?`<label>Snapshot<select id="snapshot">${options(d.backups)}</select></label>${button('rotate-ccw','Restore backup','id="restore"','plain')}`:''}`)}</div>
 ${card('Audit log · last 100 events',table(['Date','User','Action','Resource','Reference'],d.audit.map(a=>[stamp(a.timestamp),esc(a.username||'System'),esc(a.action),esc(a.resource_type),esc(a.resource_id)])))}`:''))
 on('mode',()=>{$('theme').click()},'change');on('default',()=>{s.format=localStorage.format=$('default').value;toast('Preference saved')},'change')
 const update=async data=>{await api('/api/settings',data);toast('Settings updated');s.selected=s.recent=null;await s.render()}
 on('backup',()=>update({action:'backup'}))
 on('apply',()=>dialog('Apply retention?','<p>Older uploaded readings will be removed immediately. Back up first if you need them.</p>',()=>update({action:'retention',days:$('days').value}),'Apply'))
 on('restore',()=>dialog('Restore local backup?',`<p>Replace the database, reset the active model to V1 and sign everyone out. A safety copy will be made first. Sign in with an account from the backup.</p>`+field('password','Current administrator password','password','','required'),async data=>{await api('/api/settings',{action:'restore',file:$('snapshot').value,...data});location.reload()},'Restore'))
}


export async function cases(){
 const data=await api('/api/investigations?source='+s.source)
 show(head('Investigation Queue','Prioritise alerts by screening score. Confirm outcomes through independent review.',source())+card('Case register',`<div class="row filters"><input aria-label="Consumer search" placeholder="Search consumer ID" type="search" id="caseSearch"><select id="caseFilter" aria-label="Case status">${options([['','All statuses'],'No case',...statuses])}</select><select id="priority" aria-label="Priority">${options(['Highest score','Most recent'])}</select></div><div id="cases"></div>`))
 async function edit(r){
 const c=data.cases.find(c=>c.analysis_id===r.id),history=c?(await api('/api/investigations/'+c.id)).history:[]
 dialog(c?'Update investigation':'Create investigation',`<p>${esc(r.consumer_id)} · ${pct(r.score,2)} · Review recommended</p>
 <label>Status<select name="status">${options(statuses,c?.status)}</select></label><label>Assign reviewer<select name="assigned_to">${options([['','Unassigned'],...data.reviewers.map(u=>[u.id,u.username])],c?.assigned_to)}</select></label>
 ${field('inspection_date','Inspection date','date',c?.inspection_date)}${field('evidence','Evidence reference','text',c?.evidence,'maxlength="240"')}
 <label>Reviewer notes<textarea name="notes" maxlength="2000">${esc(c?.notes)}</textarea></label>${field('outcome','Human investigation outcome','text',c?.outcome,'maxlength="500"')}
 ${history.length?`<details><summary>Status history</summary>${history.map(x=>`<div class="rule"><b>${esc(x.new_status)}</b> · ${esc(x.actor)} · ${stamp(x.changed_at)}<p>${esc(x.notes)} ${esc(x.outcome)}</p></div>`).join('')}</details>`:''}`,async d=>{await api('/api/investigations',{...d,id:c?.id,revision:c?.revision,analysis_id:r.id});await s.render();toast('Investigation saved')},c?'Save review':'Create case')
 }
 function draw(){
 let a=s.records.filter(r=>r.flagged&&r.consumer_id.toLowerCase().includes($('caseSearch').value.toLowerCase())&&(!$('caseFilter').value||$('caseFilter').value===(r.status||'No case')))
 if($('priority').value==='Highest score')a.sort((a,b)=>Number(a.status==='Closed')-Number(b.status==='Closed')||b.score-a.score)
 $('cases').innerHTML=a.length?table(['Consumer','Priority score','Case status','Reviewer','Last review','Action'],a.map(r=>[recordButton(r),pct(r.score,2),tag(r.status||'No case',r.status==='Closed'?'good':'warn'),esc(r.reviewer||'Unassigned'),r.reviewed_at?stamp(r.reviewed_at):'—',write()?button(r.status?'pencil':'plus',r.status?'Review':'Create case',`data-case="${r.id}"`,'alt'):recordButton(r)])):empty('clipboard-list','No matching alerts','Alerts remain separate from human investigation outcomes.')
 document.querySelectorAll('[data-case]').forEach(b=>b.onclick=()=>edit(a.find(x=>x.id==b.dataset.case)).catch(fail))
 }
 for(const id of ['caseSearch','caseFilter','priority'])on(id,draw,'input');draw()
}
export function reports(){
 const types=[['individual','Individual consumer'],['performance','Model performance'],['verification','Model verification'],...(write()?[['bulk','Bulk consumer analysis'],['monthly','Monthly screening'],['investigations','Investigation summary'],['history','Consumer history']]:[])]
 show(head('Reports','Generate a printable A4 report or download data for further review.',source())+`<div class="two">${card('Generate report',`<label>Report type<select id="kind">${options(types,s.records.length?'individual':'performance')}</select></label><div id="params"></div><label>Format<select id="format">${options(['pdf','csv','json'],s.format)}</select></label>${button('file-down','Generate report','id="download"')}`)}
 ${card('Report contents',`<div class="inset stack">${tile('file-chart-column')}<h2 id="reportTitle"></h2><p id="desc"></p></div><p>Individual reports include a history graph when readings are available. Use Consumer Records to export a selection. Store all downloads securely.</p>`)}</div>`)
 function change(){let k=$('kind').value;let global=['performance','verification'].includes(k)
 $('reportTitle').textContent=$('kind').selectedOptions[0].textContent
 $('desc').textContent=global?(k==='performance'?'Documented V1 research metrics from the held-out SGCC population.':'Results from local V1 consistency tests, including label agreement.'):(s.records.length+' saved analyses in this source. Monthly reports use UTC.')
 $('params').innerHTML=k==='monthly'?field('month','Month','month',new Date().toISOString().slice(0,7)):['individual','history'].includes(k)?`<label>Analysis<select id="rid">${options(s.records.map(x=>[x.id,x.consumer_id+' · '+stamp(x.analysis_date)+' #'+x.id]))}</select></label>`:''
 $('download').disabled=!global&&!s.records.length}
 change();on('kind',change,'change')
 on('download',()=>{const r=s.records.find(x=>x.id==$('rid')?.value);return report($('kind').value,{id:r?.id,consumer_id:r?.consumer_id,month:document.querySelector('[name=month]')?.value},$('format').value)})
}

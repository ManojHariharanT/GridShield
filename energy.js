import {$,esc,icon,api,write,admin,state as s,css,fmt,pct,stamp,iso,button,tool,link,tag,decision,card,empty,lines,stats,table,options,tile,head,on,show,go,toast,fail,report,source,recordButton,clearCharts,save,samples} from './ui.js'
import {plot,ring,graph,series,rank,reason,waterfall} from './graphs.js'
export {trends,simulation,explanations} from './graphs.js'
const dateList=()=>s.health.date_columns.map(iso)
const info=(i,k,v,desc,cls='',values=[])=>card('',`<div class="between"><div class="row tight">${tile(i,cls)}<b>${k}</b></div></div><div class="between"><div class="num">${fmt(v)}</div>${values.length>1?`<svg class="spark" viewBox="0 0 86 30" aria-label="Daily totals"><polyline points="${values.map((v,i)=>[i*84/(values.length-1)+1,28-v*26/Math.max(...values,1)].join(',')).join(' ')}" fill="none" stroke="var(--accent)" stroke-width="2"/></svg>`:''}</div><small>${esc(desc)}</small>`)
export function overview(){
 let d=s.dashboard,r=s.records,review=r.filter(x=>x.flagged),pending=r.filter(x=>x.status&&x.status!=='Closed'),h=new Date().getHours(),m=s.health
 let name=s.user.username.split(/[._ ]/)[0],greeting='Good '+(h<12?'morning':h<17?'afternoon':'evening')+', '+name
 const days=[...new Set(r.map(x=>x.analysis_date.slice(0,10)))].sort().slice(-12)
 const metric=(i,t,rows,label,c='',unique=false)=>{
 const count=(a)=>unique?new Set(a.map(x=>x.consumer_id)).size:a.length
 let vals=days.map(day=>count(rows.filter(x=>x.analysis_date.startsWith(day))))
 return info(i,t,count(rows),days.length>1?`${vals.at(-1)-vals.at(-2)>=0?'+':''}${vals.at(-1)-vals.at(-2)} vs prior active day · UTC`:label,c,vals)}
 const quick=[['analysis','Analyse New Consumer','scan-line'],['analysis','Upload CSV','upload'],['simulation','Run Simulation','sliders-horizontal'],['reports',write()?'Generate Report':'View Reports','files'],['queue','View Investigation Queue','clipboard-list']].filter((_,i)=>write()||i>=3)
 show(head(greeting,'Here is an overview of electricity consumption and consumer screening activity.',source()+(write()?link('analysis','New analysis','plus','primary'):''))+
 `<div class="four">${metric('users-round','Total Consumers',r,'Distinct references','',true)}${metric('circle-check','No Alert',r.filter(x=>!x.flagged),'Screened records') }${metric('triangle-alert','Review Recommended',review,'Screened records','bad')}${metric('clock-3','Pending Investigations',pending,'Open cases','warn')}</div>
 <div class="split">${card('Electricity Consumption Overview',d.daily.length?`<div class="row filters"><label>From<input type="date" id="from" value="${dateList()[0]}"></label><label>To<input type="date" id="to" value="${dateList().at(-1)}"></label></div>${graph('usage')}<small>Mean of observed readings · latest retained series per consumer</small>`:empty('chart-line','No retained readings yet','Screen a sample or choose to retain readings during upload to see changes over time.',write()?link('analysis','Analyse a consumer','plus','alt'):''),d.daily.length?`<select id="interval" aria-label="Chart interval">${options(['Weekly','Monthly'],'Monthly')}</select>`:'')}
 ${card('Consumer Screening Distribution',`<div class="donut"><canvas id="distribution" aria-label="Screening distribution"></canvas><div class="inside"><div class="num">${r.length}</div><small>Total records</small></div></div><div class="between">${tag('No alert','good')}<b>${r.length-review.length}</b></div><div class="between">${tag('Review recommended','bad')}<b>${review.length}</b></div><div class="between rule">${tag('Missing readings','warn')}<b>${r.filter(x=>x.missing_days).length} records</b></div>`)}</div>
 <div class="split"><div class="stack">${card('Recent consumer analysis',r.length?table(['Consumer','Analysed','Score','Decision'],r.slice(0,5).map(x=>[recordButton(x),stamp(x.analysis_date),pct(x.score),decision(x)])):empty('scan-line','No saved screenings','Saved results in this workspace will appear here.'),link('records','View all','arrow-up-right'))}
 ${card('Pending investigations',pending.length?table(['Consumer','Status','Reviewer'],pending.slice(0,4).map(x=>[recordButton(x),x.status,esc(x.reviewer||'Unassigned')])):`<p>No open cases. ${review.filter(x=>!x.status).length} alerts awaiting a case decision.</p>`,link('queue','Open queue','arrow-right'))}</div>
 ${card('Quick actions',quick.map(([p,t,i])=>`<a class="button plain action" href="#${p}"><span class="row">${icon(i)}${t}</span>${icon('chevron-right')}</a>`).join(''))}</div>
 <div class="two">${card('System health',lines([['Model',m.ready?'Online · '+m.version:'Unavailable'],['Database',d.database],['Last saved analysis',r.length?stamp(r[0].analysis_date):'No activity'],['Observed readings',r.length?pct(r.reduce((a,x)=>a+x.observed_days,0)/r.reduce((a,x)=>a+x.timesteps,0)):'—']]),tag(m.ready?'Ready':'Offline',m.ready?'good':'bad'))}${card('Recent activity',d.activity.length?lines(d.activity.map(x=>[x.action,stamp(x.timestamp)])):'<p>No activity for this source.</p>')}</div>`)
 ring('distribution',r.length-review.length,review.length)
 if(d.daily.length){
 const draw=()=>{let points=series(d.daily,$('interval').value,$('from').value,$('to').value);plot('usage',points,[['Observed mean',points.map(x=>x.value)]])}
 draw();for(const k of ['interval','from','to'])on(k,draw,'change')
 }
}
export function analysis(){
 if(!s.health.ready)return show(card('Model unavailable','<p>Check model files in Settings and restart the local server.</p>',link('settings','Settings')))
 show(head('Consumer Analysis','Choose readings, check data quality and run a screening.',`<a class="button plain" href="/api/template">${icon('download')} CSV template</a>`)+
 `<section class="card stack"><h2><span class="step">1</span> &nbsp; Select data</h2>
 <div class="two"><div class="stack"><div id="drop" class="drop stack">${tile('cloud-upload')}<h3>Drop a CSV here</h3><p>One or more consumers · up to 200 rows and 2 MB</p><input type="file" accept=".csv" id="file" hidden>${button('folder-open','Browse files','id="browse"')}</div><small>Use CONS_NO and all ${fmt(s.health.timesteps)} template dates. Leave missing readings blank. FLAG is ignored.</small></div>
 <div class="stack"><h3>Try a sample</h3><p>Demonstration records are kept separate.</p>${samples.map(([k,t,desc])=>`<button class="plain sample" data-sample="${k}">${tile('file-chart-column')}<span class="flex">${t}<small>${desc}</small></span>${icon('chevron-right')}</button>`).join('')}</div></div>
 <details class="rule"><summary>Advanced input</summary><div class="stack"><label>Consumer reference<input id="reference" maxlength="120"></label><label>JSON array in template order · use null for missing values<textarea rows="4" id="manual"></textarea></label>${button('scan-eye','Check readings','id="check"','alt')}</div></details></section><div id="preview" class="stack"></div>`)
 const browse=()=> $('file').click();on('browse',browse)
 const read=async f=>{if(!f)return;$('preview').innerHTML='';if(!/\.csv$/i.test(f.name)||f.size>2000000)throw Error('Select a .csv file up to 2 MB.');await preview({filename:f.name,csv:await f.text()})}
 on('file',e=>read(e.target.files[0]),'change')
 on('check',()=>preview({consumer_id:$('reference').value,readings:JSON.parse($('manual').value)}))
 document.querySelectorAll('[data-sample]').forEach(b=>b.onclick=()=>preview({sample:b.dataset.sample}).catch(fail))
 const drop=$('drop');drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};drop.ondragleave=()=>drop.classList.remove('over');drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');read(e.dataTransfer.files[0]).catch(fail)}
}
function quality(r){
 let missing=r.timesteps-r.observed_days
 return missing?`<div class="message warn"><h3>${icon('circle-alert')}Some electricity readings are missing</h3><p>${missing} of ${r.timesteps} unavailable (${pct(missing/r.timesteps)}). Review the data quality before relying on the screening result.</p></div>`:tag('All readings available','good')
}
async function preview(input){
 $('error').hidden=true;clearCharts();const box=$('preview');box.innerHTML='<div class="skeleton">Checking electricity readings…</div>'
 let result;try{result=await api('/api/validate',input)}catch(e){box.innerHTML='';throw e}
 if(!box.isConnected)return
 let rows=result.rows,valid=rows.filter(x=>!x.error),invalid=rows.filter(x=>x.error),multi=rows.length>1
 box.innerHTML=card('2 · Data preview',`<div class="row">${tag(valid.length+' valid','good')}${tag(invalid.length+' invalid',invalid.length?'bad':'')}${tag(valid.filter(x=>x.missing_days).length+' with gaps','warn')}</div>
 ${invalid.length?table(['CSV row','Error'],invalid.map(x=>[x.row,esc(x.error)])):''}
 ${valid.length?`<select aria-label="Preview consumer" id="pick">${options(valid.map((r,i)=>[i,r.consumer_id]))}</select><div id="facts" class="stack"></div>${graph('previewChart')}
 <label class="check"><input type="checkbox" checked id="store">Save analysis summaries to ${input.sample?'demonstration':'uploaded'} records</label>
 ${input.sample?'':`<label class="check"><input type="checkbox" id="retain">Also retain raw readings for charts and reports (${s.dashboard.retention} days)</label>`}
 <div class="row">${multi?`<label>Batch size<select id="batch">${options([1,5,10,20],5)}</select></label>`:''}${button('scan-line',multi?'Analyse valid consumers':'Analyse Consumption','id="run"')}</div>`:''}`)+`<div class="stack" id="progress"></div>`
 box.scrollIntoView({block:'start'})
 if(!valid.length)return
 const pick=()=>{let r=valid[+$('pick').value];$('facts').innerHTML=stats([['Date range',dateList()[0]+' – '+dateList().at(-1)],['Available / expected',r.observed_days+' / '+r.timesteps],['Completeness',pct(r.observed_days/r.timesteps)],['Average',fmt(r.average)],['Minimum',fmt(r.minimum)],['Maximum',fmt(r.maximum)]])+quality(r);rawPlot('previewChart',r)}
 pick();on('pick',pick,'change')
 on('store',()=>{if($('retain'))$('retain').disabled=!$('store').checked},'change')
 on('run',async()=>{
 let keep=$('store').checked,retain=keep&&!!$('retain')?.checked,size=+($('batch')?.value||1),out=[],start=performance.now(),stop=false
 const progress=$('progress');$('run').disabled=true;document.querySelectorAll('#main button,#main input,#main select').forEach(x=>x.disabled=true)
 progress.innerHTML=card('3 · Analysing historical patterns',`<p>Preparing consumption data, calculating screening scores and generating explanations.</p><progress max="${valid.length}" value="0"></progress><p id="count" role="status">0 of ${valid.length} complete</p>${multi?button('x','Stop after current batch','id="stop"','plain'):''}`)
 progress.scrollIntoView({block:'nearest'});on('stop',()=>{stop=true;$('stop').disabled=true})
 try{
 for(let i=0;i<valid.length&&!stop;i+=size){
 let items=valid.slice(i,i+size).map(r=>input.sample?input:{consumer_id:r.consumer_id,readings:r.readings})
 let res=await api('/api/bulk',{items,save:keep,retain})
 out.push(...res.results);if(!progress.isConnected)return
 $('count').textContent=out.length+' of '+valid.length+' complete';progress.querySelector('progress').value=out.length
 }
 }catch(e){progress.innerHTML='';if(!out.length){document.querySelectorAll('#main button,#main input,#main select').forEach(x=>x.disabled=false);throw e}toast('Stopped after last saved batch. '+e.message);stop=true}
 s.source=localStorage.source=input.sample?'demo':'upload'
 if(keep){const latest=await api('/api/dashboard?source='+s.source);s.dashboard=latest;s.records=latest.records}
 if(!multi){s.selected=s.recent=out[0];clearCharts();detail(s.selected);window.scrollTo(0,0);return}
 clearCharts();s.recent=s.selected=out[0]
 const alerts=out.filter(x=>x.flagged).length
 show(head(stop?'Batch stopped':'Batch complete',keep?'Completed batches were saved.':'Results are available until you leave this page.',link('analysis','New upload','upload','plain'))+stats([['Processed',out.length],['No alert',out.length-alerts],['Review recommended',alerts],['Invalid',invalid.length],['With missing readings',out.filter(x=>x.missing_days).length],['Time',fmt((performance.now()-start)/1000)+' seconds']])+card('Screening results','<div id="batchRows"></div>',button('download','Export CSV','id="export"','alt'))+(invalid.length?table(['Row','Error'],invalid.map(x=>[x.row,esc(x.error)])):''))
 let direction=1;function sort(key){direction*=-1;out.sort((a,b)=>direction*String(a[key]).localeCompare(String(b[key]),'en',{numeric:true}));$('batchRows').innerHTML=table(['consumer_id','score','flagged','missing_days'].map((k,i)=>button('arrow-up-down',['Consumer','Score','Alert','Missing'][i],`data-sort="${k}"`,'link')),out.map(r=>[esc(r.consumer_id),pct(r.score),decision(r),r.missing_days]));document.querySelectorAll('[data-sort]').forEach(b=>b.onclick=()=>sort(b.dataset.sort))}
 sort('score');on('export',()=>{let csv=['Consumer,Score,Flagged,Missing',...out.map(x=>`"${x.consumer_id.replace(/^[=+@-]/,"'$&").replaceAll('"','""')}",${x.score},${x.flagged},${x.missing_days}`)].join('\r\n');save(new Blob([csv],{type:'text/csv'}),'screenings.csv')})
 })
}
function rawPlot(id,r){const points=series(r.readings,'Daily');plot(id,points,[['Observed',points.map(x=>x.value)]])}
export function detail(r){
 s.selected=r;const a=r.attributions[0],alert=r.flagged,label=r.sample&&r.sample!=='normal',known=r.sample?card('Demonstration · dataset label',`<p>${label?'Theft':'Normal'} · ${alert===label?'Matches the model decision.':label?'Missed theft case. The dataset identifies this consumer as a theft case. The model score remained below the review threshold.':'False alert. The dataset label is normal.'}</p>`):''
 let hist=s.records.filter(x=>x.consumer_id===r.consumer_id&&x.id!==r.id&&x.source===(r.sample?'demo':'upload'))
 let actions=button('file-down','Download PDF','id="pdf"','plain')+button('download','JSON','id="json"','plain')+(write()&&!r.id?button('save','Save analysis','id="persist"','alt'):'')+(write()&&r.id&&alert&&!r.status?button('clipboard-list','Create investigation','id="openCase"'):'')
 show(head(r.consumer_id,stamp(r.analysis_date)+' · '+r.model_version+' · '+(r.sample?'Demonstration':'Uploaded')+(r.id?' · Saved':' · Unsaved'),link('records','Records','arrow-left','plain')+(write()?button('plus','Analyse another','id="again"'):''))+
 `<div class="message ${alert?'bad':'good'}"><h2>${icon(alert?'triangle-alert':'circle-check')}${alert?'Unusual electricity usage detected':'No suspicious pattern detected'}</h2><p>${alert?"The electricity consumption pattern requires further review. Check the consumer's meter readings and usage history.":"The electricity usage pattern did not cross the review threshold. Continue routine monitoring."}</p></div>
 <div class="two">${card('Screening result',`<div class="gauge" style="background:conic-gradient(var(--${alert?'red':'green'}) ${pct(r.score)},var(--line) 0)"><div class="center"><strong class="num">${pct(r.score,2)}</strong><small>Screening score</small></div></div><div class="center">${decision(r)}<p>Review threshold · ${pct(r.threshold,3)}</p></div><small>This score is uncalibrated. An alert requires human review. A low score cannot rule out theft.</small>`)}
 ${card('Consumer overview',lines([['Reference',r.consumer_id],['Observed readings',r.observed_days+' / '+r.timesteps],['Daily average',fmt(r.average)],['Main influence',reason(a.name)],['Investigation',r.status||'None']])+quality(r))}</div>
 ${card('Recommended action',`<p>${alert?'Review missing readings, meter condition, billing history and possible changes in electricity usage before arranging an inspection.':'Continue normal monitoring and review any independent warning signs.'}</p><div class="row">${actions}</div>`)}
 ${known}
 ${card('Consumption history',r.readings?graph('history'):'<p>Raw readings were not retained or have expired. Only the screening summary is available.</p>',r.readings?link('trends','Explore trends','chart-line'):'')}
 ${card('Key influencing factors',`<p>${esc(reason(a.name))} had the largest influence, ${a.shap>0?'raising':a.shap<0?'lowering':'leaving unchanged'} the score. Contributions are in log-odds.</p>`+rank(r.attributions.slice(0,5)),link('explanations','Detailed analysis','arrow-up-right'))}
 ${r.history?.length?card('Investigation history',table(['Reviewed','Reviewer','Status','Notes','Outcome','Evidence'],r.history.map(x=>[stamp(x.changed_at),esc(x.actor),x.new_status,esc(x.notes),esc(x.outcome),esc(x.evidence)])),link('queue','Open queue')):''}
 ${hist.length?card('Previous analyses',table(['Consumer','Date','Score','Missing','Change to selected','Decision'],hist.map(x=>[recordButton(x),stamp(x.analysis_date),pct(x.score),pct(x.missing_days/x.timesteps),fmt((r.score-x.score)*100)+' pp',decision(x)])),link('reports','History report')):''}`)
 if(r.readings)rawPlot('history',r)
 on('again',()=>go('analysis'));on('pdf',()=>report('individual',r.id?{id:r.id,readings:r.readings}:{item:r.sample?{sample:r.sample}:{consumer_id:r.consumer_id,readings:r.readings}},'pdf'))
 on('json',()=>save(new Blob([JSON.stringify(r,null,2)],{type:'application/json'}),'screening.json'))
 on('persist',async()=>{let v=await api('/api/bulk',{items:[r.sample?{sample:r.sample}:{consumer_id:r.consumer_id,readings:r.readings}],save:true});s.recent=v.results[0];s.records=(await api('/api/consumers?source='+s.source)).records;detail(s.recent);toast('Analysis saved')})
 on('openCase',async()=>{await api('/api/investigations',{analysis_id:r.id});go('queue')})
}

import {$,api,admin,esc,fmt,pct,head,card,stats,tag,button,link,lines,table,empty,show,icon,on,dialog,state as s,clearCharts,toast} from './ui.js'
import {rank,plot,graph} from './graphs.js'
const title='Hybrid Attention Bi-LSTM and XGBoost Framework for Electricity Theft Detection in Smart Grids'
const glossary=['Share of all correct decisions.','Share of alerts labelled theft.','Share of theft labels that raised alerts.','Harmonic mean of precision and recall.','Ranking across all decision thresholds.','Precision summarised across recall levels.','Share of normal accounts that raised alerts.','Correlation between decisions and labels across both classes.']
const box=(title,text)=>card(title,`<p>${esc(text)}</p>`)
export async function performancePage(){
 const d=await api('/api/performance'),b=d.baseline,h=s.health
 show(head('Model Performance','Historical research, model availability and local software checks are shown separately.')+`<div class="tabbar">${['Research Baseline','Current Model','Experimental Models','Verification Results'].map((name,i)=>button('',name,`data-tab="${i}"`)).join('')}</div><div id="panel" class="stack"></div>`)
 const panel=$('panel')
 function tab(i){
 clearCharts();document.querySelectorAll('[data-tab]').forEach(el=>el.classList.toggle('active',el.dataset.tab==i))
 if(i===0){
 const [tn,fp,fn,tp]=b.matrix
 panel.innerHTML=card('SGCC · Full Hybrid V1',`<p>${title}</p>`+stats([['Total consumers',fmt(b.consumers)],['Training',fmt(b.train)],['Validation',fmt(b.validation)],['Test',fmt(b.test)]]),tag('Documented baseline'))+
 `<div class="four">${Object.entries(b.metrics).map(([k,v],n)=>`<section class="card stack" title="${glossary[n]}"><b>${k}</b><div class="num">${v}</div><small>${glossary[n]}</small></section>`).join('')}</div>
 <div class="two">${card('Confusion matrix',`<div class="matrix two">${['True negatives','False positives','False negatives','True positives'].map((x,j)=>`<div class="${[1,2].includes(j)?'bad':'good'}"><b>${fmt(b.matrix[j])}</b>${x}<div class="bar"><i class="${[1,2].includes(j)?'up':''}" style="width:${pct(b.matrix[j]/tn)}"></i></div></div>`).join('')}</div><p>Rows follow the dataset label. Columns follow the model decision.</p>`)}
 ${card('Test class distribution',`<div class="bar" style="background:var(--red);height:20px"><i style="width:${pct((tn+fp)/b.test)}"></i></div>`+lines([['Normal',fmt(tn+fp)],['Theft-labelled',fmt(fn+tp)],['Total alerts',fmt(fp+tp)],['V1 threshold',d.versions.find(x=>x.version==='V1')?.threshold]])+'<p>Most accounts were normal. A high accuracy can hide missed cases.</p>')}</div>
 ${card('Historical comparison',table(['Model','F1','ROC-AUC','Average precision','Recall','F1 comparison'],b.comparison.map(([name,...values])=>[name,...values.map(x=>x.toFixed(4)),`<div class="bar"><i style="width:${pct(values[0])}"></i></div>`]))+'<small>ROC and precision-recall curves require individual scores and labels. Only summary results are available for V1.</small>')}`
 }else if(i===1){
 panel.innerHTML=card('Active model · '+d.active,lines([['Format',h.model_format],['Status',h.message],['Threshold',h.threshold],['Daily inputs',h.timesteps],['Trees used',d.trees]]))+
 card('Model versions',table(['Version','Threshold','F1','Recall','Status'],d.versions.map(x=>[esc(x.version),esc(x.threshold),esc(x.metrics.F1??x.metrics.f1),esc(x.metrics.Recall??x.metrics.recall),x.version===d.active?tag('Active','good'):admin()?button('refresh-cw',x.version==='V1'?'Roll back':'Validate and activate',`data-activate="${esc(x.version)}"`,'plain'):tag('Inactive')])))+
 card('Feature importance',d.global_rank.length?`<p>Mean absolute grouped SHAP · ${d.global_n} held-out consumers · log-odds</p>`+rank(d.global_rank,true):'<p>No aggregate feature ranking available.</p>')
 document.querySelectorAll('[data-activate]').forEach(el=>el.onclick=()=>dialog('Activate '+el.dataset.activate+'?', '<p>Approve this trusted model for subsequent analyses. The server checks the manifest, shapes and a test prediction before switching.</p>',async()=>{await api('/api/models/activate',{version:el.dataset.activate,approve:true});s.selected=s.recent=null;await s.render();toast('Model activated')},'Approve activation'))
 }else if(i===2){
 panel.innerHTML=d.runs.length?d.runs.map((r,j)=>card(r.name,table(['Model','Split','Seeds','F1 mean','F1 SD','AP mean','Recall mean'],r.rows.map(x=>[esc(x.model),esc(x.split),x.seeds,fmt(x.f1,4),fmt(x.f1_std,4),fmt(x.ap,4),fmt(x.recall,4)]))+(r.curves?`<p>${esc(r.curve_model)} · ROC, precision-recall and validation F1 by threshold</p>${graph('roc'+j)}${graph('pr'+j)}${graph('threshold'+j)}`:''))).join(''):card('',empty('flask-conical','Full V2 training pending','No SGCC experiment summaries available. Development fixtures are excluded.'))
 d.runs.forEach((r,j)=>{for(const [key,values] of Object.entries(r.curves||{}))plot(key+j,values.map(([x])=>({key:fmt(x,3),missing:0})),[[{roc:'True positive rate by false positive rate',pr:'Precision by recall',threshold:'Validation F1 by threshold'}[key],values.map(t=>t[1])]])})
 }else{
 let r=d.verification.results
 panel.innerHTML=card('Local V1 regression checks',r.length?stats([['Score, decision and SHAP',r.filter(x=>x.passed).length+' / '+r.length],['Correct sample classifications',r.filter(x=>x.correct).length+' / '+r.length]])+`<p>Agreement with saved predictions checks software consistency. This small sample cannot estimate field accuracy.</p>`+table(['Sample','Score difference','SHAP residual','Consistency','Dataset label'],r.map(x=>[esc(x.consumer),x.difference.toExponential(2),x.shap_error.toExponential(2),tag(x.passed?'Pass':'Fail',x.passed?'good':'bad'),x.correct?'Match':'Mismatch'])):'<p>Run VERIFY_WINDOWS.bat to populate this section.</p>')
 }}
 document.querySelectorAll('[data-tab]').forEach(el=>el.onclick=()=>tab(+el.dataset.tab));tab(0)
}
export function about(){show(head('About Project','GridShield 2.0 · Intelligent Energy Monitoring')+card('Final-year Artificial Intelligence and Data Science Project',`<h2>${title}</h2><p>Nandha Engineering College (Autonomous), Erode, Tamil Nadu, India<br>Department of Artificial Intelligence and Data Science</p>`)+`<div class="two">
${box('Problem and objective','Manual inspections are costly. Single-rule alarms can miss subtle changes and create false alarms. GridShield helps officers prioritise meter checks and understand why an account raised an alert.')}
${box('How it works','The browser submits daily readings to a local Python service. A bidirectional neural network with attention summarises long-term use. XGBoost combines this with 11 statistics. TreeSHAP explains the score. SQLite keeps the review history.')}
${box('Data and findings','SGCC covers 42,372 consumers from January 2014 through October 2016. The documented V1 test recalled 36.93% of theft-labelled accounts. Missing data and normal life changes can affect results.')}
${box('Future use in India','Compare models across seeds. Evaluate on authorised local meter histories and verified inspection outcomes across seasons and tariffs. Include privacy review and human oversight before any operational pilot.')}
</div>${card('Project team',`<div class="grid">${['Ms.J.Jahina','Ms.U.S.Supriyaa','Ms.S.Shanmugapriya','Manoj Hariharan T','Preethi G','Bhuvanesh T'].map(n=>`<div class="inset">${n}</div>`).join('')}</div>`,link('performance','Research results','chart-column-big'))}`)}
export function help(){show(head('Help and Documentation','A quick guide for reviewers and operators.')+
 [['How do I get started?','Under Consumer Analysis, choose Sample A to see routine usage or B to explore an alert. Use the Demonstration selector to see saved examples. Viewers can read saved results.'],
 ['How do I upload a CSV?','Download the template. Fill one row per consumer with a unique CONS_NO. Preserve every date header. Upload up to 200 rows per file, check the preview and run the analysis.'],
 ['What does a review mean?','A score at or above the threshold needs further review. Use AI Explanations to see which factors raised and lowered the score. Check for billing changes and faults before an inspection.'],
 ['Why are some readings missing?','Leave unknown values blank. A recorded zero means the meter reported no use. Model preprocessing fills gaps for inference. Charts use observed values only.'],
 ['Can GridShield miss a case?','Yes. Sample C illustrates a missed theft label. Always review independent evidence.'],
 ['How do I open an investigation?','Open a saved alert in Investigation Queue, choose Create case, assign a reviewer and save. Record the outcome before closing. Use the consumer reference to see previous notes.'],
 ['How do I export results?','In Reports, choose a source, report and format. Use Consumer Records to select a subset. Protect downloaded files like the original data.'],
 ['Why is the history chart missing?','Uploaded readings are kept only when requested and can expire. A saved summary alone cannot recreate the original series.'],
 ['How do I resolve errors?','Check that the model is online in Settings. Use the original CSV template and a supported local Python environment. If the model is unavailable, ask the administrator to verify the bundle and review the server terminal.']].map(([q,a],i)=>`<details class="card" ${i===0?'open':''}><summary>${q}</summary><p>${a}</p></details>`).join(''))}

import {$,api,esc,css,icon,state as s,fmt,pct,stamp,iso,button,tool,link,tag,decision,card,empty,lines,stats,table,options,tile,head,on,show,go,toast,fail,source,clearCharts,save,samples,write} from './ui.js'
const labels={'Bi-LSTM temporal embedding':'Long-term electricity usage patterns',mean:'Average electricity used each day',std:'Day-to-day changes in electricity use',min:'Lowest daily usage',max:'Highest daily usage',skewness:'Balance of high and low readings',kurtosis:'Unusual usage extremes',cv:'Variation relative to average use',rolling_7d_var_mean:'Changes within a week',peak_offpeak_ratio:'High-use versus low-use days',zero_days_ratio:'Days recorded as zero after cleaning',missing_ratio:'Unavailable readings'}
export const reason=k=>labels[k]||k.replaceAll('_',' ')
export function rank(a,global=false){
 const val=x=>global?x.value:x.shap,m=Math.max(...a.map(x=>Math.abs(val(x))),.000001)
 return a.map(x=>`<div><div class="between"><span>${esc(reason(x.name))}</span><b>${global?'':val(x)>0?'↑ Increased ':val(x)<0?'↓ Decreased ':'No change '}${val(x).toFixed(4)}</b></div><div class="bar"><i class="${!global&&val(x)>0?'up':''}" style="width:${pct(Math.abs(val(x))/m)}"></i></div></div>`).join('')
}
export function waterfall(r){
 let pos=r.base_margin
 const spans=r.attributions.map(x=>{let begin=pos;pos+=x.shap;return [x,begin,pos]})
 const min=Math.min(...spans.flatMap(x=>x.slice(1))),span=Math.max(1e-9,Math.max(...spans.flatMap(x=>x.slice(1)))-min)
 return spans.map(([x,a,b])=>`<div><div class="between"><small>${esc(x.name)}</small><b>${b.toFixed(4)}</b></div><div class="bar"><i class="${x.shap>0?'up':''}" style="margin-left:${pct((Math.min(a,b)-min)/span)};width:${pct(Math.abs(a-b)/span)}"></i></div></div>`).join('')
}
export const graph=id=>`<div class="chart"><canvas id="${id}" aria-label="Consumption by date" role="img"></canvas></div>`
function draw(id,build){
 const el=$(id);if(!el)return
 const old=Chart.getChart(el);if(old){old.destroy();s.draws=s.draws.filter(c=>c!==old)}
 const chart=new Chart(el,build());chart.recolor=()=>draw(id,build);s.draws.push(chart);return chart
}
export function ring(id,a,b){draw(id,()=>({type:'doughnut',data:{labels:a+b?['No alert','Review recommended']:['No records'],datasets:[{data:a+b?[a,b]:[1],backgroundColor:a+b?[css('green'),css('red')]:[css('line')],borderWidth:0,spacing:a*b?3:0,borderRadius:4}]},options:{animation:false,cutout:'78%',maintainAspectRatio:false,plugins:{legend:{display:false},tooltip:{enabled:!!(a+b)}}}}))}
export function series(values,mode,from='',to=''){
 let buckets=new Map(),dates=s.health.date_columns.map(iso),first=Date.parse(dates[0])
 for(let [i,v] of values.entries()){
 let d=dates[i];if(d<from||to&&d>to)continue
 let key=mode==='Monthly'?d.slice(0,7):mode==='Yearly'?d.slice(0,4):mode==='Weekly'?new Date(first+Math.floor((Date.parse(d)-first)/604800000)*604800000).toISOString().slice(0,10):d
 if(!buckets.has(key))buckets.set(key,{key,total:0,n:0,missing:0,zero:0})
 let b=buckets.get(key);if(v==null)b.missing++;else{b.n++;b.total+=v;if(v===0)b.zero++}
 }
 return [...buckets.values()].map(b=>({...b,value:b.n?b.total/b.n:null}))
}
function moving(points,n){return points.map((p,i)=>{let a=points.slice(Math.max(0,i-n+1),i+1).filter(x=>Date.parse(p.key)-Date.parse(x.key)<n*86400000&&x.value!=null);return a.length?a.reduce((sum,x)=>sum+x.value,0)/a.length:null})}
export function plot(id,points,sets){
 return draw(id,()=>{
 const colors=['green','compare','amber','sub']
 const ds=sets.map(([label,data],i)=>({label,data,borderColor:css(colors[i]),backgroundColor:i?css(colors[i]):css('area'),fill:i===0,tension:.23,pointRadius:points.length<3?3:0,pointHoverRadius:4,borderWidth:points.length>200?1.4:2.5,spanGaps:false}))
 if(points.some(x=>x.missing))ds.push({label:'Missing readings',type:'bar',data:points.map(x=>x.missing||null),backgroundColor:css('amber'),yAxisID:'missing',maxBarThickness:6,minBarLength:6})
 return {type:'line',data:{labels:points.map(x=>x.key),datasets:ds},options:{animation:false,maintainAspectRatio:false,interaction:{intersect:false,mode:'index'},scales:{y:{ticks:{color:css('sub'),maxTicksLimit:6},grid:{color:css('line')},border:{display:false}},missing:{position:'right',display:false,beginAtZero:true,suggestedMax:Math.max(1,...points.map(x=>x.missing))*5},x:{ticks:{color:css('sub'),maxTicksLimit:6,maxRotation:0},grid:{display:false},border:{display:false}}},plugins:{legend:{display:ds.length>1,position:'bottom',labels:{color:css('sub'),boxWidth:10,boxHeight:8}},tooltip:{callbacks:{label:x=>x.dataset.label+' · '+fmt(x.raw)}}}}}
 })
}
async function selectRecord(title,desc,requireRaw,render,extra=''){
 let records=s.records.filter(x=>!requireRaw||x.has_readings)
 const current=s.selected&&(!requireRaw||s.selected.readings)?s.selected:null
 let list=[...(current?[['current',current.consumer_id+' · selected']]:[]),...records.map(r=>[r.id,r.consumer_id+' · '+stamp(r.analysis_date)+' #'+r.id]),...(write()?samples.map(([key,t])=>[key,t+' · demonstration']):[])]
 show(head(title,desc,source())+extra+(list.length?`<div class="row"><label class="flex">Consumer<select id="subject">${options(list)}</select></label></div><div id="work" class="stack"></div>`:card('',empty('file-chart-column','No eligible records',requireRaw?'Select a source with retained readings.':'Select a source with saved analyses.'))))
 if(!list.length)return
 const choose=async()=>{let box=$('work'),key=$('subject').value;box.innerHTML='<div class="skeleton">Loading analysis…</div>';clearCharts()
 let r=key==='current'?current:isNaN(+key)?await api('/api/predict',{sample:key}):await api('/api/analyses/'+key)
 if(box.isConnected&&$('subject').value===key)await render(r,box,records)}
 on('subject',choose,'change');await choose()
}
export function trends(){return selectRecord('Consumption Trends','Explore observed readings. Amber bars count unavailable readings on a separate scale.',true,(r,box,records)=>{
 const dates=s.health.date_columns.map(iso)
 box.innerHTML=card('Consumption history',`<div class="row filters"><label>Period<select id="period">${options(['Daily','Weekly','Monthly','Yearly'],'Monthly')}</select></label><label>From<input id="start" type="date" value="${dates[0]}"></label><label>To<input id="end" type="date" value="${dates.at(-1)}"></label><label class="flex">Compare<select id="other">${options([['','None'],...records.filter(x=>x.id!==r.id).map(x=>[x.id,x.consumer_id+' #'+x.id]),...(write()?samples.map(([k,t])=>[k,t+' · demo']):[])])}</select></label></div>
 <div class="between"><div class="row">${decision(r)}<small>Consumer-level decision · no specific incident date</small></div><div class="row">${tool('zoom-in','Zoom in','id="zoom"')}${tool('zoom-out','Reset range','id="unzoom"')}${button('download','PNG','id="png"','plain')}${button('file-down','CSV','id="series"','plain')}</div></div>
 ${graph('trend')}<p id="range"></p><small>Observed daily averages only. Missing values are excluded. Switch to Daily for 7- and 30-day moving averages. The training calendar omits 18 September 2016.</small>`)+'<div class="stack" id="periods"></div>'
 let comparison=null,points,sets
 function refresh(){
 const mode=$('period').value,args=[mode,$('start').value,$('end').value]
 points=series(r.readings,...args);let valid=points.filter(x=>x.value!=null).sort((a,b)=>a.value-b.value)
 sets=[[r.consumer_id,points.map(x=>x.value)]]
 if(comparison)sets.push([comparison.consumer_id,series(comparison.readings,...args).map(x=>x.value)])
 if(mode==='Daily')sets.push(['7-day mean',moving(points,7)],['30-day mean',moving(points,30)])
 plot('trend',points,sets)
 $('range').textContent=valid.length?'':'No observations in this date range.'
 $('periods').innerHTML=(valid.length?stats([['Highest period',valid.at(-1).key+' · '+fmt(valid.at(-1).value)],['Lowest period',valid[0].key+' · '+fmt(valid[0].value)],['Range of period means',fmt(valid.at(-1).value-valid[0].value)]]):'')+card('Missing and zero readings',`<div style="max-height:360px;overflow:auto">${table(['Period','Daily mean','Observed','Missing','Recorded zero'],points.map(x=>[x.key,fmt(x.value),x.n,x.missing?tag(x.missing,'warn'):0,x.zero]))}</div>`)
 }
 refresh();for(const id of ['period','start','end'])on(id,refresh,'change')
 on('other',async()=>{let k=$('other').value;comparison=!k?null:isNaN(+k)?await api('/api/predict',{sample:k}):await api('/api/analyses/'+k);refresh()},'change')
 on('zoom',()=>{const a=dates.filter(d=>d>=$('start').value&&d<=$('end').value);if(a.length>1){$('start').value=a[Math.floor(a.length/2)];refresh()}})
 on('unzoom',()=>{$('start').value=dates[0];$('end').value=dates.at(-1);refresh()})
 on('png',()=>$('trend').toBlob(b=>save(b,'trend.png')))
 on('series',()=>save(new Blob([['Period,Missing,Zero,'+sets.map(([,a],i)=>i?'Series '+(i+1):'Observed mean').join(','),...points.map((p,i)=>[p.key,p.missing,p.zero,...sets.map(x=>x[1][i])].join(','))].join('\n')]),'trend.csv'))
 })}
export function simulation(){return selectRecord('Usage Simulator','Hypothetical changes only. Both scores use the active model. Original readings stay unchanged.',true,(r,box)=>{
 box.innerHTML=`<div class="two">${card('Scenario',`<form id="scenario" class="stack"><label>Change<select name="mode">${options([['scale','Sudden increase or reduction'],['missing','Missing readings'],['zero','Zero consumption'],['recover','Gradual recovery']])}</select></label><label>Multiplier <b id="factor">1.00×</b><input name="factor" type="range" min="0" max="3" step=".05" value="1"></label><label>Affected final days<input name="days" type="number" min="1" max="${r.timesteps}" required value="30"></label><div class="row">${button('play','Run simulation')}${button('rotate-ccw','Reset','type="reset"','plain')}</div></form>`)}${card('Original consumption',graph('original'))}</div><div id="out" class="stack"></div>`
 const f=$('scenario'),pts=series(r.readings,'Daily');plot('original',pts,[['Original',r.readings]])
 const reset=()=>{$('factor').textContent=(+f.elements.factor.value).toFixed(2)+'×';f.elements.factor.disabled=['missing','zero'].includes(f.elements.mode.value);$('out').innerHTML=''}
 f.oninput=reset;f.onreset=()=>setTimeout(reset)
 f.onsubmit=async e=>{e.preventDefault();let target=$('out');target.innerHTML='<div class="skeleton">Running both model evaluations…</div>';e.submitter.disabled=true
 try{let {original:a,changed:b}=await api('/api/simulate',{consumer_id:r.consumer_id,readings:r.readings,...Object.fromEntries(new FormData(f))})
 if(!target.isConnected)return
 target.innerHTML=card('Hypothetical result',`<div class="two"><div><p>Original · ${pct(a.score,2)}</p>${decision(a)}</div><div><p>Simulated · ${pct(b.score,2)}</p>${decision(b)}</div></div><h2>${fmt((b.score-a.score)*100)} percentage points</h2>${graph('changed')}`)+card('Influencing factors · log-odds',table(['Factor','Original','Simulated','Change'],b.attributions.map(x=>{let v=a.attributions.find(y=>y.name===x.name).shap;return [esc(reason(x.name)),fmt(v,4),fmt(x.shap,4),fmt(x.shap-v,4)]})))
 plot('changed',series(b.readings,'Daily'),[['Simulated',b.readings],['Original',a.readings]])}
 catch(err){target.innerHTML='';fail(err)}finally{e.submitter.disabled=false}}
 })}
export function explanations(){return selectRecord('AI Explanations','TreeSHAP describes influences on the model score. It cannot identify a physical cause of electricity theft.',false,(r,box)=>{
 const a=r.attributions,block=(name,items)=>card(name,items.length?rank(items):'<p>No factors in this direction.</p>')
 box.innerHTML=card(r.consumer_id,`<p>${esc(reason(a[0].name))} had the strongest influence on this score. The values below are contributions in log-odds, not percentage points.</p>`,decision(r))+
 `<div class="two">${block('Raised the score',a.filter(x=>x.shap>0))}${block('Lowered the score',a.filter(x=>x.shap<0))}</div>
 <div class="two">${card('Individual contributions',rank(a))}${card('Global feature importance',r.global_rank?.length?`<p>Average absolute contributions · ${fmt(r.global_n)} held-out accounts</p>`+rank(r.global_rank,true):'<p>No global ranking was exported.</p>')}</div>
 <details class="card"><summary>Technical details · SHAP waterfall and model inputs</summary><div class="stack">${lines([['Base margin',r.base_margin],['Output margin',r.margin],['Additivity residual',r.additivity_error.toExponential(2)],['Trees',r.trees],['Inference',r.latency_ms+' ms']])}${waterfall(r)}${table(['Input','Value'],Object.entries(r.features).map(([k,v])=>[esc(k),fmt(v,6)]))}</div></details>`
 })}

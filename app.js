'use strict';
const $=id=>document.getElementById(id), fmt=(v,n=3)=>Number(v).toFixed(n), pct=v=>fmt(v*100,1)+'%';
let config=null, baseline=null, readings=null, busy=false;
const labels={'Bi-LSTM temporal embedding':'Historical usage patterns',mean:'Average daily usage',std:'Variation in daily usage',min:'Lowest daily usage',max:'Highest daily usage',skewness:'Usage distribution',kurtosis:'Unusual usage extremes',cv:'Relative usage variability',rolling_7d_var_mean:'Short-term usage changes',peak_offpeak_ratio:'High versus low usage days',zero_days_ratio:'Days with zero usage (after cleaning)',missing_ratio:'Missing readings'};
const label=k=>labels[k]||k.replaceAll('_',' ');
function element(tag,cls,txt){let e=document.createElement(tag);e.className=cls;if(txt!==undefined)e.textContent=txt;return e;}
async function api(path,payload){let r=await fetch(path,payload===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});let j=await r.json();if(!r.ok)throw Error(j.error||'Request failed');return j;}
function setBusy(v){busy=v;
 document.querySelectorAll('[data-demo]').forEach(b=>b.disabled=v||!config?.ready);
 for(const id of ['file','readings','days','factor','reset']) $(id).disabled=v;
 $('predict').disabled=v||!config?.ready;$('simulate').disabled=v||!baseline;$('export').disabled=v||!baseline;}
function msg(s){$('message').textContent=s;}
function render(r){
 $('meter').textContent=r.consumer_id;$('decision').textContent=r.flagged?'Review recommended':'No alert';$('result').dataset.mode=r.flagged?'flagged':'normal';$('meaning').textContent=r.flagged?'This pattern may indicate electricity theft. Check for missing readings or meter faults before drawing conclusions.':'Usage looks routine to the model. It can still miss theft, so follow up on other warning signs.';$('next-step').textContent=r.flagged?'Review the original readings and verify the meter records. Arrange an inspection if warranted.':'Continue routine monitoring. Review any independent evidence of unusual activity.';$('observations').textContent=`Observed days: ${r.observed_days} / ${r.timesteps}`;
 $('score').textContent=pct(r.score);$('scorebar').style.width=pct(r.score);$('threshold').textContent='Flagging limit: '+pct(r.threshold);
 let a=r.attributions[0];$('driver').textContent=label(a.name);$('driver-val').textContent=a.shap>=0?'Increased the model score':'Decreased the model score'; $('latency').textContent=r.latency_ms+' ms';$('trees').textContent='Trees used: '+r.trees;$('integrity').textContent='SHAP additivity residual: '+r.additivity_error.toExponential(2);
 $('margin').textContent=`Baseline ${fmt(r.base_margin)} → output ${fmt(r.margin)} log-odds. Red increases score; green decreases score.`;
 let curr=r.base_margin;let steps=r.attributions.map(a=>{let from=curr;curr+=a.shap;return {...a,from,to:curr}});let lo=Math.min(r.base_margin,...steps.map(s=>Math.min(s.from,s.to))),hi=Math.max(r.base_margin,...steps.map(s=>Math.max(s.from,s.to)));let span=Math.max(hi-lo,1e-9);let wf=$('waterfall');wf.replaceChildren();
 for(let a of steps){let row=element('div','chart-row');let h=element('div','chart-label');h.append(element('span','font-semibold text-charcoal',label(a.name)),element('span','font-mono font-bold '+(a.shap>=0?'text-red-600':'text-mint-dark'),(a.shap>=0?'+':'')+fmt(a.shap)));let track=element('div','chart-track');let bar=element('div','chart-bar '+(a.shap>=0?'positive':''));bar.style.left=100*(Math.min(a.from,a.to)-lo)/span+'%';bar.style.width=100*Math.abs(a.shap)/span+'%';track.append(bar);row.append(h,track);wf.append(row);}
 let rank=$('ranking');rank.replaceChildren();let rr=r.global_rank||[];$('global-note').textContent=rr.length?`Mean absolute grouped TreeSHAP, ${r.global_n} held-out consumers (log-odds).`:'Global explanation not exported; local explanation is still available.';let max=Math.max(1e-9,...rr.map(a=>a.value));for(let a of rr){let row=element('div','chart-row');let h=element('div','chart-label');h.append(element('span','text-charcoal',label(a.name)),element('span','font-mono',fmt(a.value)));let track=element('div','chart-track');let bar=element('div','chart-bar global');bar.style.width=100*a.value/max+'%';track.append(bar);row.append(h,track);rank.append(row);}
 $('narrative').textContent=`${label(a.name)} had the largest influence on this result, ${a.shap>=0?'raising':'lowering'} the model score. These are statistical patterns, not proof of a physical meter fault or theft.`;
 $('reasons').replaceChildren();for(let x of r.attributions.filter(x=>Math.abs(x.shap)>1e-9).slice(0,5)){let row=element('div','reason '+(x.shap>0?'positive':''));row.append(element('strong','',label(x.name)),element('p','',x.shap>0?'This factor increased the suspicion score.':'This factor decreased the suspicion score.'));$('reasons').append(row);}
 $('features').replaceChildren();for(let [k,v] of Object.entries(r.features)){let row=element('div','feature-row');row.append(element('span','text-muted-gray',label(k)),element('span','font-mono font-semibold',fmt(v)));$('features').append(row);}
}
// CSV parser supports quoted fields, escaped quotes and CRLF. Backend validates original CSV separately.
function parseCSV(text){let rows=[],row=[],field='',q=false;for(let i=0;i<text.length;i++){let c=text[i];if(c==='"'){if(q&&text[i+1]==='"'){field+='"';i++;}else q=!q;}else if(c===','&&!q){row.push(field);field='';}else if((c==='\n'||c==='\r')&&!q){if(c==='\r'&&text[i+1]==='\n')i++;row.push(field);rows.push(row);row=[];field='';}else field+=c;}if(field||row.length){row.push(field);rows.push(row);}if(q)throw Error('Unclosed CSV quote');return rows.filter(r=>r.some(x=>x!==''));}
function clearReport(){
 baseline=null; readings=null; $('analysis').hidden=true; msg(''); setBusy(false);
}
async function analyse(sample){
 if(busy||!config?.ready)return;
 clearReport();setBusy(true);msg('Checking electricity usage…');
 try{
  let payload,raw;
  if(sample||$('file').files.length){
   let file=$('file').files[0];
   if(file?.size>1800000&&!sample)throw Error('Upload one consumer row.');
   if(sample){$('file').value='';$('readings').value='';}
   let csv=sample?(await api('/demo/'+sample)).csv:await file.text();
   payload={csv};
   let rows=parseCSV(csv.replace(/^\uFEFF/,''));
   if(rows.length!==2)throw Error('CSV must contain a header and one consumer row.');
   raw=config.date_columns.map(d=>rows[1][rows[0].indexOf(d)]);
  }else{
   if(!$('readings').value.trim())throw Error('Choose a sample or upload a CSV first.');
   raw=JSON.parse($('readings').value);payload={readings:raw};
  }
  const result=await api('/api/predict',payload);
  readings=raw.map(v=>v===null||['','nan','na','null'].includes(String(v).trim().toLowerCase())?null:Number(v));
  render(result);baseline=result;
  $('truth').hidden=!sample;
  $('truth').textContent=sample?('Known label: '+(sample==='normal'?'normal':'theft')+' · '+(result.flagged===(sample!=='normal')?'Matches label':'Does not match label')):'';
  $('simulation').textContent='—';$('analysis').hidden=false;
  msg('Analysis completed.');$('result').scrollIntoView({block:'nearest'});
 }catch(e){baseline=null;msg(e.message);}finally{setBusy(false);}
}
document.querySelectorAll('[data-demo]').forEach(b=>b.onclick=()=>analyse(b.dataset.demo));
$('predict').onclick=()=>analyse();
$('file').onchange=()=>{$('readings').value='';clearReport();};
$('readings').oninput=()=>{$('file').value='';clearReport();};
for(const id of ['factor','days']) $(id).addEventListener('input',()=>{$('simulation').textContent='—';});
$('factor').addEventListener('input',()=>{$('factor-label').textContent=fmt($('factor').value,2)+'×';});
$('simulate').addEventListener('click',async()=>{if(busy||!baseline)return;let n=Number($('days').value),factor=Number($('factor').value);if(!Number.isInteger(n)||n<1||n>readings.length){msg('Select a valid number of days.');return;}setBusy(true);try{let changed=readings.map((v,i)=>v!==null&&i>=readings.length-n?v*factor:v);let r=await api('/api/predict',{consumer_id:baseline.consumer_id,readings:changed});$('simulation').textContent=`${pct(r.score)} (${fmt((r.score-baseline.score)*100,1)} percentage points)`;msg('Simulation completed; original prediction unchanged.');}catch(e){msg(e.message);}finally{setBusy(false);}});
$('reset').addEventListener('click',()=>{$('factor').value=1;$('factor-label').textContent='1.00×';$('days').value=Math.min(30,config?.timesteps||30);$('simulation').textContent='—';});
$('export').addEventListener('click',()=>{if(!baseline)return;let url=URL.createObjectURL(new Blob([JSON.stringify(baseline,null,2)],{type:'application/json'}));let a=document.createElement('a');a.href=url;a.download='gridshield_prediction.json';a.click();URL.revokeObjectURL(url);});
(async()=>{try{config=await api('/api/health');$('connection').textContent=config.ready?'System ready':'Model not loaded';msg(config.message||'');if(config.ready){$('input-help').textContent=`Expected ${config.timesteps} daily readings, in training date order. CSV date columns must match exactly.`;$('template').classList.remove('hidden');$('days').max=config.timesteps;$('days').value=Math.min(30,config.timesteps);}}catch(e){$('connection').textContent='Backend unavailable';msg(e.message);}setBusy(false);})();

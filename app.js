import {$,icon,esc,state as s,write,admin,button,tool,api,toast,fail,on,go,clearCharts,show,tag,link} from './ui.js'
import {overview,analysis,detail,trends,simulation,explanations} from './energy.js'
import {records,cases,reports,settings,users,about,help,performancePage} from './office.js'
const nav=[
['Workspace','overview','Overview','layout-dashboard',overview],
['Workspace','analysis','Consumer Analysis','scan-line',analysis,'write'],
['Workspace','records','Consumer Records','users-round',records],
['Workspace','queue','Investigation Queue','clipboard-list',cases],
['Analytics','trends','Consumption Trends','chart-no-axes-combined',trends],
['Analytics','simulation','Usage Simulator','sliders-horizontal',simulation,'write'],
['Analytics','explanations','AI Explanations','brain-circuit',explanations],
['Analytics','performance','Model Performance','chart-column-big',performancePage],
['Management','reports','Reports','files',reports],
['Management','users','User Management','user-round-cog',users,'admin'],
['Management','settings','Settings','settings',settings],
['Information','about','About Project','info',about],
['Information','help','Help and Documentation','circle-help',help]]
const brand=`<div class="brand"><img src="/assets/mark.svg" alt=""><span>GridShield<small>Intelligent Energy Monitoring</small></span></div>`
function theme(){document.documentElement.dataset.theme=localStorage.theme==='dark'?'dark':'light'}
function toggle(){localStorage.theme=localStorage.theme==='dark'?'light':'dark';theme();$('theme').innerHTML=icon(localStorage.theme==='dark'?'sun':'moon');s.draws.forEach(c=>c.recolor?.())}
const themeButton=()=>tool(localStorage.theme==='dark'?'sun':'moon','Toggle theme','id="theme"')
function login(setup){
 const field=(name,label,type,i,attr='')=>`<label>${label}<span class="field">${icon(i)}<input name="${name}" type="${type}" placeholder="${label}" required ${attr}>${type==='password'?tool('eye','Show password','id="eye"'):''}</span></label>`
 $('root').innerHTML=`<div class="login"><div class="scene">${brand}<h1>A clearer view<br>of <span>energy use.</span></h1><p>Monitor electricity consumption, spot unusual patterns and prioritise meter inspections.</p><div class="version">GridShield &nbsp; / &nbsp; Version 2.0</div></div><div class="auth">${themeButton()}<form id="auth" class="stack"><div class="mobile">${brand}</div><div><span class="tile">${icon(setup?'shield-check':'lock-keyhole','large')}</span><h1>${setup?'Set up GridShield':'Welcome back'}</h1><p>${setup?'Create the first administrator for this local workspace.':'Sign in to your energy monitoring workspace.'}</p></div>
 ${setup?field('code','Setup code from the server window','text','shield-check','autocomplete="off"'):''}
 ${field('username',setup?'Username':'Email or username','text','user-round','autocomplete="username"')}
 ${setup?field('email','Email','email','mail'):''}
 ${field('password',setup?'Password (12 characters or more)':'Password','password','lock-keyhole',setup?'minlength="12" autocomplete="new-password"':'autocomplete="current-password"')}
 ${setup?'':`<div class="between"><label class="check"><input name="remember" type="checkbox"> Remember me</label><button class="link" type="button" id="recover">Forgot password?</button></div><p id="recovery" class="inset" hidden>Ask an administrator to reset your password under User Management. The local owner can also use the recovery command in START_HERE.md.</p>`}
 <div class="message bad" id="error" role="alert" hidden></div>
 <button>${setup?'Create administrator':'Sign in'}${icon('arrow-right')}</button><small class="center">${icon('shield-check')} &nbsp; Local workspace · Authorised access only</small></form></div></div>`
 $('theme').onclick=toggle;on('recover',()=>{$('recovery').hidden=!$('recovery').hidden})
 const f=$('auth');$('eye').onclick=()=>{let x=f.elements.password;let hide=x.type==='text';x.type=hide?'password':'text';$('eye').innerHTML=icon(hide?'eye':'eye-off');$('eye').setAttribute('aria-label',hide?'Show password':'Hide password')}
 f.onsubmit=async e=>{e.preventDefault();e.submitter.disabled=true;try{let r=await api('/api/'+(setup?'setup':'login'),Object.fromEntries(new FormData(f)));s.csrf=r.csrf;s.user=r.user;await render()}catch(err){fail(err)}finally{e.submitter.disabled=false}}
}
const avatar=()=>`<div class="avatar">${esc(s.user.username.slice(0,2).toUpperCase())}</div>`
function shell(page,items){
 const [group,id,title]=page
 document.title=title+' · GridShield'
 document.body.classList.remove('open')
 document.body.classList.toggle('mini',localStorage.mini==='yes')
 $('root').innerHTML=`<button class="screen" aria-label="Dismiss navigation" data-menu></button><aside>${brand}<nav>${items.map(([g,k,t,i],n)=>`${items[n-1]?.[0]!==g?`<div class="group">${g}</div>`:''}<a href="#${k}" title="${t}" aria-label="${t}" ${k===id?'aria-current="page" class="active"':''}>${icon(i)}<span>${t}</span></a>`).join('')}</nav><div class="foot"><div class="row nowrap tight"><a href="#settings" title="Settings">${avatar()}<span class="cut">${esc(s.user.username)}<small class="cut">${s.user.role}</small></span></a>${tool('log-out','Sign out','data-logout')}</div><div class="between version"><span>GridShield v2.0</span><a href="#settings" aria-label="Settings">${icon('settings')}</a></div></div></aside>
 <div class="shell"><header>${tool('panel-left','Toggle navigation','data-menu')}<div class="crumb"><span class="sub">${group}</span>${icon('chevron-right')}<b class="cut">${title}</b></div>
 <form class="searchbox" id="global">${icon('search')}<input aria-label="Search consumers" type="search" placeholder="Search consumers…" maxlength="120"></form>
 <div class="mobile">${tool('search','Find consumer','id="find"')}</div>${tag(s.health.ready?'Model online':'Model offline',s.health.ready?'good':'bad')}
 <button class="ghost bell" id="bell" aria-label="Notifications">${icon('bell')}<i class="dot" hidden></i></button>${themeButton()}
 <button class="ghost profile" id="profile" aria-label="Profile menu">${avatar()}${icon('chevron-down')}</button><div id="popup" class="popup card stack" hidden></div></header>
 <main id="main" class="stack loose"><div class="skeleton">Loading ${title}…</div></main></div>`
 $('theme').onclick=()=>{toggle();if($('mode'))$('mode').value=localStorage.theme}
 $('global').onsubmit=e=>{e.preventDefault();s.search=e.target.querySelector('input').value.trim();go('records')}
 on('find',()=>{s.search='';go('records')})
 function popup(key,html){let p=$('popup');p.hidden=!p.hidden&&p.dataset.key===key;p.dataset.key=key;p.innerHTML=html}
 $('profile').onclick=()=>popup('profile',`<b>${esc(s.user.username)} · ${s.user.role}</b>${link('settings','My preferences','settings','plain')}${button('log-out','Sign out','data-logout','alt')}`)
 $('bell').onclick=()=>popup('bell',`<b>${s.source==='demo'?'Demonstration':'Uploaded records'}</b><p>${s.records.filter(x=>x.flagged&&!x.status).length} alerts without a case · ${s.records.filter(x=>x.status&&x.status!=='Closed').length} open investigations</p>${link('queue','Review queue','clipboard-list','plain')}`)
}
let generation=0
async function render(){
 if(!s.user)return
 $('notice').hidden=true
 const current=++generation
 const items=nav.filter(x=>!x[5]||(x[5]==='write'?write():admin()))
 const key=location.hash.slice(1)
 const page=items.find(x=>x[1]===key)||items[0];s.page=page[1];clearCharts();$('modal').close();shell(page,items);window.scrollTo(0,0)
 try{
 const [h,d]=await Promise.all([api('/api/health'),api('/api/dashboard?source='+s.source)])
 if(current!==generation)return
 s.health=h;s.records=d.records;s.dashboard=d;document.querySelector('.bell i').hidden=!d.records.some(x=>x.flagged&&!x.status||x.status&&x.status!=='Closed')
 await page[4]()
 }catch(e){show('');fail(e)}
}
s.render=render
document.addEventListener('click',async e=>{
 const t=e.target.closest('button,a')
 if($('popup')&&!e.target.closest('#popup,#profile,#bell'))$('popup').hidden=true
 if(!t)return
 try{
 if(t.hasAttribute('data-menu')){if(innerWidth<=1000)document.body.classList.toggle('open');else localStorage.mini=document.body.classList.toggle('mini')?'yes':'no'}
 if(t.matches('a[href^="#"]')&&!t.closest('nav')&&t.hash===location.hash)await render()
 if(t.closest('nav')){document.body.classList.remove('open');if(t.hash===location.hash)await render()}
 if(t.hasAttribute('data-logout')){await api('/api/logout',{});history.replaceState(null,'',location.pathname);location.reload()}
 if(t.dataset.record){s.selected=await api('/api/analyses/'+t.dataset.record);clearCharts();detail(s.selected);window.scrollTo(0,0)}
 }catch(e){fail(e)}
})
document.addEventListener('keydown',e=>{if(e.key==='Escape'){document.body.classList.remove('open');if($('popup'))$('popup').hidden=true}})
document.addEventListener('change',e=>{if(e.target.hasAttribute('data-source')){localStorage.source=s.source=e.target.value;s.selected=null;s.recent=null;s.search='';render()}})
window.onhashchange=render
theme()
try{const [auth,h]=await Promise.all([api('/api/me'),api('/api/health')]);Object.assign(s,{user:auth.user,csrf:auth.csrf,health:h});if(s.user)await render();else login(auth.setup)}catch(e){$('root').innerHTML=`<main><h2>Unable to connect</h2><p>${esc(e.message)}</p><a href="/">Retry</a></main>`}

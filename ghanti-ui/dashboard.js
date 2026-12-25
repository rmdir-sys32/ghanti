if(!localStorage.ghanti_token)location.replace('login.html')
const $=id=>document.getElementById(id)
const icon=name=>'<svg aria-hidden="true"><use href="dashboard-icons.svg#'+name+'"/></svg>'
document.querySelectorAll('[data-icon]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon)))
const menu=document.querySelector('.menu'),side=document.querySelector('aside')
function collapse(value){
 side.classList.toggle('closed',value)
 menu.setAttribute('aria-expanded',String(!value))
}
const mobile=matchMedia('(max-width:760px)')
collapse(mobile.matches)
mobile.onchange=()=>collapse(mobile.matches)
menu.onclick=()=>collapse(!side.classList.contains('closed'))
document.querySelectorAll('.integration').forEach((box,i)=>{
 const code=box.querySelector('code')
 if(!i)code.textContent=JSON.stringify(JSON.parse(code.textContent),null,2)
 box.querySelector('h3').insertAdjacentHTML('afterbegin',icon(i?'Link2':'PanelLeft'))
 const btn=document.createElement('button')
 btn.className='secondary'
 btn.innerHTML=icon('Copy')+'Copy'
 btn.onclick=async()=>{
 try{await navigator.clipboard.writeText(code.textContent.replace(/^POST /,''));btn.textContent='Copied'}
 catch{btn.textContent='Select text to copy'}
 setTimeout(()=>btn.innerHTML=icon('Copy')+'Copy',1800)
 }
 box.append(btn)
})
let page,calls=null,settings={},sample=false,error=false
function route(){
 page=location.hash.slice(1)
 if(!['settings','conditions','test','calls','connect','conversations'].includes(page))page='calls'
 for(const id of ['settings','conditions','test','calls','connect','callsList']){
 $(id).hidden=!(id===page||id==='connect'&&page==='calls'||id==='callsList'&&['calls','conversations'].includes(page))
 }
 document.querySelectorAll('nav a').forEach(a=>{
 if(a.hash==='#'+page)a.setAttribute('aria-current','page')
 else a.removeAttribute('aria-current')
 })
 document.querySelector('h1').textContent=({calls:'Your agent can reach you',test:'Test call',settings:'Settings',connect:'Connect',conditions:'Conditions',conversations:'Conversations'})[page]
 document.querySelector('.intro').hidden=page!=='calls'
 if(mobile.matches)collapse(true)
 $('feedback').textContent=''
 render()
 window.scrollTo(0,0)
}
window.onhashchange=route
function render(){
 const list=$('callsList'),latest=calls?.[0]
 $('state').textContent=latest?'Latest call · '+latest.status.replaceAll('_',' '):'Test call'
 $('subject').textContent=latest?.summary||'Try your first Ghanti call'
 $('destination').textContent=latest?.question|| (settings.owner_phone_set?'Calling number · '+settings.owner_phone_masked:'Save your phone number in Settings to get started.')
 const rows=page==='conversations'?[...(calls||[])]:calls?.slice(0,4)||[]
 if(sample&&page==='conversations')rows.unshift({id:'sample',summary:'Sample transcript',status:'Example',user_response:'Assistant: Hi Tabish, MVP working. Deploy now?\nYou: Yes, deploy it.\nAssistant: Got it.'})

 const open=new Set([...list.querySelectorAll('tr.detail:not([hidden])')].map(d=>d.dataset.id))
 list.replaceChildren()
 const head=document.createElement('div')
 head.className='log-head'
 head.textContent='What each call includes'
 const count=document.createElement('span')
 count.textContent=rows.length+' '+(rows.length===1?'call':'calls')
 head.append(count)
 list.append(head)
 if(!rows.length){
 const p=document.createElement('p');p.className='empty'
 p.textContent=error?'Call history unavailable. Reconnecting…':calls?'No calls yet. Your call history will appear here.':'Loading…'
 list.append(p);return
 }
 const table=document.createElement('table')
 table.innerHTML='<thead><tr>'+['Call','Question','Status','Time','Your reply','Conversation'].map(t=>'<th scope="col">'+t+'</th>').join('')+'</tr></thead><tbody></tbody>'
 const body=table.tBodies[0]
 for(const c of rows){
 const tr=document.createElement('tr')
 const labels=['Call','Question','Status','Time','Your reply','Conversation']
 const values=[c.summary||c.agent_name,c.question||'—',String(c.status||'unknown').replace(/[\u2713\u2714\u2705\uFE0F]/g,'').trim().replaceAll('_',' '),c.created_at?new Date(c.created_at*1000).toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}):'—',c.user_response||'—','']
 values.forEach((v,i)=>{
 const td=document.createElement('td');td.dataset.label=labels[i]
 if(i===2){const badge=document.createElement('span');badge.className='status-badge '+(/fail|error/i.test(v)?'failed':/calling|pending/i.test(v)?'pending':/complete|success/i.test(v)?'default':'outline');badge.textContent=v;td.append(badge)}
 else if(i===5){
 const btn=document.createElement('button');btn.className='secondary view';btn.textContent='View'
 btn.setAttribute('aria-expanded',String(open.has(String(c.id))))
 btn.onclick=()=>{detail.hidden=!detail.hidden;btn.setAttribute('aria-expanded',String(!detail.hidden));btn.textContent=detail.hidden?'View':'Close'}
 td.append(btn)
 }else{td.textContent=v||'—';if(i===0)td.className='call-title'}
 tr.append(td)
 })
 const detail=document.createElement('tr');detail.className='detail';detail.dataset.id=c.id;detail.hidden=!open.has(String(c.id))
 const td=document.createElement('td');td.colSpan=6
 const p=document.createElement('p')
 p.textContent=(Array.isArray(c.transcript)?c.transcript.map(t=>t.role+': '+(t.en_text||t.text||'')).join('\n'):'')||c.user_response||'No transcript yet'
 td.append(p);detail.append(td);body.append(tr,detail)
 }
 list.append(table)

}
async function api(path,data){
 const r=await fetch('/api/'+path,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{})
 const result=await r.json()
 if(!r.ok)throw Error(typeof result.detail==='string'?result.detail:'Check the entered values.')
 return result
}
async function load(){
 try{
 const [s,rows]=await Promise.all([api('settings'),api('calls')])
 if(!error&&JSON.stringify([settings,calls])===JSON.stringify([s,rows]))return
 settings=s;calls=rows;error=false
 $('ownerStatus').textContent=s.owner_phone_set?'Saved '+s.owner_phone_masked:'No phone saved'
 $('limit').textContent='Demo limit: '+s.calls_used+' / '+s.demo_call_limit+' calls used'
 $('owner').textContent=s.owner_name||'Ghanti'
 document.querySelectorAll('.avatar').forEach(a=>a.textContent=$('owner').textContent.trim().split(/\s+/).slice(0,2).map(w=>w[0]).join('').toUpperCase())
 render()
 }catch{error=true;render()}
}
async function send(id,path,data){
 const btn=$(id).querySelector('button')
 btn.disabled=true;$('feedback').textContent='Sending…'
 try{
 const r=await api(path,data)
 $('feedback').textContent=id==='settings'?'Owner saved.':'Call status · '+r.status.replaceAll('_',' ')
 await load()
 }catch(e){$('feedback').textContent=e.message}
 finally{btn.disabled=false}
}
function saveOwner(){send('settings','settings',{owner_name:$('name').value,owner_phone_number:$('phone').value})}
function testCall(){send('test','calls',{summary:$('summary').value,question:$('question').value,agent_name:'coding agent',source:'ui'})}
async function hardcoded(){try{await api('sample-call',{});await load();location.hash='conversations'}catch(e){feedback.textContent=e.message}}
function saveConditions(){
 localStorage.ghantiCondition=$('cond').value
 localStorage.ghantiQuiet=$('quiet').value
 $('saved').textContent='Saved in this browser only. These preferences do not control live calls.'
}
$('cond').value=localStorage.ghantiCondition||'finished'
$('quiet').value=localStorage.ghantiQuiet||''
route();load();setInterval(load,5000)


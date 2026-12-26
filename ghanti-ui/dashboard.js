// Ghanti dashboard: single source for all dashboard behaviour.
// Sections are separate pages via hash routing; only one shows at a time.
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
 if(!['settings','test','calls','connect','conversations'].includes(page))page='calls'
 for(const id of ['settings','test','calls','connect','callsList']){
 $(id).hidden=!(id===page||id==='connect'&&page==='calls'||id==='callsList'&&['calls','conversations'].includes(page))
 }
 document.querySelectorAll('nav a').forEach(a=>{
 if(a.hash==='#'+page)a.setAttribute('aria-current','page')
 else a.removeAttribute('aria-current')
 })
 document.querySelector('h1').textContent=({calls:'Your agent can reach you',test:'Test call',settings:'Settings',connect:'Connect',conversations:'Conversations'})[page]
 document.querySelector('.intro').hidden=page!=='calls'
 if(mobile.matches)collapse(true)
 $('feedback').textContent=''
 if(page==='calls'){$('connect').hidden=true;document.querySelector('h1').textContent='Call log'}
 render()
 window.scrollTo(0,0)
}
window.onhashchange=route
let viewing=null
function renderChat(c,list){
 list.replaceChildren()
 const head=document.createElement('div');head.className='log-head'
 head.innerHTML='<button class="secondary view" type="button">‹ Back to calls</button><span></span>'
 head.querySelector('button').onclick=()=>{viewing=null;render()}
 head.lastChild.textContent=[(c.status||'').replaceAll('_',' '),c.created_at&&new Date(c.created_at*1000).toLocaleString()].filter(Boolean).join(' · ')
 const title=document.createElement('div');title.className='chat-title'
 title.innerHTML='<b></b><small></small>'
 title.querySelector('b').textContent=c.summary||c.agent_name||'Ghanti call'
 title.querySelector('small').textContent=c.question||''
 const chat=document.createElement('div');chat.className='chat'
 let msgs=(Array.isArray(c.transcript)?c.transcript:[]).map(t=>({role:t.role||'agent',text:t.en_text||t.text||''})).filter(m=>m.text)
 if(!msgs.length&&c.user_response&&/^(Assistant|Agent|You|User):/m.test(c.user_response))msgs=c.user_response.split('\n').map(line=>{const m=line.match(/^(Assistant|Agent|You|User):\s*(.*)$/);return m?{role:m[1],text:m[2]}:{role:'agent',text:line}}).filter(m=>m.text)
 if(!msgs.length){
  if(c.summary||c.question)msgs.push({role:'agent',text:[c.summary,c.question].filter(Boolean).join(' ')})
  if(c.user_response)msgs.push({role:'user',text:c.user_response})
 }
 if(!msgs.length){const p=document.createElement('p');p.className='empty';p.textContent='No transcript yet.';chat.append(p)}
 for(const m of msgs){
  const user=/user|you|human/i.test(m.role)
  const row=document.createElement('div');row.className='msg '+(user?'user':'agent')
  row.innerHTML='<small></small><div class="bubble"></div>'
  row.querySelector('small').textContent=user?'You':'Agent'
  row.querySelector('.bubble').textContent=m.text
  chat.append(row)
 }
 list.append(head,title,chat)
 // Trace: real steps saved in DB (call_traces), same format as text test.
 const traceHead=document.createElement('div');traceHead.className='chat-title'
 traceHead.innerHTML='<b>Trace</b><small>Saved in DB, in order</small>'
 const traceBox=document.createElement('pre');traceBox.className='muted';traceBox.style.whiteSpace='pre-wrap'
 const steps=Array.isArray(c.trace)?c.trace:[]
 traceBox.textContent=steps.length?steps.map(t=>{const when=t.created_at?new Date(t.created_at*1000).toLocaleTimeString()+' ':'';return when+'['+t.step+'] '+t.detail}).join('\n'):'No trace saved for this call yet.'
 list.append(traceHead,traceBox)
}
function render(){
 const list=$('callsList'),rows=[...(calls||[])]
 if(sample&&page==='conversations')rows.unshift({id:'sample',summary:'Sample transcript',status:'Example',user_response:'Assistant: Hi Tabish, MVP working. Deploy now?\nYou: Yes, deploy it.\nAssistant: Got it.'})
 if(viewing&&calls){const current=rows.find(c=>String(c.id)===String(viewing));if(current){renderChat(current,list);return}viewing=null}
 list.replaceChildren()
 const head=document.createElement('div');head.className='log-head'
 head.innerHTML='<span>What each call includes</span><span class="log-actions"><span class="log-count"></span><a class="primary" href="#test">Make a call</a></span>'
 head.querySelector('.log-count').textContent=calls?rows.length+(rows.length===1?' call':' calls'):'Loading'
 const table=document.createElement('table')
 table.innerHTML='<thead><tr><th>Call</th><th>Question</th><th>Status</th><th>Time</th><th>Your reply</th><th>Conversation</th></tr></thead>'
 const body=document.createElement('tbody');table.append(body);list.append(head,table)
 if(!rows.length){
  if(!calls&&!error){for(let i=0;i<4;i++){const tr=document.createElement('tr');tr.className='skeleton';tr.innerHTML='<td><span></span></td>'.repeat(6);body.append(tr)}return}
  const tr=document.createElement('tr'),td=document.createElement('td')
  td.colSpan=6;td.className='empty'
  td.textContent=error?'Call history unavailable. Reconnecting…':'No calls yet. Your call history will appear here.'
  tr.append(td);body.append(tr);return
 }
 for(const c of rows){
  const status=(c.status||'').replaceAll('_',' ')
  const tr=document.createElement('tr')
  tr.innerHTML='<td><b></b><small></small></td><td></td><td><span class="status-badge"></span></td><td></td><td></td><td><button class="secondary view" type="button">View</button> <button class="secondary delete" type="button">Delete</button></td>'
  tr.querySelector('b').textContent=c.summary||c.agent_name||'Ghanti call'
  tr.querySelector('small').textContent=[c.agent_name,c.source].filter(Boolean).join(' · ')
  tr.children[1].textContent=c.question||'—'
  const badge=tr.querySelector('.status-badge');badge.textContent=status||'—';badge.classList.add(/fail|error/i.test(status)?'failed':/calling|pending/i.test(status)?'pending':/complete|success/i.test(status)?'default':'outline')
  tr.children[3].textContent=c.created_at?new Date(c.created_at*1000).toLocaleString():'—'
  tr.children[4].textContent=c.user_response||'—'
  const btn=tr.querySelector('.view')
  btn.onclick=async()=>{viewing=c.id;try{const r=await fetch('/api/calls/'+encodeURIComponent(c.id));if(r.ok){const fresh=await r.json();const i=calls.findIndex(x=>String(x.id)===String(c.id));if(i>=0)calls[i]=fresh}}catch(e){}render()}




  const del=tr.querySelector('.delete')
  del.onclick=async()=>{if(!confirm('Delete this call from the log? Its trace will also be deleted.'))return;del.disabled=true;del.textContent='Deleting...';try{const r=await fetch('/api/calls/'+encodeURIComponent(c.id),{method:'DELETE'});if(!r.ok)throw Error('Delete failed');calls=(calls||[]).filter(x=>String(x.id)!==String(c.id));if(String(viewing)===String(c.id))viewing=null;render()}catch(e){del.disabled=false;del.textContent='Delete';alert(e.message)}}
  body.append(tr)
 }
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
// One call/test at a time: disable Call me / Sample / Run text test while
// any is running locally, or while the call list shows a recent
// calling/pending/simulated record (real call still in progress).
// Backend also rejects duplicates with 409; this is the visible half.
let localBusy=false
const runButtons=[['callBtn','Call me'],['sampleBtn','Use sample transcript'],['simBtn','Run text test']]
function activeCallRunning(){
 const now=Date.now()/1000
 return (calls||[]).some(c=>{const t={calling:300,pending:300,simulated:90}[c.status];return t&&now-(c.created_at||0)<t})
}
function syncRunButtons(){
 const busy=localBusy||activeCallRunning()
 for(const [id,label] of runButtons){const b=$(id);if(!b)continue;b.disabled=busy;b.textContent=busy?'Running...':label}
}
async function withBusy(fn){
 if(localBusy||activeCallRunning()){syncRunButtons();return}
 localBusy=true;syncRunButtons()
 try{await fn()}finally{localBusy=false;syncRunButtons()}
}
function testCall(){withBusy(async()=>{await send('test','calls',{summary:$('summary').value,question:$('question').value,context:$('context').value,agent_name:'coding agent',source:'ui'});syncRunButtons();await load();syncRunButtons()})}
fetch('/health').then(r=>r.json()).then(d=>{$('envBadge').textContent='Database: '+d.env+' ('+d.db+')'}).catch(()=>{})
document.getElementById('logout').onclick=()=>localStorage.removeItem('ghanti_token')
fetch('/api/me',{headers:{Authorization:'Bearer '+(localStorage.ghanti_token||'')}}).then(r=>r.ok?r.json():null).then(d=>{if(!d||!d.link)return;const a=document.createElement('a');a.href=d.link.href;a.textContent=d.link.label;document.getElementById('navigation').insertBefore(a,document.getElementById('logout'))}).catch(()=>{})
async function hardcoded(){await withBusy(async()=>{try{const d=await api('sample-call',{});$('feedback').textContent='Sample saved in DB: '+(d.env||'')+' ('+(d.db||'')+') call_id='+d.id;await load();location.hash='calls'}catch(e){$('feedback').textContent=e.message}}) }
async function simulate(){await withBusy(async()=>{$('simOut').textContent='Running...';try{const r=await fetch('/api/simulate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({summary:$('summary').value||'Login and dashboard done',question:$('question').value||'Deploy now?',context:$('context').value,conversation:$('simText').value,coding_agent_answer:$('simAnswer').value,wait_seconds:$('simAnswer').value?0:20})});const d=await r.json();if(!r.ok)throw Error(d.detail||'Text test failed');let saved=d;try{const r2=await fetch('/api/calls/'+encodeURIComponent(d.call_id));if(r2.ok)saved=await r2.json()}catch(e){}$('simOut').textContent=((saved.trace||d.trace)||[]).map(t=>{const when=t.created_at?new Date(t.created_at*1000).toLocaleTimeString()+' ':'';return when+'['+t.step+'] '+t.detail}).join('\n')+'\n\nSaved in DB: '+(d.env||'')+' ('+(d.db||'')+') call_id='+d.call_id+'. See it later: Calls -> View -> Trace.' +'\n\nTool calls: '+JSON.stringify(d.tool_calls)+'\nYour reply to coding agent: '+(d.user_response||'(none)');await load()}catch(e){$('simOut').textContent='Failed: '+e.message}}) }
route();load().then(syncRunButtons);setInterval(async()=>{await load();syncRunButtons()},5000)

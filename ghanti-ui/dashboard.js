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
 box.querySelector('h3').insertAdjacentHTML('afterbegin',icon(i?'Link2':'PanelLeft'))
 const btn=document.createElement('button')
 btn.className='secondary'
 btn.innerHTML=icon('Copy')+'Copy'
 btn.onclick=async()=>{
 const restore=setBusy(btn,'Copying...');if(!restore)return
 try{await navigator.clipboard.writeText(code.textContent.replace(/^POST /,''));btn.textContent='Copied'}
 catch{btn.textContent='Select text to copy'}
 setTimeout(restore,1800)
 }
 box.append(btn)
})

// Loader helper: disable button + spinner + pending text until the
// response arrives; restore() re-enables on success/error/timeout.
function setBusy(btn,pendingText){
 if(!btn||btn.disabled)return null
 const original=btn.innerHTML
 btn.disabled=true;btn.setAttribute('aria-busy','true')
 btn.innerHTML='<span class="spinner" aria-hidden="true"></span>'+pendingText
 return ()=>{btn.disabled=false;btn.removeAttribute('aria-busy');btn.innerHTML=original}
}
let page,calls=null,settings={},sample=false,error=false
let profileReady = false
let tourShown = false
let setupTourShown = false

// Start a Driver.js tour once per account in this browser.
// Guarded: if vendor file failed to load, dashboard still works
// and tour is not marked shown, so it can retry next load.
function startTour(key, steps) {
 const make = window.driver?.js?.driver
 if (!make || localStorage.getItem(key)) return false
 const tour = make({
  showProgress: true,
  steps,
  onDestroyStarted: (_element, _step, options) => {
   localStorage.setItem(key, '1')
   options.driver.destroy()
  }
 })
 tour.drive()
 return true
}

function tourUser() {
 try {
  const payload = localStorage.ghanti_token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
  return JSON.parse(atob(payload)).sub
 } catch { return null }
}

function updateOnboarding(profile) {
 const ready = Boolean(profile.owner_name?.trim() && profile.owner_phone_set)
 const wasReady = profileReady
 profileReady = ready
 document.body.classList.toggle('setup-required', !ready)
 const user = tourUser()
 if (!ready) {
  if (location.hash !== '#settings') history.replaceState(null, '', '#settings')
  if (page !== 'settings') route()
  // New signup: tour starts here, guiding name + phone verification.
  if (!setupTourShown && user) {
   setupTourShown = startTour('ghanti-setup-tour-v1:' + user, [
    {element: '#name', popover: {title: 'Welcome to Ghanti', description: 'Enter your name first.'}},
    {element: '#phone', popover: {title: 'Verify your phone', description: 'Enter your number, then Call me with a code. Ghanti rings you and speaks a 6-digit code.'}},
    {element: '#otp', popover: {title: 'Enter the code', description: 'Type the 6 digits you heard, then Verify number. Your dashboard opens after that.'}}
   ])
  }
  return
 }
 if (!wasReady) route()
 if (tourShown || !user) return
 tourShown = startTour('ghanti-tour-v1:' + user, [
  ['calls','Call log','See who called and what happened.'],
  ['conversations','Conversations','Open a call to read the conversation.'],
  ['connect','Connect','Find the connection details for your coding agent or webhook.'],
  ['api-keys','API keys','Generate a key for your agent here. Delete it and it stops working at once.']
 ].map(([section,title,description]) => ({
  element: 'main h1',
  popover: {title,description},
  onHighlightStarted: () => { history.replaceState(null, '', '#' + section); route() }
 })))
}

function route(){
 page=profileReady ? location.hash.slice(1) : 'settings'
 if(!['settings','test','calls','connect','conversations','api-keys'].includes(page))page='calls'
 for(const id of ['settings','test','calls','connect','callsList','api-keys']){
 $(id).hidden=!(id===page||id==='callsList'&&['calls','conversations'].includes(page))
 }
 document.querySelectorAll('nav a').forEach(a=>{
 if(a.hash==='#'+page)a.setAttribute('aria-current','page')
 else a.removeAttribute('aria-current')
 })
 document.querySelector('h1').textContent=({calls:'Your agent can reach you',test:'Test call',settings:'Settings',connect:'Connect',conversations:'Conversations','api-keys':'API keys'})[page]
 document.querySelector('.intro').hidden=page!=='calls'
 if(mobile.matches)collapse(true)
 $('feedback').textContent=''
 if(page==='calls')document.querySelector('h1').textContent='Call log'
 if(page==='api-keys'&&window.loadApiKeys)window.loadApiKeys()
 render()
 window.scrollTo(0,0)
}
window.onhashchange=route
let viewing=null
function renderChat(c,list){
 list.replaceChildren()
 const head=document.createElement('div');head.className='log-head'
 head.innerHTML='<button class="secondary view" type="button">â€¹ Back to calls</button><span></span>'
 head.querySelector('button').onclick=()=>{viewing=null;render()}
 head.lastChild.textContent=[(c.status||'').replaceAll('_',' '),c.created_at&&new Date(c.created_at*1000).toLocaleString()].filter(Boolean).join(' Â· ')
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
  td.textContent=error?'Call history unavailable. Reconnectingâ€¦':'No calls yet.'
  tr.append(td);body.append(tr);return
 }
 for(const c of rows){
  const status=(c.status||'').replaceAll('_',' ')
  const tr=document.createElement('tr')
  tr.innerHTML='<td><b></b><small></small></td><td></td><td><span class="status-badge"></span></td><td></td><td></td><td><button class="secondary view" type="button">View</button> <button class="secondary delete" type="button">Delete</button></td>'
  tr.querySelector('b').textContent=c.summary||c.agent_name||'Ghanti call'
  tr.querySelector('small').textContent=[c.agent_name,c.source].filter(Boolean).join(' Â· ')
  tr.children[1].textContent=c.question||'â€”'
  const badge=tr.querySelector('.status-badge');badge.textContent=status||'â€”';badge.classList.add(/fail|error/i.test(status)?'failed':/calling|pending/i.test(status)?'pending':/complete|success/i.test(status)?'default':'outline')
  tr.children[3].textContent=c.created_at?new Date(c.created_at*1000).toLocaleString():'â€”'
  tr.children[4].textContent=c.user_response||'â€”'
  const btn=tr.querySelector('.view')
  btn.onclick=async()=>{const restore=setBusy(btn,'Loading...');if(!restore)return;viewing=c.id;try{const r=await fetch('/api/calls/'+encodeURIComponent(c.id),{headers:{Authorization:'Bearer '+localStorage.ghanti_token}});if(r.ok){const fresh=await r.json();const i=calls.findIndex(x=>String(x.id)===String(c.id));if(i>=0)calls[i]=fresh}}catch(e){}finally{restore()}render()}




  const del=tr.querySelector('.delete')
  del.onclick=async()=>{if(!confirm('Delete this call from the log? Its trace will also be deleted.'))return;const restore=setBusy(del,'Deleting...');if(!restore)return;try{const r=await fetch('/api/calls/'+encodeURIComponent(c.id),{method:'DELETE',headers:{Authorization:'Bearer '+localStorage.ghanti_token}});if(!r.ok)throw Error('Delete failed');calls=(calls||[]).filter(x=>String(x.id)!==String(c.id));if(String(viewing)===String(c.id))viewing=null;render()}catch(e){alert(e.message)}finally{restore()}}
  body.append(tr)
 }
}
async function api(path,data){
 const ctrl=new AbortController();const timer=setTimeout(()=>ctrl.abort(),60000)
 let r
 try{r=await fetch('/api/'+path,{method:data?'POST':'GET',headers:{'Content-Type':'application/json',Authorization:'Bearer '+localStorage.ghanti_token},body:data?JSON.stringify(data):undefined,signal:ctrl.signal})}
 catch(e){throw Error(e.name==='AbortError'?'Server is taking too long. Please try again.':'Could not reach the server. Please try again.')}
 finally{clearTimeout(timer)}
 const result=await r.json()
 if(!r.ok)throw Error(typeof result.detail==='string'?result.detail:'Check the entered values.')
 return result
}
async function load(){
 try{
 const s=await api('settings')
 updateOnboarding(s)
 const rows=profileReady ? await api('calls') : []
 // Saved-number line updates even when nothing else changed, so a
 // verify success is visible without waiting for another change.
 $('ownerStatus').textContent=s.owner_phone_set?'Saved '+s.owner_phone_masked:'No phone saved'
 if(!error&&JSON.stringify([settings,calls])===JSON.stringify([s,rows]))return
 settings=s;calls=rows;error=false
 if($('signedInAs')&&s.email)$('signedInAs').textContent='Signed in as '+s.email
 $('limit').textContent='Demo limit: '+s.calls_used+' / '+s.demo_call_limit+' calls used'
 $('owner').textContent=s.owner_name||'Ghanti'
 document.querySelectorAll('.avatar').forEach(a=>a.textContent=$('owner').textContent.trim().split(/\s+/).slice(0,2).map(w=>w[0]).join('').toUpperCase())
 render()
 }catch{error=true;render()}
}
async function send(id,path,data){
 const btn=$(id).querySelector('button')
 const restore=setBusy(btn,id==='settings'?'Saving...':'Calling...');if(!restore)return
 $('feedback').textContent='Sending...'
 try{
 const r=await api(path,data)
 $('feedback').textContent=id==='settings'?'Owner saved.':'Call status Â· '+r.status.replaceAll('_',' ')
 await load()
 }catch(e){$('feedback').textContent=e.message}
 finally{restore()}
}
// One verification request at a time: duplicate clicks used to fire
// a second submit whose 400 overwrote the success message.
let verifyBusy=false
async function verifyAction(path, data){
 if(verifyBusy)return
 verifyBusy=true
 const pending=path==='settings/verify'?'Verifying...':path==='settings'?'Saving...':'Calling...'
 const restores=['verifyBtn','callCodeBtn'].map(id=>setBusy($(id),pending)).filter(Boolean)
 $('verificationResult').textContent=pending
 try{
  const result=await api(path,data)
  $('verificationResult').textContent=result.message||result.key||'Done.'
  if(path==='settings/verify'&&result.verified){
   $('otp').value=''
   if(result.owner_phone_masked)$('ownerStatus').textContent='Saved '+result.owner_phone_masked
  }
  await load()
  if(path==='settings/verify'&&result.verified){
   $('verificationResult').textContent=result.message
   location.hash='calls'
  }
 }catch(e){$('verificationResult').textContent=e.message}
 finally{
  verifyBusy=false
  restores.forEach(restore=>restore())
 }
}
function saveOwner(){const code=$('otp').value.trim();if(code)return verifyAction('settings/verify',{code,owner_name:$('name').value,owner_phone_number:$('phone').value});if(!$('name').value.trim()){$('name').focus();$('verificationResult').textContent='Enter your name first.';return}verifyAction('settings',{owner_name:$('name').value,owner_phone_number:$('phone').value})}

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
 for(const [id,label] of runButtons){const b=$(id);if(!b)continue;b.disabled=busy;b.setAttribute('aria-busy',String(busy));b.innerHTML=busy?'<span class="spinner" aria-hidden="true"></span>Running...':label}
}
async function withBusy(fn){
 if(localBusy||activeCallRunning()){syncRunButtons();return}
 localBusy=true;syncRunButtons()
 try{await fn()}finally{localBusy=false;syncRunButtons()}
}
function testCall(){withBusy(async()=>{await send('test','calls',{summary:$('summary').value,question:$('question').value,context:$('context').value,agent_name:'coding agent',source:'ui'});syncRunButtons();await load();syncRunButtons()})}
fetch('/health').then(r=>r.json()).then(d=>{$('envBadge').textContent='Database: '+d.env+' ('+d.db+')'}).catch(()=>{})
document.getElementById('logout').onclick=()=>localStorage.removeItem('ghanti_token')
fetch('/api/me',{headers:{Authorization:'Bearer '+(localStorage.ghanti_token||'')}}).then(r=>r.ok?r.json():null).then(d=>{if(d&&d.email&&$('signedInAs'))$('signedInAs').textContent='Signed in as '+d.email;if(!d||!d.link)return;const a=document.createElement('a');a.href=d.link.href;a.textContent=d.link.label;document.getElementById('navigation').insertBefore(a,document.getElementById('logout'))}).catch(()=>{})
async function hardcoded(){await withBusy(async()=>{try{const d=await api('sample-call',{});$('feedback').textContent='Sample saved in DB: '+(d.env||'')+' ('+(d.db||'')+') call_id='+d.id;await load();location.hash='calls'}catch(e){$('feedback').textContent=e.message}}) }
async function simulate(){await withBusy(async()=>{$('simOut').textContent='Running...';try{const ctrl=new AbortController();const timer=setTimeout(()=>ctrl.abort(),90000);let r;try{r=await fetch('/api/simulate',{method:'POST',signal:ctrl.signal,headers:{'Content-Type':'application/json',Authorization:'Bearer '+localStorage.ghanti_token},body:JSON.stringify({summary:$('summary').value||'Login and dashboard done',question:$('question').value||'Deploy now?',context:$('context').value,conversation:$('simText').value,coding_agent_answer:$('simAnswer').value,wait_seconds:$('simAnswer').value?0:20})})}finally{clearTimeout(timer)}const d=await r.json();if(!r.ok)throw Error(d.detail||'Text test failed');let saved=d;try{const r2=await fetch('/api/calls/'+encodeURIComponent(d.call_id),{headers:{Authorization:'Bearer '+localStorage.ghanti_token}});if(r2.ok)saved=await r2.json()}catch(e){}$('simOut').textContent=((saved.trace||d.trace)||[]).map(t=>{const when=t.created_at?new Date(t.created_at*1000).toLocaleTimeString()+' ':'';return when+'['+t.step+'] '+t.detail}).join('\n')+'\n\nSaved in DB: '+(d.env||'')+' ('+(d.db||'')+') call_id='+d.call_id+'. See it later: Calls -> View -> Trace.' +'\n\nTool calls: '+JSON.stringify(d.tool_calls)+'\nYour reply to coding agent: '+(d.user_response||'(none)');await load()}catch(e){$('simOut').textContent='Failed: '+e.message}}) }
route();load().then(syncRunButtons);setInterval(async()=>{await load();syncRunButtons()},5000)

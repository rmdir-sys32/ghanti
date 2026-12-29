// Ghanti dashboard: single source for all dashboard behaviour.
// Sections are separate pages via hash routing; only one shows at a time.
if (!localStorage.ghanti_token) location.replace('login.html')
function tableDate(seconds) {
    if (!seconds) return '—'
    const d = new Date(seconds * 1000)
    if (Number.isNaN(d.getTime())) return '—'
    return [String(d.getDate()).padStart(2, '0'), String(d.getMonth() + 1).padStart(2, '0'), d.getFullYear()].join('/')
}
const $ = id => document.getElementById(id)
const icon = name => '<svg aria-hidden="true"><use href="dashboard-icons.svg#' + name + '"/></svg>'
document.querySelectorAll('[data-icon]').forEach(el => el.insertAdjacentHTML('afterbegin', icon(el.dataset.icon)))
const menu = document.querySelector('.menu'), side = document.querySelector('aside')
function collapse(value) {
    side.classList.toggle('closed', value)
    menu.setAttribute('aria-expanded', String(!value))
}
const mobile = matchMedia('(max-width:760px)')
collapse(mobile.matches)
mobile.onchange = () => collapse(mobile.matches)
menu.onclick = () => collapse(!side.classList.contains('closed'))
// Loader helper: disable button + spinner + pending text until the
// response arrives; restore() re-enables on success/error/timeout.
function setBusy(btn, pendingText) {
    if (!btn || btn.disabled) return null
    const original = btn.innerHTML
    btn.disabled = true; btn.setAttribute('aria-busy', 'true')
    btn.innerHTML = '<span class="spinner" aria-hidden="true"></span>' + pendingText
    return () => { btn.disabled = false; btn.removeAttribute('aria-busy'); btn.innerHTML = original }
}
// Every request aborts: normal API 30s, call/text explicit longer max,
// so no button can stay pending forever. Abort shows a clear error.
async function fetchWithTimeout(url, options = {}, timeoutMs = 30000) {
    const ctrl = new AbortController(); const timer = setTimeout(() => ctrl.abort(), timeoutMs)
    try { return await fetch(url, { ...options, signal: ctrl.signal }) }
    catch (e) { throw Error(e.name === 'AbortError' ? 'Server is taking too long. Please try again.' : 'Could not reach the server. Please try again.') }
    finally { clearTimeout(timer) }
}
let awaitingOutcome = false
let page, calls = null, settings = {}, error = false
// Marker: inline dashboard.html fallbacks only run when this main
// script is missing/stale; otherwise both used to fetch settings.
window.ghantiMainLoaded = true
// Settings single-flight + 30s cache: dashboard load, inline tour and
// any other caller share ONE /api/settings request (15s timeout).
// No polling interval anywhere; mutations call load(true) to refresh.
let settingsCache = null, settingsCacheAt = 0, settingsPromise = null, loadPromise = null
async function loadSettings(force = false) {
    if (settingsPromise) {
        if (!force) return settingsPromise
        await settingsPromise.catch(() => { }) // stale pre-mutation reply: refetch
        return loadSettings(true)
    }
    if (!force && settingsCache && Date.now() - settingsCacheAt < 30000) return settingsCache
    settingsPromise = api('settings', null, 15000).then(s => { settingsCache = s; settingsCacheAt = Date.now(); return s })
    try { return await settingsPromise } finally { settingsPromise = null }
}
window.loadGhantiSettings = loadSettings
let profileReady = false
let profileKnown = false // false until first settings reply: boot skeleton only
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

let canViewTraces = false
function updateOnboarding(profile) {
    canViewTraces = profile.can_view_traces === true
    $('traceNav').hidden = !canViewTraces
    if (!canViewTraces && page === 'traces') route()
    const ready = Boolean(profile.owner_name?.trim() && profile.owner_phone_set)
    profileKnown = true
    document.body.classList.remove('booting')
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
                { element: '#name', popover: { title: 'Welcome to Ghanti', description: 'Enter your name first.' } },
                { element: '#callCodeBtn', popover: { title: 'Verify your phone', description: 'Enter your number and request a verification call.' } },
                { element: '#otp', popover: { title: 'Enter the code', description: 'Enter the code from the call and select Verify. Your dashboard opens after that.' } }
            ])
        }
        return
    }
    if (!wasReady) route()
    if (tourShown || !user) return
    tourShown = startTour('ghanti-tour-v1:' + user, [
        ['calls', 'Calls', 'Open a call to read the conversation and see what happened.'],
        ['connect', 'Connect', 'Find the connection details for your coding agent or webhook.'],
        ['api-keys', 'API keys', 'Generate a key for your agent here. Delete it and it stops working at once.']
    ].map(([section, title, description]) => ({
        element: 'main h1',
        popover: { title, description },
        onHighlightStarted: () => { history.replaceState(null, '', '#' + section); route() }
    })))
}

function route() {
    if (!profileKnown) return // boot skeleton stays until settings known
    if (!canViewTraces && location.hash === '#traces') history.replaceState(null, '', '#calls')
    if (location.hash === '#conversations') history.replaceState(null, '', '#calls')
    page = profileReady ? location.hash.slice(1) : 'settings'
    if (!['settings', 'test', 'traces', 'calls', 'connect', 'api-keys'].includes(page)) page = 'calls'
    for (const id of ['settings', 'test', 'traces', 'calls', 'connect', 'callsList', 'api-keys']) {
        $(id).hidden = !(id === page || id === 'callsList' && page === 'calls')
    }
    document.querySelectorAll('nav a').forEach(a => {
        if (a.hash === '#' + page) a.setAttribute('aria-current', 'page')
        else a.removeAttribute('aria-current')
    })
    document.querySelector('h1').textContent = ({ calls: 'Calls', traces: 'Traces', test: 'Test call', settings: 'Settings', connect: 'Connect', 'api-keys': 'API keys' })[page]
    document.querySelector('.intro').hidden = page !== 'calls'
    if (mobile.matches) collapse(true)
    $('feedback').textContent = ''
    if (page === 'api-keys' && window.loadApiKeys) window.loadApiKeys()
    render()
    window.scrollTo(0, 0)
}
window.onhashchange = route
let viewing = null

// Trace logs: structured timeline (not a table). One renderer for the
// The Traces page and the text-test output, so both read the same.
// Colour = step category; detail/time/step are set with textContent only.
function traceCategory(step) {
    const s = String(step || '').toLowerCase()
    if (/error|fail/.test(s)) return 'error'
    if (/sample/.test(s)) return 'sample'
    if (/tool_call|pending_question/.test(s)) return 'tool'
    if (/answer|user_response|tool_result/.test(s)) return 'answer'
    if (/done|transcript_saved|completed|success/.test(s)) return 'done'
    if (/trigger|call_record/.test(s)) return 'trigger'
    if (/sarvam|voice_agent|webhook|simulate_turn|call/.test(s)) return 'call'
    return 'sample'
}
function renderTrace(steps, emptyText) {
    const listEl = document.createElement('ol'); listEl.className = 'trace-list'
    const rows = Array.isArray(steps) ? steps : []
    if (!rows.length) {
        const li = document.createElement('li'); li.className = 'trace-item trace-sample'
        li.innerHTML = '<span class="trace-dot"></span><div class="trace-body"><p class="trace-detail"></p></div>'
        li.querySelector('.trace-detail').textContent = emptyText || 'No trace saved yet.'
        listEl.append(li); return listEl
    }
    for (const t of rows) {
        const li = document.createElement('li')
        li.className = 'trace-item trace-' + traceCategory(t.step)
        li.innerHTML = '<span class="trace-dot"></span><div class="trace-body"><div class="trace-meta"><span class="trace-chip"></span><time class="trace-time"></time></div><p class="trace-detail"></p></div>'
        li.querySelector('.trace-chip').textContent = String(t.step || 'step').replaceAll('_', ' ')
        li.querySelector('.trace-time').textContent = t.created_at ? new Date(t.created_at * 1000).toLocaleTimeString() : ''
        li.querySelector('.trace-detail').textContent = t.detail || ''
        listEl.append(li)
    }
    return listEl
}

function callOutcome(call, now = Date.now() / 1000) {
    const status = String(call.status || '').toLowerCase().replace(/[ -]/g, '_')
    if (['calling', 'pending'].includes(status)) {
        if (call.user_response || call.transcript?.length) return 'Connected'
        return now - call.created_at < 300 ? '' : 'Failed'
    }
    if (['busy', 'no_answer', 'noanswer', 'unanswered', 'not_answered', 'rejected'].includes(status)) return 'No answer'
    if (['connected', 'completed', 'answered', 'success', 'successful'].includes(status)) return 'Connected'
    if (['dry_run', 'simulated'].includes(status)) return status.replace('_', ' ')
    return 'Failed'
}

function renderChat(c, list) {
    list.replaceChildren()
    const head = document.createElement('div'); head.className = 'log-head'
    head.innerHTML = '<button class="secondary view" type="button">&lsaquo; Back to calls</button><span></span>'
    head.querySelector('button').onclick = () => { viewing = null; render() }
    head.lastChild.textContent = [callOutcome(c), c.created_at && new Date(c.created_at * 1000).toLocaleString(undefined, {month:'short',day:'numeric',year:'numeric',hour:'numeric',minute:'2-digit'})].filter(Boolean).join(' \u00b7 ')
    const title = document.createElement('div'); title.className = 'chat-title'
    title.innerHTML = '<b></b><small></small>'
    title.querySelector('b').textContent = c.summary || c.agent_name || 'Ghanti call'
    title.querySelector('small').textContent = c.question || ''
    const chat = document.createElement('div'); chat.className = 'chat'; chat.tabIndex = 0; chat.setAttribute('role', 'region'); chat.setAttribute('aria-label', 'Call transcript')
    let msgs = (Array.isArray(c.transcript) ? c.transcript : []).map(t => ({ role: t.role || 'agent', text: t.en_text || t.text || '' })).filter(m => m.text)
    if (!msgs.length && c.user_response && /^(Assistant|Agent|You|User):/m.test(c.user_response)) msgs = c.user_response.split('\n').map(line => { const m = line.match(/^(Assistant|Agent|You|User):\s*(.*)$/); return m ? { role: m[1], text: m[2] } : { role: 'agent', text: line } }).filter(m => m.text)
    if (!msgs.length) {
        if (c.summary || c.question) msgs.push({ role: 'agent', text: [c.summary, c.question].filter(Boolean).join(' ') })
        if (c.user_response) msgs.push({ role: 'user', text: c.user_response })
    }
    if (!msgs.length) { const p = document.createElement('p'); p.className = 'empty'; p.textContent = 'No transcript yet.'; chat.append(p) }
    for (const m of msgs) {
        const user = /user|you|human/i.test(m.role)
        const row = document.createElement('div'); row.className = 'msg ' + (user ? 'user' : 'agent')
        row.innerHTML = '<small></small><div class="bubble"></div>'
        row.querySelector('small').textContent = user ? 'You' : 'Agent'
        row.querySelector('.bubble').textContent = m.text
        chat.append(row)
    }
    list.append(head, title, chat)
}

function fillDeviceIcon(source, c) {
    source.setAttribute('role', 'img')
    const method = (c.source || '').toLowerCase()
    const name = (c.agent_name || '').trim()
    const clients = [
        [/claude.*code/i, 'Claude Code', 'claude-code-color.svg'],
        [/claude/i, 'Claude', 'claude-color.svg'],
        [/codex/i, 'Codex', 'codex-color.svg'],
        [/cursor/i, 'Cursor', 'cursor.svg'],
        [/chatgpt|openai/i, 'ChatGPT', 'openai.svg']
    ]
    const client = clients.find(([pattern]) => pattern.test(name))
    source.className = 'device-label'
    if (method === 'webhook') {
        source.innerHTML = icon('Link2')
        source.title = 'Webhook'; source.setAttribute('aria-label', 'Webhook')
    } else {
        const label = method === 'ui' ? 'Dashboard' : client ? client[1] : 'MCP client'
        if (method === 'ui') source.innerHTML = icon('Phone')
        else {
            const img = document.createElement('img')
            img.src = 'vendor/client-icons/' + (client ? client[2] : 'mcp.svg')
            img.alt = ''
            img.width = img.height = 18
            source.append(img)
        }
        source.title = label; source.setAttribute("aria-label", label)
    }
}

function renderTraces(rows) {
    const picker = $('tracePicker'), trigger = picker.querySelector('summary')
    const search = $('traceSearch'), options = $('traceOptions'), output = $('traceEvents')
    picker.hidden = !rows.length
    if (!rows.length) {
        output.textContent = error ? 'Could not load traces.' : calls ? 'No calls yet.' : 'Loading...'
        return
    }
    const format = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit' })
    const selected = rows.find(c => String(c.id) === picker.dataset.call) || rows[0]
    function describe(call, element) {
        const title = document.createElement('strong'), meta = document.createElement('small')
        title.textContent = call.summary || call.agent_name || 'Untitled call'
        title.title = title.textContent
        const device = document.createElement('span')
        fillDeviceIcon(device, call)
        meta.append(device)
        if (call.created_at) meta.append(format.format(call.created_at * 1000))
        element.replaceChildren(title, meta)
    }
    function choose(call) {
        picker.dataset.call = call.id
        describe(call, $('traceCall'))
        output.replaceChildren(renderTrace(call.trace, 'No trace saved for this call yet.'))
    }
    function filter() {
        const query = search.value.trim().toLowerCase()
        options.replaceChildren()
        for (const call of rows) {
            const button = document.createElement('button')
            button.type = 'button'
            describe(call, button)
            if (![call.summary, call.agent_name, call.source, button.textContent].join(' ').toLowerCase().includes(query)) continue
            button.setAttribute('aria-pressed', String(String(call.id) === picker.dataset.call))
            button.onclick = () => { choose(call); picker.open = false; trigger.focus() }
            options.append(button)
        }
        if (!options.childElementCount) options.textContent = 'No matching calls.'
        options.scrollTop = 0
    }
    choose(selected)
    search.oninput = filter
    picker.ontoggle = () => {
        if (picker.open) { search.value = ''; filter(); search.focus({preventScroll:true}) }
    }
    picker.onkeydown = e => {
        if (e.key === 'Escape') { picker.open = false; trigger.focus() }
    }
    if (picker.open) filter()
}

function render() {
    awaitingOutcome = (calls || []).some(call => !callOutcome(call))
    const list = $('callsList'), rows = [...(calls || [])]
    if (list.nextElementSibling?.classList.contains('table-pages')) list.nextElementSibling.remove()
    if (page === 'traces' && canViewTraces) return renderTraces(rows)
    if (viewing && calls) { const current = rows.find(c => String(c.id) === String(viewing)); if (current) { renderChat(current, list); return } viewing = null }
    list.replaceChildren()
    const head = document.createElement('div'); head.className = 'log-head'
    head.innerHTML = '<span class="log-actions"><span class="log-count"></span><a class="primary" href="#test"><i aria-hidden="true" class="ph ph-phone"></i>Make a call</a></span>'
    head.querySelector('.log-count').textContent = calls ? rows.length + (rows.length === 1 ? ' call' : ' calls') : 'Loading'
    const table = document.createElement('table')
    table.innerHTML = '<thead><tr><th>Call</th><th>Device</th><th>Status</th><th>Time</th><th>Your reply</th><th>Conversation</th></tr></thead>'
    const body = document.createElement('tbody'); table.append(body); list.append(head, table)
    if (!rows.length) {
        if (!calls && !error) { for (let i = 0; i < 4; i++) { const tr = document.createElement('tr'); tr.className = 'skeleton'; tr.innerHTML = '<td><span></span></td>'.repeat(6); body.append(tr) } return }
        const tr = document.createElement('tr'), td = document.createElement('td')
        td.colSpan = 6; td.className = 'empty'
        td.textContent = error ? 'Call history unavailable. Reconnecting\u2026' : 'No calls yet.'
        tr.append(td); body.append(tr); return
    }
    for (const c of rows) {
        const status = callOutcome(c)
        const tr = document.createElement('tr')
        tr.className = "call-row"
        tr.innerHTML = '<td><b></b><small></small></td><td></td><td><span class="status-badge"></span></td><td></td><td></td><td><div class="call-actions"><button class="secondary view" type="button">View</button><button class="secondary delete" type="button" title="Delete call" aria-label="Delete call"><i class="ph ph-trash" aria-hidden="true"></i></button></div></td>'
        tr.querySelector('b').textContent = c.summary || c.agent_name || 'Ghanti call'
        const source = tr.querySelector('small')
        tr.children[1].replaceChildren(source)
        fillDeviceIcon(source, c)
        const badge = tr.querySelector('.status-badge')
        badge.textContent = status || '\u2014'
        badge.classList.add(status === 'Failed' ? 'failed' : status === 'Connected' ? 'default' : 'outline')
        if (!status) badge.title = 'Waiting for the call result'
        if (status === 'Failed' && ['calling', 'pending'].includes(c.status)) badge.title = 'No result received within five minutes'
        tr.children[3].textContent = tableDate(c.created_at)
        tr.children[4].textContent = c.user_response || '\u2014'
        const btn = tr.querySelector('.view')
        btn.onclick = async () => { const restore = setBusy(btn, 'Loading...'); if (!restore) return; viewing = c.id; try { const r = await fetchWithTimeout('/api/calls/' + encodeURIComponent(c.id), { headers: { Authorization: 'Bearer ' + localStorage.ghanti_token } }, 30000); if (r.ok) { const fresh = await r.json(); const i = calls.findIndex(x => String(x.id) === String(c.id)); if (i >= 0) calls[i] = fresh } else throw Error('Could not load call.') } catch (e) { $('feedback').textContent = e.message } finally { restore() } render() }




        const del = tr.querySelector('.delete')
        del.onclick = async () => { if (!confirm('Delete this call from the log? Its trace will also be deleted.')) return; const restore = setBusy(del, ''); if (!restore) return; try { const r = await fetchWithTimeout('/api/calls/' + encodeURIComponent(c.id), { method: 'DELETE', headers: { Authorization: 'Bearer ' + localStorage.ghanti_token } }, 30000); if (!r.ok) throw Error('Delete failed'); calls = (calls || []).filter(x => String(x.id) !== String(c.id)); if (String(viewing) === String(c.id)) viewing = null; render() } catch (e) { alert(e.message) } finally { restore() } }
        body.append(tr)
    }
    if (page === 'calls') paginateTable(list, table)
}
async function api(path, data, timeoutMs = 30000) {
    const r = await fetchWithTimeout('/api/' + path, { method: data ? 'POST' : 'GET', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + localStorage.ghanti_token }, body: data ? JSON.stringify(data) : undefined }, timeoutMs)
    const result = await r.json().catch(() => ({}))
    if (r.status === 401) {
        localStorage.removeItem('ghanti_token')
        location.replace('login.html')
        throw Error('Your session expired. Please sign in again.')
    }
    if (!r.ok) throw Error(typeof result.detail === 'string' ? result.detail : 'Check the entered values.')
    return result
}
async function load(force = false) {
    if (loadPromise) {
        if (!force) return loadPromise
        await loadPromise.catch(() => { })
        return load(true)
    }
    loadPromise = (async () => {
        try {
            const s = await loadSettings(force)
            updateOnboarding(s)
            const rows = profileReady ? await api('calls') : []
            // Saved-number line updates even when nothing else changed, so a
            // verify success is visible without waiting for another change.
            $('ownerStatus').textContent = s.owner_phone_set ? 'Saved ' + s.owner_phone_masked : 'No phone saved'
            if (!error && !(awaitingOutcome && !rows.some(call => !callOutcome(call))) && JSON.stringify([settings, calls]) === JSON.stringify([s, rows])) return
            settings = s; calls = rows; error = false
            if ($('currentName')) $('currentName').textContent = s.owner_name && !/^User-[0-9a-f]{5}$/.test(s.owner_name) ? s.owner_name : 'No name set'
            if ($('name') && $('nameEditor')?.hidden && s.owner_name && !/^User-[0-9a-f]{5}$/.test(s.owner_name)) $('name').value = s.owner_name
            if ($('signedInAs') && s.email) $('signedInAs').textContent = 'Signed in as ' + s.email
            $('owner').textContent = s.owner_name || 'Ghanti'
            document.querySelectorAll('.avatar').forEach(a => a.textContent = $('owner').textContent.trim().split(/\s+/).slice(0, 2).map(w => w[0]).join('').toUpperCase())
            render()
        } catch { error = true; profileKnown = true; document.body.classList.remove('booting'); route(); $('feedback').textContent = 'Could not load your dashboard. Please refresh.' }
    })()
    try { return await loadPromise } finally { loadPromise = null }
}
async function send(id, path, data) {
    const btn = $(id).querySelector('button')
    // withBusy already disabled run buttons; setBusy would return null
    // and silently drop the request (dead Call me, no network).
    const restore = btn.disabled ? () => { } : setBusy(btn, id === 'settings' ? 'Saving...' : 'Calling...'); if (!restore) return
    $('feedback').textContent = 'Sending...'
    try {
        const r = await api(path, data, path === 'calls' ? 60000 : 30000)
        $('feedback').textContent = id === 'settings' ? 'Owner saved.' : 'Call status \u00b7 ' + r.status.replaceAll('_', ' ')
        await load(true)
    } catch (e) { $('feedback').textContent = e.message }
    finally { restore() }
}
// One verification request at a time: duplicate clicks used to fire
// a second submit whose 400 overwrote the success message.
let verifyBusy = false
let requestedPhone = ''
let expiresAt = 0
async function verifyAction(path, data) {
    if (verifyBusy) { $('verificationResult').textContent = 'Already working, please wait...'; return }
    if (path === 'settings') {
        requestedPhone = ''
        $('otp').value = ''
    }
    verifyBusy = true
    const pending = path === 'settings/verify' ? 'Verifying...' : path === 'settings' ? 'Saving...' : 'Calling...'
    const restores = ['callCodeBtn'].map(id => setBusy($(id), pending)).filter(Boolean)
    $('verificationResult').textContent = pending
    try {
        const result = await api(path, data, path === 'settings' ? 60000 : 30000)
        if (path === 'settings' && data.owner_phone_number.trim() === $('phone').value.trim()) {
            requestedPhone = $('phone').value.trim()
            expiresAt = Date.now() + 300000
        }
        if (result.verified) requestedPhone = ''
        $('verificationResult').textContent = result.message || result.key || 'Done.'
        if (path === 'settings/verify' && result.verified) {
            $('otp').value = ''
            if (result.owner_phone_masked) $('ownerStatus').textContent = 'Saved ' + result.owner_phone_masked
        }
        await load(true)
        if (path === 'settings/verify' && result.verified) {
            $('verificationResult').textContent = result.message
            location.hash = 'calls'
        }
    } catch (e) { $('verificationResult').textContent = e.message }
    finally {
        verifyBusy = false
        restores.forEach(restore => restore())
    }
}
function saveOwner() { if (!$('name').value.trim()) { $('name').focus(); $('verificationResult').textContent = 'Enter your name first.'; return } verifyAction('settings', { owner_name: $('name').value, owner_phone_number: $('phone').value }) }

// One call/test at a time: disable Call me / Sample / Run text test while
// any is running locally, or while the call list shows a recent
// calling/pending/simulated record (real call still in progress).
// Backend also rejects duplicates with 409; this is the visible half.
let localBusy = false
const runButtons = [['callBtn', 'Call me'], ['simBtn', 'Run text test']]
function activeCallRunning() {
    const now = Date.now() / 1000
    return (calls || []).some(c => { const t = { calling: 300, pending: 300, simulated: 90 }[c.status]; return t && now - (c.created_at || 0) < t })
}
function syncRunButtons() {
    const busy = localBusy || activeCallRunning()
    for (const [id, label] of runButtons) { const b = $(id); if (!b) continue; b.disabled = busy; b.setAttribute('aria-busy', String(busy)); b.innerHTML = busy ? '<span class="spinner" aria-hidden="true"></span>Running...' : label }
}
async function withBusy(fn) {
    if (localBusy || activeCallRunning()) { syncRunButtons(); return }
    localBusy = true; syncRunButtons()
    try { await fn() } finally { localBusy = false; syncRunButtons() }
}
function testCall() { withBusy(async () => { await send('test', 'calls', { summary: $('summary').value, question: $('question').value, context: $('context').value, agent_name: $('testClientName').value.trim() || 'Unknown client', source: 'ui' }); syncRunButtons() }) }
document.getElementById('logout').onclick = event => {
    if (!window.confirm('Log out of Ghanti?')) {
        event.preventDefault()
        return
    }
    localStorage.removeItem('ghanti_token')
}
fetchWithTimeout('/api/me', { headers: { Authorization: 'Bearer ' + (localStorage.ghanti_token || '') } }, 15000).then(r => r.ok ? r.json() : null).then(d => { if (d && d.email && $('signedInAs')) $('signedInAs').textContent = 'Signed in as ' + d.email }).catch(() => { })
function hardcoded() {
  $('simText').value = 'You: What changes were made to the backend?\nYou: Have the tests passed?\nYou: Is it safe to deploy now?'
  $('simAnswer').value = ''
  $('simText').focus()
}
async function simulate() { await withBusy(async () => { $('simOut').textContent = 'Running...'; try { const ctrl = new AbortController(); const timer = setTimeout(() => ctrl.abort(), 45000); let r; try { r = await fetch('/api/simulate', { method: 'POST', signal: ctrl.signal, headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + localStorage.ghanti_token }, body: JSON.stringify({ client_name: $('simClientName').value, summary: $('summary').value || 'Login and dashboard done', question: $('question').value || 'Deploy now?', context: $('context').value, conversation: $('simText').value, coding_agent_answer: $('simAnswer').value }) }) } finally { clearTimeout(timer) } const d = await r.json(); if (!r.ok) throw Error(d.detail || 'Text test failed'); let saved = d; try { const r2 = await fetchWithTimeout('/api/calls/' + encodeURIComponent(d.call_id), { headers: { Authorization: 'Bearer ' + localStorage.ghanti_token } }, 30000); if (r2.ok) saved = await r2.json() } catch (e) { } const simOut = $('simOut'); simOut.replaceChildren(renderTrace(saved.trace || d.trace, 'No trace saved for this text test.')); const simMeta = document.createElement('div'); simMeta.className = 'trace-meta-note'; simMeta.textContent = 'Saved call_id=' + d.call_id + '. Tool calls: ' + JSON.stringify(d.tool_calls) + '. Your reply to coding agent: ' + (d.user_response || '(none)'); simOut.append(simMeta); await load(true) } catch (e) { $('simOut').textContent = 'Failed: ' + (e.name === 'AbortError' ? 'Text test timed out (45s). Please try again.' : e.message) } }) }
route(); load().then(syncRunButtons) // no polling: load once, refresh after actions

// Refresh active operations after a reload or while another tab is running one.
setInterval(async () => {
  if (document.hidden) return
  try { await load(true); syncRunButtons() } catch (e) {}
}, 5000)

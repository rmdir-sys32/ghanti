// Keep each table's page across refreshes and clamp after deletion.
const tablePages = new WeakMap()
function paginateTable(host, table, reset = false) {
    const body = table.tBodies[0]
    const rows = Array.from(body.rows)
    const total = Math.max(1, Math.ceil(rows.length / 10))
    const controls = document.createElement('div')
    controls.className = 'table-pages'
    controls.innerHTML = '<button type="button" class="secondary">Previous</button><span aria-live="polite"></span><button type="button" class="secondary">Next</button>'
    const [prev, label, next] = controls.children
    const show = requested => {
        const page = Math.max(1, Math.min(requested, total))
        tablePages.set(host, page)
        body.replaceChildren(...rows.slice((page - 1) * 10, page * 10))
        label.textContent = 'Page ' + page + ' of ' + total
        prev.disabled = page === 1
        next.disabled = page === total
    }
    prev.onclick = () => show(tablePages.get(host) - 1)
    next.onclick = () => show(tablePages.get(host) + 1)
    show(reset ? 1 : tablePages.get(host) || 1)
    if (host.nextElementSibling?.classList.contains('table-pages')) host.nextElementSibling.remove()
    host.after(controls)
    controls.hidden = !rows.length
    return controls
}

// Ghanti docs site builder.
// Reads ../docs/engineering/*.md (single source of truth) and renders
// static HTML into dist/. If the docs folder is not present in the
// build checkout (e.g. Vercel root-directory isolation), falls back to
// fetching the same files from GitHub main so the site still builds.
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { marked } from "marked";

const here = dirname(fileURLToPath(import.meta.url));
const docsDir = join(here, "..", "docs", "engineering");
const dist = join(here, "dist");
const RAW = "https://raw.githubusercontent.com/rmdir-sys32/ghanti/main/docs/engineering/";
const BLOB = "https://github.com/rmdir-sys32/ghanti/blob/main/";

// Reading order: index first, then numbered docs.
const ORDER = ["README.md", "01-onboarding.md", "02-hld.md", "03-lld-backend.md",
  "04-call-flow.md", "05-data-model.md", "06-auth-security.md", "07-frontend.md",
  "08-api-mcp-webhook.md", "09-design-decisions.md", "10-performance-scaling.md",
  "11-testing.md", "12-deployment-ops.md", "13-contributing.md", "14-glossary-faq.md"];

const slugOf = (file) => file === "README.md" ? "" : file.replace(/\.md$/, "");
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

async function loadDocs() {
  if (existsSync(docsDir)) {
    const present = readdirSync(docsDir).filter((f) => f.endsWith(".md"));
    const files = [...ORDER.filter((f) => present.includes(f)),
      ...present.filter((f) => !ORDER.includes(f)).sort()];
    return files.map((file) => ({ file, md: readFileSync(join(docsDir, file), "utf8") }));
  }
  console.log("docs/engineering not in checkout, fetching from GitHub main");
  const out = [];
  for (const file of ORDER) {
    const res = await fetch(RAW + file);
    if (!res.ok) throw new Error(`fetch ${file}: ${res.status}`);
    out.push({ file, md: await res.text() });
  }
  return out;
}

// Rewrite relative markdown links: sibling docs -> site routes,
// anything else in the repo -> GitHub blob view.
function rewriteLinks(html) {
  return html.replace(/href="([^"]+)"/g, (m, href) => {
    if (/^(https?:|mailto:|#)/.test(href)) return m;
    const [path, anchor] = href.split("#");
    const base = path.split("/").pop();
    if (ORDER.includes(base) && !path.includes("../")) {
      const slug = slugOf(base);
      return `href="/${slug ? slug + "/" : ""}${anchor ? "#" + anchor : ""}"`;
    }
    const repoPath = path.replace(/^(\.\.\/)+/, (up) =>
      up.length > 3 ? "" : "docs/");
    return `href="${BLOB}${repoPath}${anchor ? "#" + anchor : ""}"`;
  });
}

function render(md) {
  let html = marked.parse(md);
  // Mermaid fences become diagrams, rendered client-side.
  html = html.replace(/<pre><code class="language-mermaid">([\s\S]*?)<\/code><\/pre>/g,
    (_, code) => `<pre class="mermaid">${code}</pre>`);
  // Scrollable tables on mobile.
  html = html.replace(/<table>/g, '<div class="overflow-x-auto"><table class="table table-sm">')
    .replace(/<\/table>/g, "</table></div>");
  // Heading anchors.
  html = html.replace(/<h([23])>([\s\S]*?)<\/h\1>/g, (_, level, inner) => {
    const text = inner.replace(/<[^>]+>/g, "");
    const id = text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
    return `<h${level} id="${id}">${inner}</h${level}>`;
  });
  return rewriteLinks(html);
}

const CSS = `
[data-theme="ghanti-dark"]{color-scheme:dark;--color-base-100:#0a0a0a;--color-base-200:#171717;--color-base-300:#262626;--color-base-content:#fafafa;--color-primary:#ff3355;--color-primary-content:#ffffff;--color-secondary:#262626;--color-secondary-content:#fafafa;--color-accent:#f5c518;--color-accent-content:#1a1512;--color-neutral:#171717;--color-neutral-content:#fafafa;--color-info:#60a5fa;--color-info-content:#0a0a0a;--color-success:#4ade80;--color-success-content:#0a0a0a;--color-warning:#f5c518;--color-warning-content:#1a1512;--color-error:#ff3355;--color-error-content:#ffffff;--radius-selector:1rem;--radius-field:.5rem;--radius-box:.75rem;--size-selector:.25rem;--size-field:.25rem;--border:1px;--depth:0;--noise:0}
[data-theme="ghanti"]{color-scheme:light;--color-base-100:#fffaf0;--color-base-200:#fdf3df;--color-base-300:#e8dcc0;--color-base-content:#1a1512;--color-primary:#dd0426;--color-primary-content:#ffffff;--color-secondary:#1a1512;--color-secondary-content:#fffaf0;--color-accent:#f5c518;--color-accent-content:#1a1512;--color-neutral:#1a1512;--color-neutral-content:#fffaf0;--color-info:#2563eb;--color-info-content:#ffffff;--color-success:#15803d;--color-success-content:#ffffff;--color-warning:#f5c518;--color-warning-content:#1a1512;--color-error:#dd0426;--color-error-content:#ffffff;--radius-selector:1rem;--radius-field:.5rem;--radius-box:.75rem;--size-selector:.25rem;--size-field:.25rem;--border:1px;--depth:0;--noise:0}
html{scroll-behavior:smooth}
body{font-family:"Geist Variable","Inter Variable",Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;font-feature-settings:"cv11","ss01";letter-spacing:-.011em}
code,pre,kbd,samp{font-family:"Geist Mono Variable","JetBrains Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.doc{line-height:1.8;font-size:.975rem;overflow-wrap:break-word;color:color-mix(in srgb,var(--color-base-content) 88%,transparent)}
.doc h1{font-size:2.1rem;font-weight:800;line-height:1.15;margin:.1em 0 .55em;color:var(--color-base-content);letter-spacing:-.02em}
.doc h2{font-size:1.4rem;font-weight:750;margin:1.9em 0 .55em;color:var(--color-base-content);letter-spacing:-.01em;scroll-margin-top:5.5rem}
.doc h3{font-size:1.12rem;font-weight:700;margin:1.5em 0 .45em;color:var(--color-base-content);scroll-margin-top:5.5rem}
.doc p,.doc ul,.doc ol{margin:.75em 0}
.doc ul{list-style:disc;padding-left:1.4em}.doc ol{list-style:decimal;padding-left:1.4em}
.doc li{margin:.35em 0}
.doc a{color:var(--color-base-content);text-decoration:underline;text-decoration-color:var(--color-primary);text-underline-offset:3px}
.doc a:hover{color:var(--color-primary)}
.doc code{background:var(--color-base-200);border:1px solid var(--color-base-300);border-radius:.4rem;padding:.12em .4em;font-size:.86em;color:var(--color-base-content)}
.code-wrap{position:relative;margin:1.1em 0}
.doc pre:not(.mermaid){background:var(--color-base-200);border:1px solid var(--color-base-300);border-radius:.9rem;padding:1.1rem 3rem 1.1rem 1.1rem;overflow-x:auto;font-size:.875rem;line-height:1.65}
.doc pre:not(.mermaid) code{background:none;border:0;padding:0}
.copy-btn{position:absolute;top:.55rem;right:.55rem}
.doc .mermaid{background:var(--color-base-200);border:1px solid var(--color-base-300);border-radius:.9rem;padding:1.1rem;overflow-x:auto;margin:1.1em 0;text-align:center}
.doc blockquote{border-left:3px solid var(--color-primary);padding:.2em 0 .2em 1em;margin:1em 0}
.doc table{margin:1em 0;font-size:.9rem}
.doc th{color:var(--color-base-content)}
.logo-badge{display:inline-flex;align-items:center;justify-content:center;width:2rem;height:2rem;border-radius:.55rem;background:#dd0426;color:#fff;font-weight:800;font-size:1.15rem;flex:none}
#nav-menu a{border-radius:.55rem;padding:.45rem .7rem;font-size:.9rem}
#nav-menu a.menu-active{background:var(--color-base-300);color:var(--color-base-content);font-weight:650}
.toc-link{display:block;padding:.28rem 0;font-size:.875rem;opacity:.65}
.toc-link:hover{opacity:1}
.toc-link.active{opacity:1;font-weight:700;color:var(--color-base-content)}
.toc-h3{padding-left:.9rem}
`;

const JS = `
const root=document.documentElement;
const saved=localStorage.getItem('ghanti-docs-theme');
if(saved)root.dataset.theme=saved;
document.getElementById('theme-toggle').addEventListener('click',()=>{
  const next=root.dataset.theme==='ghanti-dark'?'ghanti':'ghanti-dark';
  root.dataset.theme=next;localStorage.setItem('ghanti-docs-theme',next);
});
document.querySelectorAll('.doc pre:not(.mermaid)').forEach(pre=>{
  const wrap=document.createElement('div');wrap.className='code-wrap';
  pre.parentNode.insertBefore(wrap,pre);wrap.appendChild(pre);
  const btn=document.createElement('button');
  btn.className='btn btn-ghost btn-xs copy-btn';btn.textContent='Copy';
  btn.addEventListener('click',async()=>{
    await navigator.clipboard.writeText(pre.innerText);
    btn.textContent='Copied';setTimeout(()=>btn.textContent='Copy',1400);});
  wrap.appendChild(btn);
});
const tocLinks=[...document.querySelectorAll('.toc-link')];
if(tocLinks.length){
  const byId=Object.fromEntries(tocLinks.map(a=>[a.hash.slice(1),a]));
  const obs=new IntersectionObserver(es=>{es.forEach(e=>{
    if(e.isIntersecting){tocLinks.forEach(a=>a.classList.remove('active'));
      byId[e.target.id]?.classList.add('active')}})},
    {rootMargin:'-80px 0px -70% 0px'});
  document.querySelectorAll('.doc h2[id],.doc h3[id]').forEach(h=>obs.observe(h));
}
const input=document.getElementById('doc-search'),results=document.getElementById('search-results');
let index=null;
async function ensureIndex(){if(!index){index=await(await fetch('/search.json')).json()}return index}
input.addEventListener('input',async()=>{
  const q=input.value.trim().toLowerCase();
  if(q.length<2){results.classList.add('hidden');results.innerHTML='';return}
  const docs=await ensureIndex();
  const hits=docs.filter(d=>(d.title+' '+d.text).toLowerCase().includes(q)).slice(0,7);
  results.innerHTML=hits.map(d=>{
    const i=d.text.toLowerCase().indexOf(q);
    const snip=i>=0?d.text.slice(Math.max(0,i-50),i+80):'';
    return '<li><a href="/'+(d.slug?d.slug+'/':'')+'"><span><b>'+d.title+'</b><br><small class="opacity-60">'+snip.replace(/</g,'&lt;')+'…</small></span></a></li>'}).join('')
    ||'<li class="menu-title">No matches</li>';
  results.classList.remove('hidden');
});
document.addEventListener('click',e=>{if(!e.target.closest('#search-box'))results.classList.add('hidden')});
document.addEventListener('keydown',e=>{
  if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k'){e.preventDefault();input.focus()}});
`;

function tocOf(md) {
  const items = [...md.matchAll(/^(#{2,3})\s+(.+)$/gm)].map(([, hashes, text]) => {
    const clean = text.replace(/[`*]/g, "").trim();
    const id = clean.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
    return `<a class="toc-link${hashes.length === 3 ? " toc-h3" : ""}" href="#${id}">${esc(clean)}</a>`;
  });
  return items.length ? `<p class="text-sm font-semibold mb-2">On This Page</p>${items.join("\n")}` : "";
}

function page({ title, slug, body, nav, toc, prev, next }) {
  const prevNext = `<div class="grid sm:grid-cols-2 gap-3 mt-14">
    ${prev ? `<a class="card bg-base-200 border border-base-300 hover:border-primary transition-colors" href="/${prev.slug ? prev.slug + "/" : ""}"><div class="card-body p-4"><span class="text-xs opacity-60">Previous</span><span class="font-semibold">← ${esc(prev.title)}</span></div></a>` : "<span></span>"}
    ${next ? `<a class="card bg-base-200 border border-base-300 hover:border-primary transition-colors text-right" href="/${next.slug ? next.slug + "/" : ""}"><div class="card-body p-4"><span class="text-xs opacity-60">Next</span><span class="font-semibold">${esc(next.title)} →</span></div></a>` : "<span></span>"}
  </div>`;
  return `<!doctype html>
<html lang="en" data-theme="ghanti-dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(title)} · Ghanti Docs</title>
<meta name="description" content="Ghanti engineering docs: ${esc(title)}">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><rect width='100' height='100' rx='20' fill='%23dd0426'/><text x='50' y='72' font-size='62' text-anchor='middle' fill='white' font-weight='bold'>घ</text></svg>">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="preload" href="https://cdn.jsdelivr.net/npm/@fontsource-variable/geist@5.2.8/files/geist-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link href="https://cdn.jsdelivr.net/npm/@fontsource-variable/geist@5.2.8/index.css" rel="stylesheet">
<link href="https://cdn.jsdelivr.net/npm/@fontsource-variable/geist-mono@5.2.8/index.css" rel="stylesheet">
<link href="https://cdn.jsdelivr.net/npm/daisyui@5" rel="stylesheet" type="text/css">
<script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>
<style>${CSS}</style>
</head>
<body class="bg-base-100 text-base-content antialiased">
<div class="drawer lg:drawer-open">
  <input id="docs-drawer" type="checkbox" class="drawer-toggle">
  <div class="drawer-content flex flex-col min-h-screen min-w-0">
    <div class="navbar bg-base-100/85 backdrop-blur sticky top-0 z-30 border-b border-base-300 px-4 gap-2">
      <div class="navbar-start gap-1 w-auto">
        <label for="docs-drawer" class="btn btn-ghost btn-square drawer-button lg:hidden" aria-label="Open navigation">☰</label>
        <a href="/" class="flex items-center gap-2 font-bold whitespace-nowrap"><span class="logo-badge">घ</span> Ghanti Docs</a>
        <nav class="hidden md:flex items-center gap-1 ml-4 text-sm font-medium">
          <a class="btn btn-ghost btn-sm" href="https://ghanti.pi4labs.xyz">Home</a>
          <a class="btn btn-ghost btn-sm" href="/">Docs</a>
          <a class="btn btn-ghost btn-sm" href="https://github.com/rmdir-sys32/ghanti">GitHub</a>
        </nav>
      </div>
      <div class="navbar-end flex-1 gap-2">
        <div id="search-box" class="relative w-full max-w-xs">
          <input id="doc-search" type="search" placeholder="Search documentation…  ⌘K" class="input input-bordered input-sm w-full bg-base-200" aria-label="Search docs">
          <ul id="search-results" class="menu hidden absolute right-0 top-full mt-2 w-80 max-w-[90vw] bg-base-200 border border-base-300 rounded-box shadow-xl z-40 p-2"></ul>
        </div>
        <button id="theme-toggle" class="btn btn-ghost btn-square btn-sm" aria-label="Toggle light and dark theme" title="Toggle theme">◐</button>
        <a class="btn btn-sm hidden sm:inline-flex" href="https://ghanti.pi4labs.xyz/ui/login.html">Open Ghanti</a>
      </div>
    </div>
    <div class="flex w-full max-w-[1400px] mx-auto flex-1 min-w-0">
      <main class="flex-1 min-w-0 max-w-3xl mx-auto px-5 sm:px-8 py-10">
        <article class="doc">${body}</article>
        ${prevNext}
        <footer class="mt-12 pt-6 border-t border-base-300 text-sm opacity-60">
          Ghanti engineering docs · source in <a class="link" href="https://github.com/rmdir-sys32/ghanti/tree/main/docs/engineering">docs/engineering</a> · edit the markdown, this site rebuilds on push.
        </footer>
      </main>
      <aside class="hidden xl:block w-60 flex-none py-10 pr-6">
        <div class="sticky top-24">${toc}</div>
      </aside>
    </div>
  </div>
  <div class="drawer-side z-40">
    <label for="docs-drawer" aria-label="Close navigation" class="drawer-overlay"></label>
    <aside class="bg-base-100 lg:bg-transparent border-r border-base-300 min-h-full w-72 p-4">
      <div class="lg:sticky lg:top-20 lg:max-h-[calc(100vh-6rem)] lg:overflow-y-auto">
        <ul id="nav-menu" class="menu w-full p-0 gap-0.5">${nav}</ul>
      </div>
    </aside>
  </div>
</div>
<script type="module">
import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs";
mermaid.initialize({ startOnLoad: true, theme: document.documentElement.dataset.theme === "ghanti" ? "neutral" : "dark", fontFamily: "'Geist Variable', Inter, system-ui, sans-serif" });
</script>
<script>${JS}</script>
</body>
</html>`;
}

const docs = await loadDocs();
const pages = docs.map(({ file, md }) => ({
  file, md, slug: slugOf(file),
  title: (md.match(/^#\s+(.+)$/m) || [, file])[1].trim(),
}));

rmSync(dist, { recursive: true, force: true });
mkdirSync(dist, { recursive: true });

for (const [i, p] of pages.entries()) {
  const GROUPS = [["Getting Started", ["", "01-onboarding"]],
    ["Architecture", ["02-hld", "03-lld-backend", "04-call-flow", "05-data-model"]],
    ["Product", ["06-auth-security", "07-frontend", "08-api-mcp-webhook"]],
    ["Engineering", ["09-design-decisions", "10-performance-scaling", "11-testing", "12-deployment-ops", "13-contributing", "14-glossary-faq"]]];
  const bySlug = Object.fromEntries(pages.map((n) => [n.slug, n]));
  const nav = GROUPS.map(([label, slugs]) =>
    `<li class="menu-title mt-4 first:mt-0">${label}</li>` + slugs.filter((sl) => bySlug[sl]).map((sl) => {
      const n = bySlug[sl];
      return `<li data-title="${esc(n.title.toLowerCase())}"><a href="/${n.slug ? n.slug + "/" : ""}"${n.slug === p.slug ? ' class="menu-active"' : ""}>${esc(n.title)}</a></li>`;
    }).join("\n")).join("\n");
  const html = page({ title: p.title, slug: p.slug, body: render(p.md), nav, toc: tocOf(p.md),
    prev: pages[i - 1], next: pages[i + 1] });
  const outDir = p.slug ? join(dist, p.slug) : dist;
  mkdirSync(outDir, { recursive: true });
  writeFileSync(join(outDir, "index.html"), html);
}

writeFileSync(join(dist, "search.json"), JSON.stringify(pages.map((p) => ({
  title: p.title, slug: p.slug,
  text: p.md.replace(/```[\s\S]*?```/g, " ").replace(/[#>*`|\[\]()]/g, " ").replace(/\s+/g, " ").trim(),
}))));

console.log(`built ${pages.length} pages -> dist/`);

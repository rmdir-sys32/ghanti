# Ghanti Docs Site

Static site for the engineering docs, live at
https://ghanti-docs.pi4labs.xyz

- Source of truth stays `../docs/engineering/*.md`. Edit markdown
  there; never edit generated HTML.
- `build.mjs` renders those files to `dist/` (one page per doc,
  sidebar nav, search index, Mermaid diagrams).
- Vercel project `ghanti-docs`, root directory `docs-site/`,
  production branch `main`. Every push to main rebuilds, so docs
  changes go live automatically.
- If `../docs/engineering` is missing from the build checkout, the
  builder falls back to fetching the same files from GitHub main.

Local preview:

```bash
cd docs-site
npm install
npm run build
npx serve dist
```

# Legacy static prototype (restored)

These are the original hand-designed static prototype files, restored byte-for-byte
from commit `85f55aa^` (the state immediately before "feat: establish React
marketplace frontend" replaced them).

| File | Purpose |
| --- | --- |
| `index.html` | Prototype entry point, loads Lucide icons from a CDN |
| `styles.css` | Full design system: colour tokens, topbar, hero, product cards, account pages, chat |
| `app.js` | Hash router and rendered views with in-memory sample data |

Routes: `#home`, `#detail/:id`, `#login`, `#chat`, `#profile`, and
`#profile/{overview,for-sale,sold,purchased,saved,details,security,addresses}`.

Run it standalone:

```bash
cd frontend/legacy-prototype
python3 -m http.server 4173
```

Then open <http://localhost:4173/>.

This directory is a design reference only. It is not part of the Vite build and
makes no API calls; all data is hard-coded sample state.

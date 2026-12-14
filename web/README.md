# Block Scout web

The Next.js front end (App Router, TypeScript, Tailwind, shadcn/ui, lucide-react). It renders one object,
the `ReportView` produced by the Python side, and nothing else.

```bash
npm install
npm run sync:report   # copy ../samples/*.report.json to public/samples and regenerate lib/report.ts
npm run dev           # http://localhost:3000
npm run build && npm run lint
```

- `lib/report.ts` is generated from `../schema/report.schema.json`. Never edit it by hand: change
  `viewmodel.py`, run `python tools/export_report.py`, then `npm run sync:report`.
- `public/samples/*.report.json` is a copy of `../samples/*.report.json`, made by the same command.
- `lib/where.ts` and `public/samples/*.where.json` come the same way from `whereview.py` and
  `python tools/export_where.py`.
- The design system is `../DESIGN.md`. Its tokens are CSS variables in `app/globals.css`, mapped onto the
  Tailwind theme (`bg-paper`, `text-ink-muted`, `rounded-card`, `text-h2`, ...).
- `components/{core,market,plan,where}` is the component library. Every component takes `status` (ready,
  loading, empty, error) and `onRetry`.
- `/design-system` shows every token and every component in every state, filled from the two samples.
  `python ../tools/shoot_design_system.py` screenshots it (with `npm run build && npm run start -- --port 3210`).
- The map is MapLibre GL on OpenFreeMap tiles (free, no token). `scripts/copy-vendor.mjs` copies its worker
  to `public/vendor/` before `dev` and `build`; that folder is not committed.
- The UI computes only in `lib/money.ts` and `lib/rank.ts`, the twins of `../money.py` and `../rank.py`
  (`npm run test:money`, `npm run test:rank`).
- `AGENTS.md` is written by Next.js: this version differs from older ones, so read the guides in
  `node_modules/next/dist/docs/` before writing code.

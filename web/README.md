# Block Scout web

The Next.js front end (App Router, TypeScript, Tailwind, lucide-react). It renders one object,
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
- `components/{core,market,plan,where,customers,week,how,home}` is the component library. Every data
  component takes `status` (ready, loading, empty, error) and `onRetry`.
- The screens are `/`, `/report/[slug]` (Summary) with `/building`, `/competition`, `/customers`, `/plan` and
  `/this-week`, `/where/[concept]` and `/how-it-works`. They read the samples only through `lib/samples.ts`.
  `python ../tools/shoot_screens.py` screenshots every screen at both sizes into `../docs/design/r5/`.
- `/design-system` shows every token and every component in every state, filled from the two samples.
  `python ../tools/shoot_design_system.py` screenshots it (with `npm run build && npm run start -- --port 3210`).
- The map is MapLibre GL on OpenFreeMap tiles (free, no token). `scripts/copy-vendor.mjs` copies its worker
  to `public/vendor/` before `dev` and `build`; that folder is not committed.
- Live runs (R6): `lib/live.ts` talks to the live API (`../api/`) at `NEXT_PUBLIC_API_URL`, set at build time.
  With none set, or with `NEXT_PUBLIC_LIVE=off` (default on), the live buttons say live runs are off and point
  to the samples. `components/live` holds the keys dialog (`KeysDialog`, `LiveStart`), the Beta tag and line
  (`BetaTag`, `BetaLine`), the run's progress and failures (`LiveBuild`, `FriendlyFailure`) and the readers of
  a finished run (`LiveReport`, `LiveWhere`). Keys and finished views live in `sessionStorage` only. The report
  screens are in `components/screens`, shared by `/report/[slug]` (a sample, loaded on the server) and
  `/report/live` (a live report, read in the tab), How it works included; `/where/live` and the two
  `building` routes are the live scan and the runs' progress.
- `../samples/live.costs.json` (copied by `npm run sync:report`) is what a live run uses, for the keys dialog:
  written by `python ../tools/export_report.py` from the search plan and the sample's cost receipt.
- The UI computes only in `lib/money.ts` and `lib/rank.ts`, the twins of `../money.py` and `../rank.py`
  (`npm run test:money`, `npm run test:rank`).
- `AGENTS.md` is written by Next.js: this version differs from older ones, so read the guides in
  `node_modules/next/dist/docs/` before writing code.

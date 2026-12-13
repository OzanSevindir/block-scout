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
- `/design-directions` shows the same six pieces of the sample report in two candidate directions
  (`/design-directions/a` and `/design-directions/b` show one each). Tokens for both are scoped in
  `app/design-directions/directions.css`; the chosen one moves into `app/globals.css`.
- `AGENTS.md` is written by Next.js: this version differs from older ones, so read the guides in
  `node_modules/next/dist/docs/` before writing code.

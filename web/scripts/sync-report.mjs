// Brings the Python side's contracts into the web app. Run: npm run sync:report
//   ../samples/*.report.json        -> public/samples/   (what the report screens render)
//   ../samples/*.where.json         -> public/samples/   (what the "where to open" page renders)
//   ../samples/live.costs.json      -> public/samples/   (what a live run uses, for the keys dialog)
//   ../schema/report.schema.json    -> lib/report.ts     (TypeScript types, generated: never edit by hand)
//   ../schema/where.schema.json     -> lib/where.ts      (the same, for the where view)
// The Python side owns the sources (viewmodel.py and tools/export_report.py; whereview.py and tools/export_where.py).
import { copyFile, mkdir, readdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { compile } from "json-schema-to-typescript";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const repo = path.resolve(web, "..");
const samplesIn = path.join(repo, "samples");
const samplesOut = path.join(web, "public", "samples");

await mkdir(samplesOut, { recursive: true });
const views = (await readdir(samplesIn)).filter((f) => f.endsWith(".report.json") || f.endsWith(".where.json") || f === "live.costs.json").sort();
for (const file of views) {
  await copyFile(path.join(samplesIn, file), path.join(samplesOut, file));
  console.log(`copied samples/${file} -> web/public/samples/${file}`);
}

// pydantic titles every property ("Text", "Title", ...), which would turn each field into its own named
// alias (Text1, Title1, ...). Keep titles on the models only, so the output reads like hand-written types.
function untitleProperties(node) {
  if (Array.isArray(node)) return node.forEach(untitleProperties);
  if (!node || typeof node !== "object") return;
  for (const prop of Object.values(node.properties ?? {})) delete prop.title;
  for (const key of ["items", "additionalProperties", "propertyNames"]) {
    if (node[key] && typeof node[key] === "object") delete node[key].title;
  }
  Object.values(node).forEach(untitleProperties);
}

const contracts = [
  { name: "report", root: "ReportView", owner: "viewmodel.py (ReportView)", exporter: "python tools/export_report.py" },
  { name: "where", root: "WhereView", owner: "whereview.py (WhereView)", exporter: "python tools/export_where.py" },
];
for (const c of contracts) {
  const schema = JSON.parse(await readFile(path.join(repo, "schema", `${c.name}.schema.json`), "utf8"));
  untitleProperties(schema);
  const banner = [
    `// GENERATED from schema/${c.name}.schema.json by web/scripts/sync-report.mjs. Do not edit.`,
    `// The contract is defined in ${c.owner}. Change it there, run`,
    `// \`${c.exporter}\`, then \`npm run sync:report\`.`,
  ].join("\n");
  const types = await compile(schema, c.root, {
    bannerComment: banner,
    additionalProperties: false,
    style: { printWidth: 110 },
  });
  await writeFile(path.join(web, "lib", `${c.name}.ts`), types.replace(/\r\n/g, "\n"), "utf8");
  console.log(`generated web/lib/${c.name}.ts from schema/${c.name}.schema.json (${types.split("\n").length} lines)`);
}

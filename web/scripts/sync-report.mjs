// Brings the report contract into the web app. Run: npm run sync:report
//   ../samples/*.report.json        -> public/samples/   (what the screens render)
//   ../schema/report.schema.json    -> lib/report.ts     (TypeScript types, generated: never edit by hand)
// The Python side owns both sources (viewmodel.py, tools/export_report.py).
import { copyFile, mkdir, readdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { compile } from "json-schema-to-typescript";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const repo = path.resolve(web, "..");
const samplesIn = path.join(repo, "samples");
const samplesOut = path.join(web, "public", "samples");
const schemaPath = path.join(repo, "schema", "report.schema.json");
const typesPath = path.join(web, "lib", "report.ts");

await mkdir(samplesOut, { recursive: true });
const reports = (await readdir(samplesIn)).filter((f) => f.endsWith(".report.json")).sort();
for (const file of reports) {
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

const schema = JSON.parse(await readFile(schemaPath, "utf8"));
untitleProperties(schema);
const banner = [
  "// GENERATED from schema/report.schema.json by web/scripts/sync-report.mjs. Do not edit.",
  "// The contract is defined in viewmodel.py (ReportView). Change it there, run",
  "// `python tools/export_report.py`, then `npm run sync:report`.",
].join("\n");
const types = await compile(schema, "ReportView", {
  bannerComment: banner,
  additionalProperties: false,
  style: { printWidth: 110 },
});
await writeFile(typesPath, types.replace(/\r\n/g, "\n"), "utf8");
console.log(`generated web/lib/report.ts from schema/report.schema.json (${types.split("\n").length} lines)`);

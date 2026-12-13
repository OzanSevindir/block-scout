// Runs web/lib/money.ts on the shared cases and compares with what money.py gives (the "expected" blocks).
//   npm run test:money            check every case, exit 1 on any difference
//   ... check-money.mjs --print   print the TypeScript results as JSON (tests/test_money.py compares them)
// Needs Node 22.6 or later: money.ts is loaded as is, with its types stripped.
import { readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { isDeepStrictEqual } from "node:util";
import { moneyCheck } from "../lib/money.ts";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const casesPath = path.join(web, "..", "tests", "fixtures", "money_cases.json");
const { cases } = JSON.parse(await readFile(casesPath, "utf8"));
const results = cases.map((c) => ({ name: c.name, outputs: moneyCheck(c.inputs) }));

if (process.argv.includes("--print")) {
  console.log(JSON.stringify(results));
} else {
  let bad = 0;
  for (const [i, c] of cases.entries()) {
    // a round trip through JSON, so 5.0 from Python and 5 from here compare as the same number
    const got = JSON.parse(JSON.stringify(results[i].outputs));
    const same = isDeepStrictEqual(got, c.expected);
    if (!same) bad += 1;
    console.log(`${same ? "ok  " : "DIFF"} ${c.name}`);
    if (!same) console.log(JSON.stringify({ expected: c.expected, got }, null, 1));
  }
  console.log(bad ? `${bad} of ${cases.length} cases differ from money.py` : `All ${cases.length} cases match money.py to the cent.`);
  process.exit(bad ? 1 : 0);
}

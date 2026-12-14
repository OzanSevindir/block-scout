// Runs web/lib/rank.ts on the shared cases and compares with what rank.py gives (the "expected" blocks).
//   npm run test:rank             check every case, exit 1 on any difference
//   ... check-rank.mjs --print    print the TypeScript results as JSON (tests/test_rank.py compares them)
// Needs Node 22.6 or later: rank.ts is loaded as is, with its types stripped.
import { readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { isDeepStrictEqual } from "node:util";
import { rank } from "../lib/rank.ts";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const casesPath = path.join(web, "..", "tests", "fixtures", "rank_cases.json");
const { cases } = JSON.parse(await readFile(casesPath, "utf8"));
const results = cases.map((c) => ({ name: c.name, ranked: rank(c.measures, c.weights) }));

if (process.argv.includes("--print")) {
  console.log(JSON.stringify(results));
} else {
  let bad = 0;
  for (const [i, c] of cases.entries()) {
    // a round trip through JSON, so 1.0 from Python and 1 from here compare as the same number
    const got = JSON.parse(JSON.stringify(results[i].ranked));
    const same = isDeepStrictEqual(got, c.expected);
    if (!same) bad += 1;
    console.log(`${same ? "ok  " : "DIFF"} ${c.name}`);
    if (!same) console.log(JSON.stringify({ expected: c.expected, got }, null, 1));
  }
  console.log(bad ? `${bad} of ${cases.length} cases differ from rank.py` : `All ${cases.length} cases match rank.py.`);
  process.exit(bad ? 1 : 0);
}

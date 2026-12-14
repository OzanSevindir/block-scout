// MapLibre GL runs its tile work in a web worker and needs that file at a URL of its own.
// This copies it from node_modules to public/vendor/ before dev and build (public/vendor/ is not committed).
import { copyFile, mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const out = path.join(web, "public", "vendor");
await mkdir(out, { recursive: true });
await copyFile(path.join(web, "node_modules", "maplibre-gl", "dist", "maplibre-gl-worker.mjs"), path.join(out, "maplibre-gl-worker.mjs"));
console.log("copied maplibre-gl-worker.mjs -> public/vendor/");

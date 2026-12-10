import { cpSync, existsSync, rmSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const DESKTOP = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SOURCE = path.resolve(DESKTOP, "../docs");
const OUT = path.join(DESKTOP, "public/docs");
const PAGES = ["README.md", "_sidebar.md", "guides", "sources.md", "drawings.md", "app", "properties", "layers", "orogen", "server"];

if (!existsSync(SOURCE)) {
  console.error(`no ${SOURCE}: the docs are written in the monorepo's docs/, build from a checkout of it`);
  process.exit(1);
}
for (const page of PAGES) {
  rmSync(path.join(OUT, page), { recursive: true, force: true });
  cpSync(path.join(SOURCE, page), path.join(OUT, page), { recursive: true });
}
console.log(`copied ${PAGES.length} docs entries from ${path.relative(DESKTOP, SOURCE)} into ${path.relative(DESKTOP, OUT)}`);

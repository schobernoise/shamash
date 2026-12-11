import { cpSync, existsSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const DESKTOP = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SOURCE = path.resolve(DESKTOP, "../docs");
const OUT = path.join(DESKTOP, "public/docs");
const SKIPPED = new Set([".obsidian", "attachments"]);

if (!existsSync(SOURCE)) {
  console.error(`no ${SOURCE}: the docs are written in the monorepo's docs/, build from a checkout of it`);
  process.exit(1);
}
const entries = readdirSync(SOURCE).filter((entry) => !SKIPPED.has(entry));
for (const entry of [...entries, "README.md", "_sidebar.md"]) rmSync(path.join(OUT, entry), { recursive: true, force: true });
for (const entry of entries) cpSync(path.join(SOURCE, entry), path.join(OUT, entry), { recursive: true });
cpSync(path.join(SOURCE, "index.md"), path.join(OUT, "README.md"));

const pages = (folder) =>
  readdirSync(path.join(SOURCE, folder), { withFileTypes: true })
    .filter((entry) => !SKIPPED.has(entry.name))
    .flatMap((entry) => (entry.isDirectory() ? pages(path.join(folder, entry.name)) : entry.name.endsWith(".md") ? [path.join(folder, entry.name)] : []));
const sidebar = entries
  .filter((entry) => !entry.endsWith(".md"))
  .map((folder) => [`- ${folder}`, ...pages(folder).map((page) => `  - [${path.basename(page, ".md")}](${page})`)].join("\n"));
writeFileSync(path.join(OUT, "_sidebar.md"), ["- [Home](README.md)", ...sidebar].join("\n") + "\n");
console.log(`copied ${entries.length} docs entries from ${path.relative(DESKTOP, SOURCE)} into ${path.relative(DESKTOP, OUT)}`);

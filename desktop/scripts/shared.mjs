import { cpSync, rmSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const DESKTOP = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const WEB_PUBLIC = path.resolve(DESKTOP, "../server/web/public");
const SHARED = path.join(DESKTOP, "shared");

const copies = [
  ["fonts/3270-Regular.woff", "fonts/3270-Regular.woff"],
  ["fonts/LICENSE-3270.txt", "fonts/LICENSE-3270.txt"],
  ["favicon.png", "favicon.png"],
  ["docs", "docs"],
];

rmSync(SHARED, { recursive: true, force: true });
for (const [from, to] of copies) {
  cpSync(path.join(WEB_PUBLIC, from), path.join(SHARED, to), { recursive: true });
}

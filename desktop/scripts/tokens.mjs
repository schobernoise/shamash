import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const DESKTOP = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const tokens = JSON.parse(readFileSync(path.join(DESKTOP, "design/tokens.json"), "utf-8"));
const OUT = path.join(DESKTOP, "src/styles/generated/tokens.css");
const DOCS_OUT = path.join(DESKTOP, "public/docs/tokens.css");

const themed = [...tokens.color.tokens, ...tokens.shadow.tokens];
const flat = ["spacing", "radius", "timing"].flatMap((family) => tokens[family].tokens);
const declare = (name, value) => `  --${name}: ${value};\n`;
const theme = (id) => themed.map((t) => declare(t.name, t.value[id])).join("");
const families = Object.entries(tokens.type.families).map(([name, value]) => declare(`font-${name}`, value)).join("");

const css =
  `:root,\n:root[data-theme="light"] {\n${theme("light")}${families}${flat.map((t) => declare(t.name, t.value)).join("")}  color-scheme: light;\n}\n\n` +
  `:root[data-theme="dark"] {\n${theme("dark")}  color-scheme: dark;\n}\n`;

const docsCss =
  `:root {\n${theme("light")}${families}${flat.map((t) => declare(t.name, t.value)).join("")}  color-scheme: light;\n}\n\n` +
  `@media (prefers-color-scheme: dark) {\n  :root:not([data-theme="light"]) {\n${theme("dark")}  color-scheme: dark;\n  }\n}\n\n` +
  `:root[data-theme="dark"] {\n${theme("dark")}  color-scheme: dark;\n}\n`;

mkdirSync(path.dirname(OUT), { recursive: true });
writeFileSync(OUT, css);
writeFileSync(DOCS_OUT, docsCss);

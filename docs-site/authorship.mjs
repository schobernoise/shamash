import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { join } from "node:path";

const [output, docs] = process.argv.slice(2);
const BADGE = { true: ["ai", "AI written"], false: ["human", "Human written"] };
const TITLE_END = /(data-quartz-component="ArticleTitle">[^<]*)<\/h1>/;

const aiWritten = (markdown) => {
  const frontmatter = markdown.match(/^---\r?\n([\s\S]*?)\r?\n---/)?.[1] ?? "";
  return frontmatter.match(/^ai-written:[ \t]*(.*?)\s*$/m)?.[1];
};

const pages = Object.values(JSON.parse(readFileSync(join(output, "static/contentIndex.json"), "utf8")));
const counts = { true: 0, false: 0 };
for (const { slug, filePath } of pages) {
  if (!filePath?.endsWith(".md") || !existsSync(join(docs, filePath))) continue;
  const value = aiWritten(readFileSync(join(docs, filePath), "utf8"));
  if (value === undefined || value === "") continue;
  if (!(value in BADGE)) throw new Error(`${filePath}: ai-written is "${value}", not true or false`);
  const html = join(output, `${slug}.html`);
  if (!existsSync(html)) throw new Error(`${filePath}: no ${slug}.html`);
  const page = readFileSync(html, "utf8");
  if (!TITLE_END.test(page)) throw new Error(`${slug}.html: no article title`);
  const [kind, label] = BADGE[value];
  writeFileSync(html, page.replace(TITLE_END, `$1<span class="authorship ${kind}">${label}</span></h1>`));
  counts[value]++;
}
console.log(`authorship badges: ${counts.true} AI written, ${counts.false} human written`);

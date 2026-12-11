const escape = (text: string) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

function inline(text: string): string {
  return escape(text)
    .replace(/\[\[(?:[^\]|]*\|)?([^\]]+)\]\]/g, "$1")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/g, "<em>$1</em>")
    .replace(/(https?:\/\/[^\s|)<]+[^\s|)<.,;:])/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');
}

function table(rows: string[]): string {
  const cells = (row: string) => row.replace(/^\||\|$/g, "").split("|").map((cell) => inline(cell.trim()));
  const [head, , ...body] = rows;
  const tr = (row: string, tag: string) => `<tr>${cells(row).map((c) => `<${tag}>${c}</${tag}>`).join("")}</tr>`;
  return `<table><thead>${tr(head, "th")}</thead><tbody>${body.map((row) => tr(row, "td")).join("")}</tbody></table>`;
}

export function markdown(source: string): string {
  const blocks = source.replace(/\r\n/g, "\n").replace(/^---\n[\s\S]*?\n---\n/, "").split(/\n{2,}/);
  return blocks
    .map((block) => {
      const lines = block.split("\n");
      const heading = /^(#{1,4}) (.*)$/.exec(lines[0]);
      if (block.startsWith("```")) return `<pre><code>${escape(lines.slice(1, -1).join("\n"))}</code></pre>`;
      if (heading && lines.length === 1) return `<h${heading[1].length}>${inline(heading[2])}</h${heading[1].length}>`;
      if (lines.every((line) => line.startsWith("|"))) return table(lines);
      if (lines.every((line) => /^(- |\s)/.test(line))) {
        const items = block.split(/\n(?=- )/).map((item) => `<li>${inline(item.replace(/^- /, "").replace(/\n\s+/g, " "))}</li>`);
        return `<ul>${items.join("")}</ul>`;
      }
      if (heading) return `<h${heading[1].length}>${inline(heading[2])}</h${heading[1].length}>${markdown(lines.slice(1).join("\n"))}`;
      return `<p>${inline(block.replace(/\n/g, " "))}</p>`;
    })
    .join("");
}

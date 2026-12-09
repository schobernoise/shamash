export type GraphicFormat = "png" | "svg" | "jpg";

const SCALE = 2;
const SVG_NS = "http://www.w3.org/2000/svg";
const STYLED = [
  "fill",
  "fill-opacity",
  "fill-rule",
  "stroke",
  "stroke-width",
  "stroke-opacity",
  "stroke-dasharray",
  "stroke-dashoffset",
  "stroke-linecap",
  "stroke-linejoin",
  "paint-order",
  "opacity",
  "visibility",
  "display",
  "font-family",
  "font-size",
  "font-style",
  "font-weight",
  "font-synthesis",
  "letter-spacing",
  "text-anchor",
  "dominant-baseline",
  "text-transform",
  "mix-blend-mode",
  "filter",
  "mask",
  "clip-path",
  "marker-start",
  "marker-mid",
  "marker-end",
  "image-rendering",
];

export function pageColour(): string {
  return getComputedStyle(document.body).getPropertyValue("--ground").trim() || "#ffffff";
}

function inlined(svg: SVGSVGElement): SVGSVGElement {
  const copy = svg.cloneNode(true) as SVGSVGElement;
  const originals = [svg, ...Array.from(svg.querySelectorAll("*"))];
  const copies = [copy, ...Array.from(copy.querySelectorAll("*"))];
  originals.forEach((original, i) => {
    const target = copies[i] as SVGElement;
    const style = getComputedStyle(original);
    target.removeAttribute("class");
    target.setAttribute("style", STYLED.map((name) => `${name}:${style.getPropertyValue(name)}`).join(";"));
  });
  copy.querySelectorAll('[style*="display:none"], [style*="visibility:hidden"]').forEach((hidden) => hidden.remove());
  return copy;
}

async function fontFaces(families: Set<string>): Promise<string> {
  const rules = Array.from(document.styleSheets).flatMap((sheet) => {
    try {
      return Array.from(sheet.cssRules);
    } catch {
      return [];
    }
  });
  const faces = rules.filter((rule): rule is CSSFontFaceRule => rule instanceof CSSFontFaceRule);
  const used = faces.filter((face) => families.has(face.style.getPropertyValue("font-family").replace(/["']/g, "").trim()));
  const embedded = await Promise.all(
    used.map(async (face) => {
      const url = /url\(["']?([^"')]+)["']?\)/.exec(face.style.getPropertyValue("src"))?.[1];
      if (!url) return "";
      const bytes = new Uint8Array(await (await fetch(url)).arrayBuffer());
      let binary = "";
      for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
      const props = ["font-family", "font-style", "font-weight"].map((name) => `${name}:${face.style.getPropertyValue(name)}`).join(";");
      return `@font-face{${props};src:url(data:font/woff2;base64,${btoa(binary)}) format("woff2")}`;
    }),
  );
  return embedded.join("");
}

export async function svgText(svg: SVGSVGElement): Promise<{ text: string; width: number; height: number }> {
  const box = svg.getBoundingClientRect();
  const copy = inlined(svg);
  copy.setAttribute("xmlns", SVG_NS);
  copy.setAttribute("width", String(Math.round(box.width)));
  copy.setAttribute("height", String(Math.round(box.height)));
  const families = new Set(
    Array.from(copy.querySelectorAll("text, tspan, textPath")).map((el) =>
      ((el as SVGElement).style.getPropertyValue("font-family").split(",")[0] ?? "").replace(/["']/g, "").trim(),
    ),
  );
  const style = document.createElementNS(SVG_NS, "style");
  style.textContent = await fontFaces(families);
  copy.insertBefore(style, copy.firstChild);
  return { text: new XMLSerializer().serializeToString(copy), width: box.width, height: box.height };
}

export async function rasterOf(svg: SVGSVGElement, format: "png" | "jpg"): Promise<Blob> {
  const { text, width, height } = await svgText(svg);
  const url = URL.createObjectURL(new Blob([text], { type: "image/svg+xml" }));
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(width * SCALE);
    canvas.height = Math.round(height * SCALE);
    const context = canvas.getContext("2d")!;
    if (format === "jpg") {
      context.fillStyle = pageColour();
      context.fillRect(0, 0, canvas.width, canvas.height);
    }
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    return await canvasBlob(canvas, format);
  } finally {
    URL.revokeObjectURL(url);
  }
}

export function canvasBlob(canvas: HTMLCanvasElement, format: "png" | "jpg"): Promise<Blob> {
  return new Promise((resolve, reject) =>
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("the image could not be encoded"))), format === "png" ? "image/png" : "image/jpeg", 0.92),
  );
}

export function downloadBlob(name: string, blob: Blob): void {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

export async function saveSvg(svg: SVGSVGElement, name: string, format: GraphicFormat): Promise<void> {
  if (format === "svg") return downloadBlob(`${name}.svg`, new Blob([(await svgText(svg)).text], { type: "image/svg+xml" }));
  downloadBlob(`${name}.${format}`, await rasterOf(svg, format));
}

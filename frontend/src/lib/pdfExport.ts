/**
 * Rasterize the hidden datasheet (`DatasheetPrintView`) into a paginated PDF.
 *
 * Each `[data-pdf-section]` block -- the title, the system diagram, one card
 * per entity -- is captured independently with html2canvas and placed on the
 * page in flow, wrapping to a new page when it would not fit, the same idea
 * as flowing text rather than imagery. Rasterizing rather than serializing
 * the SVGs as vector paths sidesteps two real obstacles: every diagram's
 * non-body stroke/fill is a live CSS custom property (`var(--good)`, etc.)
 * that only resolves inside the real DOM, and html2canvas photographs
 * whatever frame is currently painted -- same as a screenshot -- so the
 * `requestAnimationFrame`-driven orbit markers need no special handling.
 *
 * A section taller than a page on its own (nothing today, but a world with a
 * very long composition table might get there) is scaled down to fit one
 * page rather than overflowing it.
 *
 * jsPDF and html2canvas are dynamically imported rather than imported at
 * module scope, the same reason `YamlTab`'s CodeMirror is lazy-split: both
 * are sizable and only the export path ever needs them.
 *
 * `html2canvas-pro`, not `html2canvas`: this app's own CSS uses `color-mix()`
 * for row borders and error/flash states (`global.css`), and stock html2canvas
 * -- unmaintained since 2022 -- hard-fails the whole capture the instant it
 * meets one, with "Attempting to parse an unsupported color function
 * 'color'" (Chrome resolves a computed `color-mix()` through the CSS Color 4
 * `color(...)` syntax, which its parser predates). The `-pro` fork is an
 * API-compatible maintained continuation that added support for exactly
 * this, oklch/lab/lch included. Confirmed live: stock html2canvas silently
 * ate the whole export (caught error surfaced as the command bar's status
 * message, no PDF produced); swapping the import to `html2canvas-pro` fixed
 * it with no other code change.
 */
const MARGIN_PT = 24;

export async function exportDatasheetPdf(
  root: HTMLElement,
  filename: string,
): Promise<void> {
  const sections = root.querySelectorAll<HTMLElement>("[data-pdf-section]");
  if (sections.length === 0) throw new Error("nothing to export");

  const [{ jsPDF }, { default: html2canvas }] = await Promise.all([
    import("jspdf"),
    import("html2canvas-pro"),
  ]);

  const doc = new jsPDF({ unit: "pt", format: "a4" });
  const pageWidth = doc.internal.pageSize.getWidth();
  const pageHeight = doc.internal.pageSize.getHeight();
  const contentWidth = pageWidth - MARGIN_PT * 2;
  const maxContentHeight = pageHeight - MARGIN_PT * 2;

  let cursorY = MARGIN_PT;
  let onPage = false;

  for (const section of sections) {
    const canvas = await html2canvas(section, { scale: 2 });
    let drawWidth = contentWidth;
    let drawHeight = (canvas.height / canvas.width) * drawWidth;

    if (drawHeight > maxContentHeight) {
      const factor = maxContentHeight / drawHeight;
      drawHeight *= factor;
      drawWidth *= factor;
    }

    if (onPage && cursorY + drawHeight > pageHeight - MARGIN_PT) {
      doc.addPage();
      cursorY = MARGIN_PT;
    }
    onPage = true;

    doc.addImage(
      canvas.toDataURL("image/png"),
      "PNG",
      MARGIN_PT + (contentWidth - drawWidth) / 2,
      cursorY,
      drawWidth,
      drawHeight,
    );
    cursorY += drawHeight + 12;
  }

  doc.save(filename);
}

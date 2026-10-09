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

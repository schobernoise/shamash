export type ExportKind = "qgis" | "blender" | "inkscape" | "photoshop" | "png" | "netcdf";

const glyph = (body: string) => `<svg viewBox="0 0 18 18" aria-hidden="true">${body}</svg>`;

export const EXPORT_TABS: { kind: ExportKind; name: string; glyph: string }[] = [
  { kind: "qgis", name: "QGIS project", glyph: glyph('<circle cx="8" cy="8" r="5.5" /><path d="M11.5 11.5l4 4" /><path d="M5.5 8h5M8 5.5v5" />') },
  { kind: "blender", name: "Blender scene", glyph: glyph('<circle cx="10" cy="10" r="5" /><circle cx="10" cy="10" r="1.8" /><path d="M2 6.5h6M4 3.5l5 4" />') },
  { kind: "inkscape", name: "Inkscape SVG", glyph: glyph('<path d="M9 2.5l5 7a5 5 0 11-10 0z" /><path d="M7 11.5c1 1 3 1 4 0" />') },
  { kind: "photoshop", name: "Photoshop PSD", glyph: glyph('<rect x="2.5" y="2.5" width="13" height="13" rx="2" /><path d="M5.5 12.5v-7h2.2a1.8 1.8 0 010 3.6H5.5M13 7.5c-.5-.6-2.5-.8-2.5.4s2.5 1 2.5 2.5-2 1.3-2.8.6" />') },
  { kind: "png", name: "PNG images", glyph: glyph('<rect x="2.5" y="3.5" width="13" height="11" /><path d="M2.5 12l4-4 3 3 2-2 4 4" /><circle cx="12" cy="6.5" r="1" />') },
  { kind: "netcdf", name: "NetCDF", glyph: glyph('<rect x="2.5" y="5.5" width="10" height="10" /><path d="M5.5 5.5v-3h10v10h-3M2.5 9h10M2.5 12.2h10M6 5.5v10M9 5.5v10" />') },
];

export const EXPORT_HELP: Record<ExportKind, (body: string, snapshot: string | null) => string> = {
  qgis: (body, snapshot) => `The QGIS project of ${body} for ${snapshot ?? "a snapshot"}, with every layer it reads, in a folder of its own.`,
  blender: () =>
    "One solar-system scene per star first (orbits, habitable zone, frost line and belts, distances as square roots), then the orbit and observer scenes of the mapped planet, with the images they read.",
  inkscape: (body, snapshot) => `An SVG of ${body} for ${snapshot ?? "a snapshot"} to paint in, with the images its layers link to.`,
  photoshop: (body, snapshot) => `A PSD of ${body} for ${snapshot ?? "a snapshot"} to paint in.`,
  png: (body, snapshot) => `The images of every layer built for ${body} at ${snapshot ?? "a snapshot"}, each with its georeference.`,
  netcdf: (body, snapshot) => `The twelve months of ${body}'s climate at ${snapshot ?? "a snapshot"}: temperature, rain and height, for Panoply, QGIS or Python.`,
};

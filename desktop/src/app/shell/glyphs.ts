const frame = (inner: string, sun?: [number, number, number]) =>
  `<svg class="sh-picto" viewBox="0 0 26 30" aria-hidden="true"><rect class="frame" x="0.6" y="0.6" width="24.8" height="28.8" rx="2"/>${inner}${
    sun ? `<circle class="sun" cx="${sun[0]}" cy="${sun[1]}" r="${sun[2]}"/>` : ""
  }</svg>`;

const tile = (inner: string) => `<svg viewBox="0 0 34 46" aria-hidden="true">${inner}<circle class="sun" cx="25" cy="9" r="3.6"/></svg>`;

export const LOGO = '<svg viewBox="0 0 44 24" width="44" height="24" aria-hidden="true"><path d="M4 10C7 14 10 16 14 15S24 6 30 6S37 10 40 12.5"/><circle cx="28.5" cy="16.5" r="2.6"/></svg>';

export const MODE_GLYPH = {
  sigma: '<svg viewBox="0 0 16 18" aria-hidden="true"><path d="M13 3H3l6 6-6 6h10"/></svg>',
  phi: '<svg viewBox="0 0 16 18" aria-hidden="true"><path d="M5 4.5C2.6 6.4 2.8 11 7 11.4 11.4 11.8 13.6 8.6 13 6 12.4 3.4 9.6 3 8.8 5.2 8 7.4 8 11 8 16.5"/></svg>',
};

export const PICTO: Record<string, string> = {
  neighborhood: frame(
    '<ellipse class="ink" cx="7" cy="21" rx="3.2" ry="1.4"/><ellipse class="ink" cx="17" cy="23" rx="2.4" ry="1"/><ellipse class="ink" cx="10" cy="11" rx="2" ry="0.9"/><path class="ink" d="M7 21 10 11M7 21 17 23M10 11 19 8" stroke-dasharray="1.2 1.6"/>',
    [19, 8, 2.6],
  ),
  galaxy: frame('<path class="ink" d="M13 16c2-1 2-4-1-4s-5 3-4 6 6 5 9 2 3-9-2-11-11 0-11 6"/><path class="ink" d="M13 16c-1 2 1 4 3 3"/>', [13, 16, 1.8]),
  matrix: frame('<path class="ink" d="M5 9h16M5 14h16M5 19h16M5 24h16M10 6v21"/>'),
  system: frame(
    '<ellipse class="ink" cx="13" cy="16" rx="10" ry="5"/><ellipse class="ink" cx="13" cy="16" rx="6" ry="3"/><circle class="solid" cx="21.5" cy="18.4" r="1.2"/>',
    [13, 16, 2],
  ),
};

export const TILE: Record<string, string> = {
  foundation: tile('<circle class="ink" cx="16" cy="28" r="11"/><circle class="ink" cx="16" cy="28" r="6.5"/><circle class="ink" cx="16" cy="28" r="2.6"/>'),
  magnetosphere: tile(
    '<circle class="ink" cx="17" cy="28" r="2.6"/><path class="ink" d="M17 25.4c-9-10-15 0-15 2.6s6 12.6 15-0M17 25.4c9-10 15 0 15 2.6s-6 12.6-15 0M17 25.4c-5-6-9 0-9 2.6s4 8.6 9 0M17 25.4c5-6 9 0 9 2.6s-4 8.6-9 0"/>',
  ),
  atmosphere: tile('<path class="ink" d="M3 22c4-3 8 3 12 0s8 3 16 0M3 29c4-3 8 3 12 0s8 3 16 0M3 36c4-3 8 3 12 0s8 3 16 0"/>'),
  tectonics: tile('<path class="ink" d="M2 24l7 3 4-4 5 6 5-2 4 3 5-1M13 23l-2 19M23 27l2 15M2 36l9-2"/>'),
  seasons: tile('<circle class="ink" cx="17" cy="28" r="10"/><path class="ink" d="M11 17l12 22M7 28h20"/>'),
  "plant-colour": tile('<path class="ink" d="M17 40c-9-5-10-17 0-24 10 7 9 19 0 24zM17 40V19"/><path class="ink" d="M4 14l3 3M4 20h4"/>'),
  tides: tile('<ellipse class="ink" cx="14" cy="28" rx="10" ry="7"/><circle class="ink" cx="14" cy="28" r="5"/><circle class="ink" cx="30" cy="28" r="2"/>'),
  spectrum: tile('<path class="ink" d="M3 40c5 0 7-26 12-26s9 22 16 24M3 42h28"/>'),
  biosphere: tile('<path class="ink" d="M17 40c-9-5-10-17 0-24 10 7 9 19 0 24zM17 40V19M17 27l-4-3M17 32l5-4"/>'),
};

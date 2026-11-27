const picto = (inner: string, sun?: [number, number, number]) =>
  `<svg class="sh-picto" viewBox="0 0 26 30" aria-hidden="true">${inner}${
    sun ? `<circle class="sun" cx="${sun[0]}" cy="${sun[1]}" r="${sun[2]}"/>` : ""
  }</svg>`;

const tile = (inner: string) => `<svg viewBox="0 0 34 46" aria-hidden="true">${inner}<circle class="sun" cx="25" cy="9" r="3.6"/></svg>`;

export const LOGO = '<svg viewBox="0 0 44 24" width="44" height="24" aria-hidden="true"><path d="M4 10C7 14 10 16 14 15S24 6 30 6S37 10 40 12.5"/><circle cx="28.5" cy="16.5" r="2.6"/></svg>';

export const MODE_GLYPH = {
  sigma: '<svg viewBox="20 -400 1200 1440" aria-hidden="true"><path style="fill: currentColor; stroke: none" d="M 63,-360 L 1081,-360 L 1108,-19 L 1070,-19 C 1065,-86 1054,-138 1036,-173 C 1018,-209 993,-235 962,-251 C 930,-267 880,-275 812,-275 L 349,-275 L 762,256 L 292,811 L 807,811 C 901,811 972,796 1022,766 C 1071,736 1108,673 1133,578 L 1171,587 L 1113,998 L 63,998 L 63,961 L 585,345 L 63,-324 L 63,-360 z"/></svg>',
  phi: '<svg viewBox="1690 20 1200 1440" aria-hidden="true"><path style="fill: currentColor; stroke: none" d="M 2171,53 L 2171,89 C 2024,128 1950,267 1950,508 C 1950,769 2042,922 2225,968 L 2225,387 C 2225,302 2231,240 2241,201 C 2252,162 2275,128 2312,98 C 2348,68 2392,53 2444,53 C 2534,53 2617,96 2694,181 C 2771,265 2810,376 2810,512 C 2810,639 2770,753 2691,853 C 2612,953 2493,1011 2333,1025 L 2333,1436 L 2225,1436 L 2225,1025 C 2086,1013 1975,961 1891,869 C 1808,777 1766,658 1766,511 C 1766,379 1804,271 1880,187 C 1956,103 2053,59 2171,53 L 2171,53 z M 2333,968 C 2544,937 2649,801 2649,561 C 2649,450 2626,357 2581,282 C 2536,207 2483,170 2422,170 C 2400,170 2382,177 2367,193 C 2352,209 2343,227 2339,249 C 2335,270 2333,312 2333,375 L 2333,968 z"/></svg>',
  log: '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M3 3h12a1.5 1.5 0 0 1 1.5 1.5v9A1.5 1.5 0 0 1 15 15H3a1.5 1.5 0 0 1-1.5-1.5v-9A1.5 1.5 0 0 1 3 3zM4.5 7l2.5 2-2.5 2M9 11.5h4.5"/></svg>',
  docs: '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M9 4.5C7.5 3.4 5 3 2.5 3.4v10.2c2.5-.4 5 0 6.5 1.1 1.5-1.1 4-1.5 6.5-1.1V3.4C13 3 10.5 3.4 9 4.5zM9 4.5v10.2"/></svg>',
};

export const PICTO: Record<string, string> = {
  neighborhood: picto(
    '<ellipse class="ink" cx="7" cy="21" rx="3.2" ry="1.4"/><ellipse class="ink" cx="17" cy="23" rx="2.4" ry="1"/><ellipse class="ink" cx="10" cy="11" rx="2" ry="0.9"/><path class="ink" d="M7 21 10 11M7 21 17 23M10 11 19 8" stroke-dasharray="1.2 1.6"/>',
    [19, 8, 2.6],
  ),
  galaxy: picto('<path class="ink" d="M13 16c2-1 2-4-1-4s-5 3-4 6 6 5 9 2 3-9-2-11-11 0-11 6"/><path class="ink" d="M13 16c-1 2 1 4 3 3"/>', [13, 16, 1.8]),
  matrix: picto('<path class="ink" d="M5 9h16M5 14h16M5 19h16M5 24h16M10 6v21"/>'),
  system: picto(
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

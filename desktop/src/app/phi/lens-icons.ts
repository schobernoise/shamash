const svg = (body: string) => `<svg viewBox="0 0 18 18" aria-hidden="true">${body}</svg>`;

export const LENS_ICONS: Record<string, string> = {
  dem: svg('<path d="M1.5 14.5L6.5 6l3 5 2-3 4.5 6.5z" />'),
  continents: svg('<path d="M3 10c0-3 2-5.5 5-5.5 2 0 2.5 1.5 4.5 1.5s3 1.5 3 3.5-2 4-4.5 4-3-1-5-1S3 12 3 10z" />'),
  areas: svg('<rect x="2.5" y="3.5" width="13" height="11" stroke-dasharray="2.5 2" />'),
  plates: svg('<path d="M1.5 4.5L8 3.5l2 6-8.5 1zM8 3.5l8.5 1.5-1 7.5-5.5-3M1.5 10.5l8.5-1 5.5 3-3 2.5H3z" />'),
  "plate-continents": svg('<path d="M1.5 4.5L8 3.5l2 6-8.5 1zM8 3.5l8.5 1.5-1 7.5-5.5-3" /><path d="M4 7.5c0-1 1-1.5 2-1.5s1.5 1 1.5 2-1 1.5-2 1.5S4 8.5 4 7.5z" class="fill" />'),
  flow: svg('<path d="M2 6c3-2 6 2 9 0M2 12c3-2 6 2 9 0M11 4.5L13.5 6 11 7.5M11 10.5l2.5 1.5-2.5 1.5" />'),
  koppen: svg('<rect x="2.5" y="2.5" width="6" height="6" /><rect x="9.5" y="2.5" width="6" height="6" class="fill" /><rect x="2.5" y="9.5" width="6" height="6" class="fill" /><rect x="9.5" y="9.5" width="6" height="6" />'),
  temperature: svg('<path d="M7.5 3.5a1.5 1.5 0 013 0v7a3 3 0 11-3 0z" /><circle cx="9" cy="13" r="1.2" class="fill" />'),
  precipitation: svg('<path d="M9 2.5c2.5 3.5 4.5 6 4.5 8.5a4.5 4.5 0 01-9 0c0-2.5 2-5 4.5-8.5z" />'),
  currents: svg('<path d="M1.5 7c2-2 4 2 6 0s4-2 6 0M1.5 12c2-2 4 2 6 0s4-2 6 0M14 5.5L16 7l-2 1.5M14 10.5l2 1.5-2 1.5" />'),
  "winds-summer": svg('<path d="M2 7h8a2 2 0 10-2-2M2 11h11a2 2 0 11-2 2" /><circle cx="15" cy="4" r="1.8" />'),
  "winds-winter": svg('<path d="M2 7h8a2 2 0 10-2-2M2 11h11a2 2 0 11-2 2" /><path d="M15 2v4M13.3 3l3.4 2M13.3 5l3.4-2" />'),
  rivers: svg('<path d="M3 2.5c1 3 4 4 4 7s3 4 8 6M7 9.5c2-1 4-3 6-6.5M5 13c1-.5 2-.5 2.5 0" />'),
  lakes: svg('<ellipse cx="9" cy="9" rx="7" ry="5" /><path d="M5.5 9c1-1 2 1 3.5 0s2.5-1 3.5 0" />'),
  ergs: svg('<path d="M1.5 13c2-4 4-4 6 0 2-5 5-5 9 0" /><path d="M1.5 15.5h15" />'),
  crests: svg('<path d="M1.5 12l3-5 3 5 3-5 3 5 3-5" />'),
  roads: svg('<path d="M6 16L8 2M12 16L10 2M9 4v2M9 8.5v2M9 13v2" />'),
  cities: svg('<rect x="2.5" y="8" width="4" height="7" /><rect x="7" y="4" width="4.5" height="11" /><rect x="12" y="9.5" width="3.5" height="5.5" />'),
  suitability: svg('<circle cx="9" cy="9" r="6.5" /><circle cx="9" cy="9" r="3.5" /><circle cx="9" cy="9" r="1" class="fill" />'),
  "fixed-cities": svg('<path d="M9 16s5-4.5 5-9a5 5 0 00-10 0c0 4.5 5 9 5 9z" /><rect x="7.3" y="5.3" width="3.4" height="3.4" class="fill" />'),
  texture: svg('<rect x="2.5" y="2.5" width="13" height="13" /><path d="M2.5 8.5l6-6M2.5 14.5l12-12M8.5 15.5l7-7" />'),
};

LENS_ICONS["erosion-change"] = svg('<path d="M1.5 15L6.5 7.5l3 4.5 2-2.5 5 5.5z" /><path d="M13 1.5v5.5M10.8 4.8L13 7l2.2-2.2" />');
LENS_ICONS["seafloor-age"] = svg('<path d="M1.5 5.5c3.5 0 6 1.5 6 5v5M16.5 5.5c-3.5 0-6 1.5-6 5v5M1.5 9.5c2 0 2.8 1 2.8 3v3M16.5 9.5c-2 0-2.8 1-2.8 3v3" />');
LENS_ICONS["crust-thickness"] = svg('<path d="M1.5 6.5h3.5l4-4 4 4h3.5M1.5 11h3.5l4 4.5 4-4.5h3.5M9 5.5v7M7.5 7L9 5.5 10.5 7M7.5 11L9 12.5l1.5-1.5" />');
LENS_ICONS["sea-ice"] = svg('<path d="M3.5 8.5l3-5 5-1 3.5 4-2 3.5-5 1zM6.5 3.5l2 3.5 6.5-.5M8.5 7L8 11M1.5 15c2-2 3.5 0 5 0s3-2 5 0 3 0 5 0" />');
LENS_ICONS["warmest-month"] = svg('<path d="M3.5 3.5a1.5 1.5 0 013 0v7a3 3 0 11-3 0zM5 6v6" /><circle cx="13" cy="6.5" r="2" /><path d="M13 2v1.3M13 9.7V11M8.5 6.5h1.3M16.2 6.5h1.3" />');
LENS_ICONS["coldest-month"] = svg('<path d="M3.5 3.5a1.5 1.5 0 013 0v7a3 3 0 11-3 0zM5 11v1M13 2.5v8M9.5 4.5l7 4M9.5 8.5l7-4" />');
LENS_ICONS["runoff"] = svg('<path d="M5 2c1.5 2 2.3 3 2.3 4.2a2.3 2.3 0 01-4.6 0C2.7 5 3.5 4 5 2zM1.5 11c5 0 7 4.5 15 4.5M10 7.5c1.5 2 3.5 3 6.5 3.5M14.5 9.3l2 1.7-2.3 1.2" />');
LENS_ICONS["terrain-dem"] = svg('<path d="M1.5 14.5L6.5 6l3 5 2-3 4.5 6.5z" stroke-dasharray="2 1.5" />');

export const LENS_HELP: Record<string, string> = {
  dem: "height · the elevation, eroded when erosion is on",
  "terrain-dem": "height before erosion · the terrain as built, without the rivers' and glaciers' carving",
  "erosion-change": "erosion change · how much height the rivers and glaciers took away or laid down",
  continents: "continents · the land: the latest snapshot's, or the ones you drew",
  areas: "areas · regions you drew, to build a layer inside one only",
  plates: "plates · the tectonic plates and their boundaries",
  "plate-continents": "plate continents · the continental crust each plate carries",
  "seafloor-age": "seafloor age · how long ago the ocean floor formed at a ridge",
  "crust-thickness": "crust thickness · how thick the continents are, thickest under mountains",
  flow: "flow · the mantle's convection, the current that drives the plates",
  koppen: "Köppen · climate zones, from rainforest to ice cap",
  temperature: "temperature · the yearly mean at the surface",
  "warmest-month": "warmest month · the mean temperature of the warmest month",
  "coldest-month": "coldest month · the mean temperature of the coldest month",
  precipitation: "precipitation · rain and snow over a year",
  "sea-ice": "sea ice · how many months a year the sea is frozen",
  currents: "currents · the ocean's surface currents",
  "winds-summer": "winds in summer · the prevailing winds in the northern summer",
  "winds-winter": "winds in winter · the prevailing winds in the northern winter",
  rivers: "rivers · where the water runs to the sea or a lake",
  lakes: "lakes · water held in basins",
  runoff: "runoff · the rain and snow that flows off the land over a year",
  ergs: "ergs · sand seas: wide fields of wind-blown sand in the hot and cold deserts (Köppen BWh, BWk)",
  crests: "crests · the ridgelines of the dunes in each erg, laid across the prevailing winds",
  roads: "roads · the cheapest routes between the cities, overland, along rivers and by sea",
  cities: "cities · placed on the best ground and sized by rank, the largest first",
  suitability: "suitability · how well the ground suits settling: fertile, flat, near water, not too high",
  "fixed-cities": "fixed cities · cities you placed yourself; the rest are placed around them",
  texture: "texture · a painted look of the surface from climate, height and noise",
};

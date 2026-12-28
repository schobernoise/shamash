import type { Row } from "./rows";

type Groups = [string, string[]][];

export const HEADER_FIELDS = ["name", "description", "position"];

const HABITABILITY = ["habitability", "habitability_factors", "habitability_limiting_factor", "habitable_zone_orbit"];

export const INPUT_GROUPS: Record<string, Groups> = {
  Star: [
    ["Body", ["mass", "current_age"]],
    ["Wind", ["mass_loss_rate", "wind_velocity"]],
    ["Galaxy", ["parent_galaxy", "galactic_radius", "galactic_azimuth", "galactic_height"]],
    ["Relations", ["planets", "orbits"]],
  ],
  Planet: [
    ["Body", ["mass", "density"]],
    ["Surface", ["albedo_bond", "height_observer"]],
    ["Rotation", ["rotation_period", "axial_tilt", "subsolar_longitude"]],
    ["Core", ["core_mass_fraction", "core_density", "core_liquid_fraction"]],
    ["Relations", ["parent_star", "parent_orbit", "moons", "orbits"]],
  ],
  Moon: [
    ["Body", ["mass", "density"]],
    ["Surface", ["albedo_bond", "albedo_gemoetric", "height_observer"]],
    ["Relations", ["parent_planet", "parent_orbit"]],
  ],
  Orbit: [
    ["Shape", ["semi_major_axis", "eccentricity"]],
    ["Orientation", ["inclination", "longitude_of_periapsis", "raan"]],
    ["Relations", ["parent_celestial_object"]],
  ],
  Atmosphere: [
    ["Composition", ["atm_composition"]],
    ["Pressure", ["atmospheric_pressure"]],
    ["Relations", ["parent_moon_or_planet"]],
  ],
  Biosphere: [
    ["Photosynthesis", ["photosynthesis_type"]],
    ["Relations", ["parent_moon_or_planet"]],
  ],
  Magnetosphere: [
    ["Magnetic pole", ["magnetic_pole_offset", "magnetic_pole_longitude"]],
    ["Relations", ["parent_moon_or_planet"]],
  ],
  Tectonics: [
    ["Mantle and crust", ["mantle_viscosity", "radiogenic_abundance", "yield_stress", "continental_fraction"]],
    ["Relations", ["parent_moon_or_planet"]],
  ],
  AsteroidBelt: [["Relations", ["parent_star"]]],
  Asteroid: [
    ["Shape", ["semi_major_axis", "eccentricity"]],
    ["Body", ["radius", "density"]],
    ["Relations", ["parent_asteroid_belt"]],
  ],
  Comet: [
    ["Shape", ["perihelion", "eccentricity", "argument_of_perihelion", "perihelion_time"]],
    ["Body", ["nucleus_radius"]],
    ["Relations", ["parent_star"]],
  ],
  Galaxy: [
    ["Disc", ["mass", "morphology", "spiral_arms", "scale_length"]],
    ["Place", ["x", "y", "z"]],
  ],
};

export const OUTPUT_GROUPS: Record<string, Groups> = {
  Star: [
    ["Light", ["luminosity", "magnitude", "temperature", "star_class", "star_color"]],
    ["Body", ["radius", "density", "core_temperature", "max_age"]],
    ["Zones", ["habitable_zone", "frost_line", "asteroid_belt", "kuiper_belt", "star_supports_earthlike_life"]],
    ["Galaxy", ["galactic_centre_distance", "galactic_year", "local_stellar_surface_density"]],
  ],
  Planet: [
    ["Body", ["radius", "gravity", "surface_gravity", "escape_velocity", "mantle_density"]],
    ["Core and field", ["core_mass", "core_radius", "magnetic_moment", "surface_magnetic_field_equatorial", "surface_magnetic_field_polar"]],
    ["Under the star", ["main_star_apparent_brightness", "main_star_apparent_magnitude", "main_star_apparent_size", "greenhouse_effect", "surface_temperature", "days_per_year", "tropic_latitude", "polar_circle_latitude"]],
    ["Tides", ["main_star_tidal_forces", "max_total_tidal_forces"]],
    ["Habitability", HABITABILITY],
  ],
  Moon: [
    ["Body", ["radius", "escape_velocity", "absolute_magnitude", "brightness"]],
    ["Orbit and tides", ["stable", "inner_moon_zone", "outer_moon_zone", "tidal_range_on_planet", "tidal_force_on_planet", "main_planet_tidal_forces", "main_planet_tidal_period", "main_planet_tidal_range", "tidal_force", "months_per_year"]],
    ["Habitability", HABITABILITY],
  ],
  Orbit: [
    ["Distances", ["perihelion_distance", "aphelion_distance"]],
    ["Motion", ["orbital_period", "v_periapsis", "v_apoapsis", "true_anomaly"]],
    ["Orientation", ["longitude_of_apoapsis"]],
  ],
  Atmosphere: [
    ["Composition", ["full_composition", "nitrogen", "atm_molar_mass", "specific_gas_constant", "infrared_optical_depth"]],
    ["Conditions", ["temperature", "atmospheric_density", "scale_height", "sound_speed"]],
    ["Sky", ["sky_color"]],
  ],
  Biosphere: [
    ["Light", ["photon_availability", "photon_flux_peak"]],
    ["Pigment", ["pigment_absorption_peak", "red_edge_wavelength", "plant_color"]],
  ],
  Magnetosphere: [
    ["Boundaries", ["magnetopause_standoff", "bow_shock_distance", "magnetosheath_thickness", "magnetotail_length", "shielded"]],
    ["Poles and aurora", ["north_magnetic_pole", "south_magnetic_pole", "auroral_oval"]],
    ["Wind", ["stellar_wind_density", "stellar_wind_pressure"]],
  ],
  Tectonics: [
    ["Mantle", ["mantle_depth", "mantle_temperature_contrast", "rayleigh_number", "radiogenic_heating"]],
    ["Surface", ["plate_speed", "surface_heat_flux", "convection_degree", "tectonic_regime"]],
  ],
  Galaxy: [["Neighborhood", ["distance_from_home", "solar_systems"]]],
  AsteroidBelt: [["Distances", ["inner_edge", "outer_edge"]]],
  Asteroid: [
    ["Distances", ["perihelion_distance", "aphelion_distance", "in_belt"]],
    ["Motion", ["orbital_period"]],
    ["Body", ["mass"]],
  ],
  Comet: [
    ["Distances", ["semi_major_axis", "aphelion_distance"]],
    ["Motion", ["orbital_period"]],
  ],
};

export interface Card {
  title: string;
  rows: Row[];
}

export function cardsOf(rows: Row[], groups: Groups = []): Card[] {
  const placed = new Set(groups.flatMap(([, names]) => names));
  const cards = groups
    .map(([title, names]) => ({ title, rows: names.flatMap((name) => rows.filter((row) => row.name === name)) }))
    .filter((card) => card.rows.length);
  const other = rows.filter((row) => !placed.has(row.name));
  return other.length ? [...cards, { title: "Other", rows: other }] : cards;
}

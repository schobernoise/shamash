import marimo

__generated_with = "0.23.14"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import math
    import warnings
    import json
    import os
    import numpy as np
    from datetime import date

    from astropy import units as u
    from astropy.constants import G
    from astropy.time import Time
    from astropy.utils.exceptions import ErfaWarning

    from omniastro.bodies import Body
    from omniastro.twobody import Orbit
    from omniastro.atmosphere import AtmosphereComposition, CustomAtmosphere

    import plotly.graph_objects as go

    from scipy.integrate import solve_ivp

    # omniastro's astropy version emits this for dates beyond its bundled
    # leap-second table (irrelevant at orbital-mechanics precision here).
    warnings.filterwarnings("ignore", category=ErfaWarning)

    AU_KM = (1 * u.AU).to(u.km).value
    EARTH_G = 9.80665  # m/s^2, for expressing surface gravity in "g"
    PLANET_PALETTE = [
        "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728",
        "#9467bd", "#8c564b", "#e377c2", "#7f7f7f",
    ]
    return (
        AU_KM,
        AtmosphereComposition,
        Body,
        CustomAtmosphere,
        EARTH_G,
        G,
        Orbit,
        PLANET_PALETTE,
        Time,
        date,
        go,
        json,
        math,
        mo,
        np,
        os,
        solve_ivp,
        u,
    )


@app.cell
def _(mo):
    mo.md("""
    # Orbital Mechanics — Star, Planets, Moons & Atmospheres

    Gravity is modelled with [omniastro](https://github.com/schobernoise/omniastro)
    (a maintained fork of poliastro), plus a numerical N-body integrator for
    planet-planet perturbations and omniastro's custom-atmosphere model for
    per-planet atmospheric structure.

    Edit the tables below directly — add or delete rows for however many
    planets or moons you want, no separate "count" field needed. Everything
    below recomputes live as you type.

    Every edit is auto-saved as a hierarchical JSON file (solar system →
    star/planets → moons); re-opening the notebook loads your manually
    entered values back in and recomputes everything else from scratch.
    """)
    return


@app.cell
def _(mo):
    state_file_path = mo.ui.text(
        value="notebooks/system_state.json",
        label="State File — auto-saved on every edit; also loaded from here on start",
        full_width=True,
    )
    state_file_path
    return (state_file_path,)


@app.cell
def _(json, os, state_file_path):
    # Centralizes save/load: everything downstream reads its initial table
    # rows from here, so a saved file only ever supplies manually entered
    # values — every derived/computed quantity is still recalculated fresh.
    _fallback_star_rows = [
        {"name": "Sol", "description": "", "mass_msol": 1.0, "age_gyr": 4.6},
    ]
    _fallback_planet_rows = [
        {
            "name": "Planet 1",
            "description": "",
            "mass_mearth": 1.0,
            "radius_rearth": 1.0,
            "semi_major_axis_au": 1.0,
            "eccentricity": 0.0167,
            "inclination_deg": 0.0,
            "raan_deg": 0.0,
            "arg_periapsis_deg": 0.0,
            "true_anomaly_deg": 0.0,
            "atm_surface_temp_k": 288.15,
            "atm_surface_pressure_pa": 101325.0,
            "atm_lapse_rate_k_per_km": -6.5,
            "atm_top_km": 100.0,
        },
        {
            "name": "Planet 2",
            "description": "",
            "mass_mearth": 317.8,
            "radius_rearth": 11.2,
            "semi_major_axis_au": 5.2,
            "eccentricity": 0.0489,
            "inclination_deg": 0.0,
            "raan_deg": 0.0,
            "arg_periapsis_deg": 0.0,
            "true_anomaly_deg": 0.0,
            "atm_surface_temp_k": 0.0,
            "atm_surface_pressure_pa": 0.0,
            "atm_lapse_rate_k_per_km": 0.0,
            "atm_top_km": 0.0,
        },
    ]
    _fallback_atmosphere_rows = [
        {"planet": "Planet 1", "species": "N2", "fraction": 0.78084},
        {"planet": "Planet 1", "species": "O2", "fraction": 0.209476},
        {"planet": "Planet 1", "species": "Ar", "fraction": 0.00934},
        {"planet": "Planet 1", "species": "CO2", "fraction": 0.000314},
    ]
    _fallback_moon_rows = [
        {
            "name": "Moon 1",
            "description": "",
            "parent_planet": "Planet 1",
            "mass_mearth": 0.0123,
            "radius_rearth": 0.273,
            "semi_major_axis_parent_radii": 60.3,
            "eccentricity": 0.0549,
            "inclination_deg": 5.1,
            "arg_periapsis_deg": 0.0,
            "true_anomaly_deg": 0.0,
        },
    ]

    if os.path.exists(state_file_path.value):
        with open(state_file_path.value) as _f:
            _saved = json.load(_f)

        default_system_name = _saved.get("metadata", {}).get("name", "System 1")
        default_system_description = _saved.get("metadata", {}).get("description", "")
        default_epoch = _saved.get("properties", {}).get("epoch")

        _star = _saved.get("star")
        if _star:
            _star_phys_in = (
                _star.get("properties", {}).get("physical", {}).get("input", {})
            )
            default_star_rows = [
                {
                    "name": _star.get("metadata", {}).get("name", "Sol"),
                    "description": _star.get("metadata", {}).get("description", ""),
                    "mass_msol": _star_phys_in.get("mass_msol", 1.0),
                    "age_gyr": _star_phys_in.get("age_gyr", 4.6),
                }
            ]
        else:
            default_star_rows = _fallback_star_rows

        default_planet_rows = []
        default_atmosphere_rows = []
        default_moon_rows = []
        for _planet in _saved.get("planets", []):
            _pname = _planet.get("metadata", {}).get("name", "Planet")
            _props = _planet.get("properties", {})
            _orbit_in = _props.get("orbit", {}).get("input", {})
            _phys_in = _props.get("physical", {}).get("input", {})
            _atmo_in = _props.get("atmosphere", {}).get("input", {})
            default_planet_rows.append(
                {
                    "name": _pname,
                    "description": _planet.get("metadata", {}).get("description", ""),
                    "mass_mearth": _phys_in.get("mass_mearth", 1.0),
                    "radius_rearth": _phys_in.get("radius_rearth", 1.0),
                    "semi_major_axis_au": _orbit_in.get("semi_major_axis_au", 1.0),
                    "eccentricity": _orbit_in.get("eccentricity", 0.0),
                    "inclination_deg": _orbit_in.get("inclination_deg", 0.0),
                    "raan_deg": _orbit_in.get("raan_deg", 0.0),
                    "arg_periapsis_deg": _orbit_in.get("arg_periapsis_deg", 0.0),
                    "true_anomaly_deg": _orbit_in.get("true_anomaly_deg", 0.0),
                    "atm_surface_temp_k": _atmo_in.get("surface_temperature_k", 0.0),
                    "atm_surface_pressure_pa": _atmo_in.get("surface_pressure_pa", 0.0),
                    "atm_lapse_rate_k_per_km": _atmo_in.get("lapse_rate_k_per_km", 0.0),
                    "atm_top_km": _atmo_in.get("top_km", 0.0),
                }
            )
            for _species, _fraction in _atmo_in.get("composition", {}).items():
                default_atmosphere_rows.append(
                    {"planet": _pname, "species": _species, "fraction": _fraction}
                )
            for _moon in _planet.get("moons", []):
                _mphys_in = (
                    _moon.get("properties", {}).get("physical", {}).get("input", {})
                )
                _morbit_in = (
                    _moon.get("properties", {}).get("orbit", {}).get("input", {})
                )
                default_moon_rows.append(
                    {
                        "name": _moon.get("metadata", {}).get("name", "Moon"),
                        "description": _moon.get("metadata", {}).get("description", ""),
                        "parent_planet": _pname,
                        "mass_mearth": _mphys_in.get("mass_mearth", 0.0123),
                        "radius_rearth": _mphys_in.get("radius_rearth", 0.273),
                        "semi_major_axis_parent_radii": _morbit_in.get(
                            "semi_major_axis_parent_radii", 60.3
                        ),
                        "eccentricity": _morbit_in.get("eccentricity", 0.0),
                        "inclination_deg": _morbit_in.get("inclination_deg", 0.0),
                        "arg_periapsis_deg": _morbit_in.get("arg_periapsis_deg", 0.0),
                        "true_anomaly_deg": _morbit_in.get("true_anomaly_deg", 0.0),
                    }
                )

        default_planet_rows = default_planet_rows or _fallback_planet_rows
        default_atmosphere_rows = default_atmosphere_rows or _fallback_atmosphere_rows
        default_moon_rows = default_moon_rows or _fallback_moon_rows
    else:
        default_system_name = "System 1"
        default_system_description = ""
        default_epoch = None
        default_star_rows = _fallback_star_rows
        default_planet_rows = _fallback_planet_rows
        default_atmosphere_rows = _fallback_atmosphere_rows
        default_moon_rows = _fallback_moon_rows

    return (
        default_atmosphere_rows,
        default_epoch,
        default_moon_rows,
        default_planet_rows,
        default_star_rows,
        default_system_description,
        default_system_name,
    )


@app.cell
def _(default_system_description, default_system_name, mo):
    system_name_input = mo.ui.text(value=default_system_name, label="System Name")
    system_description_input = mo.ui.text(
        value=default_system_description, label="System Description"
    )
    mo.hstack([system_name_input, system_description_input])
    return system_description_input, system_name_input


@app.cell
def _(math):
    def kelvin_to_rgb(kelvin):
        """Approximate color temperature → RGB."""
        temp = kelvin / 100

        if temp <= 66:
            red = 255
        else:
            red = temp - 60
            red = 329.698727446 * (red**-0.1332047592)

        if temp <= 66:
            green = 99.4708025861 * math.log(temp) - 161.1195681661
        else:
            green = temp - 60
            green = 288.1221695283 * (green**-0.0755148492)

        if temp >= 66:
            blue = 255
        elif temp <= 19:
            blue = 0
        else:
            blue = temp - 10
            blue = 138.5177312231 * math.log(blue) - 305.0447927307

        clamp = lambda x: max(0, min(255, int(x)))
        return clamp(red), clamp(green), clamp(blue)

    return (kelvin_to_rgb,)


@app.cell
def _(default_star_rows, mo):
    star_table = mo.ui.data_editor(
        data=default_star_rows,
        label="Input Matrix — Star (Msol, Gyr)",
    )
    star_table
    return (star_table,)


@app.cell
def _(kelvin_to_rgb, math, mo, star_table):
    # Ported directly from worldsmith.py's main-sequence fits.
    _star_row = (star_table.value or [{}])[0]
    star_mass_msol = _star_row.get("mass_msol", 1.0) or 1.0
    star_age_gyr = _star_row.get("age_gyr", 4.6) or 4.6

    if star_mass_msol < 0.43:
        star_luminosity = 0.23 * star_mass_msol**2.3
    elif star_mass_msol < 2:
        star_luminosity = star_mass_msol**4
    else:
        star_luminosity = 1.4 * star_mass_msol**3.5

    star_radius_rsol = (
        star_mass_msol**0.8 if star_mass_msol < 1 else star_mass_msol**0.57
    )
    star_density_dsol = (star_mass_msol / star_radius_rsol) ** 3
    star_temperature_k = ((star_luminosity / star_radius_rsol**2) ** 0.25) * 5776
    star_max_age_gyr = (star_mass_msol / star_luminosity) * 10

    star_habitable_zone_au = (
        round(math.sqrt(star_luminosity / 1.1), 4),
        round(math.sqrt(star_luminosity / 0.53), 4),
    )

    if 0.5 <= star_mass_msol <= 1.4:
        star_supports_earthlike_life = star_age_gyr >= 3.5
    else:
        star_supports_earthlike_life = False

    _r, _g, _b = kelvin_to_rgb(star_temperature_k)

    mo.md(f"""## Output Matrix — Stellar Structure & Habitability

    | Property | Value |
    |---|---|
    | Luminosity | {star_luminosity:.4f} Lsol |
    | Radius | {star_radius_rsol:.4f} Rsol ({star_radius_rsol * 695700:,.0f} km) |
    | Density | {star_density_dsol:.4f} Dsol |
    | Temperature | {star_temperature_k:.0f} K |
    | Maximum Main-Sequence Age | {star_max_age_gyr:.3f} Gyr |
    | Habitable Zone | {star_habitable_zone_au[0]} – {star_habitable_zone_au[1]} AU |
    | Supports Earth-like Life | {star_supports_earthlike_life} |

    <div style="width:80px;height:80px;background: rgb({_r},{_g},{_b});
    border:1px solid #888;border-radius:50%;"></div>
    """)
    return (
        star_density_dsol,
        star_habitable_zone_au,
        star_luminosity,
        star_max_age_gyr,
        star_radius_rsol,
        star_supports_earthlike_life,
        star_temperature_k,
    )


@app.cell
def _(Body, G, mo, star_radius_rsol, star_table, u):
    # omniastro only needs mu = G*M to treat something as a gravitational
    # attractor, so the star becomes a valid Body from mass alone; the
    # derived radius above gives it a physical size too.
    _star_row = (star_table.value or [{}])[0]
    star_mass = (_star_row.get("mass_msol", 1.0) or 1.0) * u.Msun
    star_k = (G * star_mass).to(u.km**3 / u.s**2)

    star_body = Body(
        parent=None,
        k=star_k,
        name=_star_row.get("name", "Star") or "Star",
        R=star_radius_rsol * u.Rsun,
    )

    mo.md(f"### Standard Gravitational Parameter (μ = GM)\n\n**{star_k:.6e}**")
    return star_body, star_mass


@app.cell
def _(date, default_epoch, mo):
    epoch_input = mo.ui.date(
        value=date.fromisoformat(default_epoch) if default_epoch else date.today(),
        label="Epoch — reference date for all orbital elements & animation t=0",
    )
    epoch_input
    return (epoch_input,)


@app.cell
def _(default_planet_rows, mo):
    planet_table = mo.ui.data_editor(
        data=default_planet_rows,
        label="Input Matrix — Planets (MEarth, REarth, AU, degrees; atm_surface_pressure_pa = 0 disables the atmosphere)",
    )
    planet_table
    return (planet_table,)


@app.cell
def _(Body, G, Orbit, Time, epoch_input, planet_table, star_body, u):
    planet_rows = planet_table.value or []
    planet_names = [_p["name"] for _p in planet_rows]
    planet_masses = [_p["mass_mearth"] * u.Mearth for _p in planet_rows]
    planet_radii = [_p["radius_rearth"] * u.Rearth for _p in planet_rows]

    planet_bodies = [
        Body(parent=star_body, k=(G * _m).to(u.km**3 / u.s**2), name=_name, R=_r)
        for _name, _m, _r in zip(planet_names, planet_masses, planet_radii)
    ]

    system_epoch = Time(epoch_input.value.isoformat())

    planet_orbits = [
        Orbit.from_classical(
            star_body,
            _p["semi_major_axis_au"] * u.AU,
            _p["eccentricity"] * u.one,
            _p["inclination_deg"] * u.deg,
            _p["raan_deg"] * u.deg,
            _p["arg_periapsis_deg"] * u.deg,
            _p["true_anomaly_deg"] * u.deg,
            epoch=system_epoch,
        )
        for _p in planet_rows
    ]
    return (
        planet_bodies,
        planet_masses,
        planet_names,
        planet_orbits,
        planet_radii,
        planet_rows,
        system_epoch,
    )


@app.cell
def _(
    EARTH_G,
    G,
    mo,
    np,
    planet_masses,
    planet_names,
    planet_orbits,
    planet_radii,
    star_body,
    star_mass,
    u,
):
    hill_radii = []
    planet_mechanics = {}
    _rows = []
    for _name, _orbit, _mass, _radius in zip(
        planet_names, planet_orbits, planet_masses, planet_radii
    ):
        _mu = star_body.k
        _period = _orbit.period.to(u.day)
        _r_p = _orbit.r_p.to(u.AU)
        _r_a = _orbit.r_a.to(u.AU)
        _v_p = ((_mu * (2 / _orbit.r_p - 1 / _orbit.a)) ** 0.5).to(u.km / u.s)
        _v_a = ((_mu * (2 / _orbit.r_a - 1 / _orbit.a)) ** 0.5).to(u.km / u.s)
        _speed = np.linalg.norm(_orbit.v)

        _hill_radius = (
            _orbit.a * (1 - _orbit.ecc) * (_mass / (3 * star_mass)) ** (1 / 3)
        ).to(u.AU)
        hill_radii.append(_hill_radius)

        _escape_v = ((2 * G * _mass / _radius) ** 0.5).to(u.km / u.s)
        _surface_g = (G * _mass / _radius**2).to(u.m / u.s**2)
        _surface_g_in_g = (_surface_g / (EARTH_G * u.m / u.s**2)).decompose().value

        planet_mechanics[_name] = {
            "orbit": {
                "period_days": _period.value,
                "periapsis_au": _r_p.value,
                "apoapsis_au": _r_a.value,
                "v_periapsis_km_s": _v_p.value,
                "v_apoapsis_km_s": _v_a.value,
                "current_speed_km_s": _speed.to(u.km / u.s).value,
                "hill_radius_au": _hill_radius.value,
            },
            "physical": {
                "escape_velocity_km_s": _escape_v.value,
                "surface_gravity_g": _surface_g_in_g,
            },
        }

        _rows.append(
            f"| {_name} | {_period:.2f} | {_r_p:.4f} | {_r_a:.4f} | "
            f"{_v_p:.2f} | {_v_a:.2f} | {_speed:.2f} | {_hill_radius:.5f} | "
            f"{_escape_v:.2f} | {_surface_g_in_g:.2f} g |"
        )

    mo.md(f"""## Output Matrix — Planetary Orbits & Mechanics

    | Planet | Period | Periapsis | Apoapsis | v(peri) | v(apo) | Current Speed | Hill Radius | Escape v | Surface g |
    |---|---|---|---|---|---|---|---|---|---|
    {chr(10).join(_rows)}
    """)
    return hill_radii, planet_mechanics


@app.cell
def _(
    mo,
    planet_names,
    planet_orbits,
    star_habitable_zone_au,
    star_supports_earthlike_life,
    u,
):
    _hz_lo, _hz_hi = star_habitable_zone_au
    planet_habitability = {}
    _rows = []
    for _name, _orbit in zip(planet_names, planet_orbits):
        _r_p_au = _orbit.r_p.to(u.AU).value
        _r_a_au = _orbit.r_a.to(u.AU).value
        if _r_a_au < _hz_lo or _r_p_au > _hz_hi:
            _status = "Outside habitable zone"
        elif _r_p_au >= _hz_lo and _r_a_au <= _hz_hi:
            _status = "Fully within habitable zone"
        else:
            _status = "Crosses habitable zone boundary"
        planet_habitability[_name] = {"status": _status}
        _rows.append(f"| {_name} | {_r_p_au:.4f} – {_r_a_au:.4f} AU | {_status} |")

    mo.md(f"""## Output Matrix — Habitability

    Star supports Earth-like life: **{star_supports_earthlike_life}** ·
    Habitable zone: **{_hz_lo} – {_hz_hi} AU**

    | Planet | Orbital Range | Status |
    |---|---|---|
    {chr(10).join(_rows)}
    """)
    return (planet_habitability,)


@app.cell
def _(default_atmosphere_rows, mo):
    atmosphere_composition_table = mo.ui.data_editor(
        data=default_atmosphere_rows,
        label=(
            "Input Matrix — Atmosphere Composition (mole fractions per "
            "planet; must sum to ~1 per planet name)"
        ),
    )
    atmosphere_composition_table
    return (atmosphere_composition_table,)


@app.cell
def _(mo):
    atmosphere_probe_altitude_km = mo.ui.number(
        start=0.0, stop=500.0, step=0.5, value=11.0,
        label="Probe Altitude | km (clamped to each planet's modelled top)",
    )
    atmosphere_probe_altitude_km
    return (atmosphere_probe_altitude_km,)


@app.cell
def _(
    AtmosphereComposition,
    CustomAtmosphere,
    atmosphere_composition_table,
    atmosphere_probe_altitude_km,
    mo,
    planet_bodies,
    planet_names,
    planet_rows,
    u,
):
    def _row(cells):
        return "| " + " | ".join(str(c) for c in cells) + " |"

    atmosphere_models = {}
    planet_atmosphere_computed = {}
    _rows = []
    _composition_rows = atmosphere_composition_table.value or []

    for _name, _body, _prow in zip(planet_names, planet_bodies, planet_rows):
        _pressure = _prow.get("atm_surface_pressure_pa", 0.0) or 0.0
        if _pressure <= 0:
            _rows.append(_row([_name, "no atmosphere configured", "", "", "", "", "", "", ""]))
            continue

        _fractions = {
            _c["species"]: _c["fraction"]
            for _c in _composition_rows
            if _c.get("planet") == _name
        }
        if not _fractions:
            _rows.append(_row([_name, "no composition rows for this planet", "", "", "", "", "", "", ""]))
            continue

        try:
            _composition = AtmosphereComposition(_fractions)
            _top_km = max(_prow.get("atm_top_km", 0.0) or 0.0, 0.001)
            _atmo = CustomAtmosphere(
                composition=_composition,
                layers=[
                    (0 * u.km, _prow["atm_lapse_rate_k_per_km"] * u.K / u.km),
                    (_top_km * u.km, 0 * u.K / u.km),
                ],
                surface_temperature=_prow["atm_surface_temp_k"] * u.K,
                surface_pressure=_pressure * u.Pa,
                attractor=_body,
            )
        except ValueError as _err:
            _rows.append(_row([_name, f"invalid: {_err}", "", "", "", "", "", "", ""]))
            continue

        atmosphere_models[_name] = _atmo

        _probe = min(atmosphere_probe_altitude_km.value, _top_km) * u.km
        _surface_rho = _atmo.density(0 * u.km)
        _T, _p, _rho = _atmo.properties(_probe)
        _cs = _atmo.sound_speed(_probe)

        _molar_mass = _composition.mean_molecular_weight.to(u.g / u.mol)
        _r_specific = _composition.specific_gas_constant

        planet_atmosphere_computed[_name] = {
            "molar_mass_g_per_mol": _molar_mass.value,
            "specific_gas_constant_j_per_kg_k": _r_specific.to(
                u.J / (u.kg * u.K)
            ).value,
            "surface_density_kg_per_m3": _surface_rho.to(u.kg / u.m**3).value,
            "probe_altitude_km": _probe.to(u.km).value,
            "probe_temperature_k": _T.to(u.K).value,
            "probe_pressure_pa": _p.to(u.Pa).value,
            "probe_density_kg_per_m3": _rho.to(u.kg / u.m**3).value,
            "sound_speed_m_per_s": _cs.to(u.m / u.s).value,
        }

        _rows.append(
            _row([
                _name,
                f"{_molar_mass:.2f}",
                f"{_r_specific:.1f}",
                f"{_surface_rho:.4f}",
                f"{_probe.to(u.km):.2f}",
                f"{_T:.1f}",
                f"{_p:.0f}",
                f"{_rho:.4f}",
                f"{_cs:.1f}",
            ])
        )

    mo.md(f"""## Output Matrix — Atmosphere
    | Planet | Molar Mass | R_specific | Surface ρ | Probe Alt | T(probe) | p(probe) | ρ(probe) | Sound Speed |
    |---|---|---|---|---|---|---|---|---|
    {chr(10).join(_rows)}
    """)
    return atmosphere_models, planet_atmosphere_computed


@app.cell
def _(default_moon_rows, mo):
    moon_table = mo.ui.data_editor(
        data=default_moon_rows,
        label=(
            "Input Matrix — Moons (parent_planet must match a name in the "
            "Planets table above; inclination is relative to the parent's "
            "orbital plane)"
        ),
    )
    moon_table
    return (moon_table,)


@app.cell
def _(
    Body,
    G,
    Orbit,
    hill_radii,
    mo,
    moon_table,
    planet_bodies,
    planet_names,
    planet_radii,
    system_epoch,
    u,
):
    def _row(cells):
        return "| " + " | ".join(str(c) for c in cells) + " |"

    moon_names = []
    moon_orbits = []
    moon_parent_indices = []
    moon_mechanics = {}
    _rows = []

    for _m in (moon_table.value or []):
        if _m.get("parent_planet") not in planet_names:
            _rows.append(
                _row([_m.get("name", "?"), f"unknown parent {_m.get('parent_planet')!r}", "", "", "", "", ""])
            )
            continue

        _parent_idx = planet_names.index(_m["parent_planet"])
        _parent_body = planet_bodies[_parent_idx]
        _parent_radius = planet_radii[_parent_idx]

        _moon_mass = _m["mass_mearth"] * u.Mearth
        _moon_body = Body(
            parent=_parent_body,
            k=(G * _moon_mass).to(u.km**3 / u.s**2),
            name=_m["name"],
            R=_m["radius_rearth"] * u.Rearth,
        )
        _moon_a = (_m["semi_major_axis_parent_radii"] * _parent_radius).to(u.km)

        _moon_orbit = Orbit.from_classical(
            _parent_body,
            _moon_a,
            _m["eccentricity"] * u.one,
            _m["inclination_deg"] * u.deg,
            0 * u.deg,
            _m["arg_periapsis_deg"] * u.deg,
            _m["true_anomaly_deg"] * u.deg,
            epoch=system_epoch,
        )

        moon_names.append(_m["name"])
        moon_orbits.append(_moon_orbit)
        moon_parent_indices.append(_parent_idx)

        _r_apo = _moon_orbit.r_a.to(u.km)
        _hill_km = hill_radii[_parent_idx].to(u.km)
        _stable = _r_apo.value < 0.5 * _hill_km.value

        moon_mechanics[_m["name"]] = {
            "orbit": {
                "period_days": _moon_orbit.period.to(u.day).value,
                "periapsis_km": _moon_orbit.r_p.to(u.km).value,
                "apoapsis_km": _r_apo.value,
                "parent_hill_radius_km": _hill_km.value,
                "stable": bool(_stable),
            }
        }

        _rows.append(
            _row([
                _m["name"],
                planet_names[_parent_idx],
                f"{_moon_orbit.period.to(u.day):.3f}",
                f"{_moon_orbit.r_p.to(u.km):.0f}",
                f"{_r_apo:.0f}",
                f"{_hill_km:.0f}",
                "Stable ✅" if _stable else "Unstable ⚠️ (beyond half the Hill radius)",
            ])
        )

    mo.md(f"""## Output Matrix — Moons

    Periapsis/apoapsis are relative to each moon's parent planet, not the star.

    | Moon | Parent | Period | Periapsis | Apoapsis | Parent Hill Radius | Stability |
    |---|---|---|---|---|---|---|
    {chr(10).join(_rows) if _rows else "| _no moons configured_ | | | | | | |"}
    """)
    return moon_mechanics, moon_names, moon_orbits, moon_parent_indices


@app.cell
def _(PLANET_PALETTE, go, mo, planet_names, planet_orbits, star_body, u):
    system_fig = go.Figure()
    system_fig.add_trace(
        go.Scatter(
            x=[0], y=[0], mode="markers",
            marker=dict(size=16, color="gold"), name=star_body.name,
        )
    )

    for _idx, (_name, _orbit) in enumerate(zip(planet_names, planet_orbits)):
        _color = PLANET_PALETTE[_idx % len(PLANET_PALETTE)]
        _path = _orbit.sample(150).xyz.to(u.AU).value.T
        system_fig.add_trace(
            go.Scatter(
                x=_path[:, 0], y=_path[:, 1], mode="lines",
                name=f"{_name} orbit", line=dict(color=_color),
            )
        )
        _cur = _orbit.r.to(u.AU).value
        system_fig.add_trace(
            go.Scatter(
                x=[_cur[0]], y=[_cur[1]], mode="markers",
                marker=dict(size=10, color=_color), name=_name, showlegend=False,
            )
        )

    system_fig.update_layout(
        title="System View — Star & Planets",
        xaxis_title="x (AU)", yaxis_title="y (AU)",
        yaxis=dict(scaleanchor="x"), height=600,
    )

    mo.vstack([mo.md("## System Orbit Plot"), system_fig])
    return


@app.cell
def _(
    PLANET_PALETTE,
    go,
    mo,
    moon_names,
    moon_orbits,
    moon_parent_indices,
    planet_names,
    u,
):
    if not moon_orbits:
        moon_system_display = mo.md("_No moons to visualize._")
    else:
        _figures = []
        for _parent_idx in sorted(set(moon_parent_indices)):
            _fig = go.Figure()
            _fig.add_trace(
                go.Scatter(
                    x=[0], y=[0], mode="markers",
                    marker=dict(size=14, color="royalblue"),
                    name=planet_names[_parent_idx],
                )
            )
            for _m_idx, (_name, _orbit, _p_idx) in enumerate(
                zip(moon_names, moon_orbits, moon_parent_indices)
            ):
                if _p_idx != _parent_idx:
                    continue
                _color = PLANET_PALETTE[_m_idx % len(PLANET_PALETTE)]
                _path = _orbit.sample(100).xyz.to(u.km).value.T
                _fig.add_trace(
                    go.Scatter(
                        x=_path[:, 0], y=_path[:, 1], mode="lines",
                        name=f"{_name} orbit", line=dict(color=_color),
                    )
                )
                _cur = _orbit.r.to(u.km).value
                _fig.add_trace(
                    go.Scatter(
                        x=[_cur[0]], y=[_cur[1]], mode="markers",
                        marker=dict(size=8, color=_color), name=_name, showlegend=False,
                    )
                )
            _fig.update_layout(
                title=f"Moon System — {planet_names[_parent_idx]}",
                xaxis_title="x (km)", yaxis_title="y (km)",
                yaxis=dict(scaleanchor="x"), height=450,
            )
            _figures.append(_fig)
        moon_system_display = mo.vstack([mo.md("## Moon System Plots"), *_figures])

    moon_system_display
    return


@app.cell
def _(mo):
    nbody_span_years = mo.ui.number(
        start=0.1, stop=1000.0, step=0.1, value=50.0,
        label="N-Body Simulation Span | years",
    )
    nbody_span_years
    return (nbody_span_years,)


@app.cell
def _(
    G,
    mo,
    nbody_span_years,
    np,
    planet_masses,
    planet_orbits,
    solve_ivp,
    star_body,
    u,
):
    _n = len(planet_orbits)
    _mu_star = star_body.k.to(u.km**3 / u.s**2).value
    _mus_planet = [(G * _m).to(u.km**3 / u.s**2).value for _m in planet_masses]

    _r0 = np.concatenate([_o.r.to(u.km).value for _o in planet_orbits])
    _v0 = np.concatenate([_o.v.to(u.km / u.s).value for _o in planet_orbits])
    _y0 = np.concatenate([_r0, _v0])

    def _rhs(t, y):
        r = y[: 3 * _n].reshape(_n, 3)
        v = y[3 * _n :].reshape(_n, 3)
        acc = np.zeros_like(r)
        for i in range(_n):
            ri = r[i]
            acc[i] += -_mu_star * ri / np.linalg.norm(ri) ** 3
            for j in range(_n):
                if i == j:
                    continue
                dr = r[j] - r[i]
                acc[i] += _mus_planet[j] * dr / np.linalg.norm(dr) ** 3
        return np.concatenate([v.ravel(), acc.ravel()])

    _span_seconds = (nbody_span_years.value * u.year).to(u.s).value
    _t_eval = np.linspace(0, _span_seconds, 300)

    nbody_solution = solve_ivp(
        _rhs, (0, _span_seconds), _y0, t_eval=_t_eval,
        rtol=1e-10, atol=1e-6, method="DOP853",
    )

    mo.md(f"Integration status: **{nbody_solution.message}**")
    return (nbody_solution,)


@app.cell
def _(
    AU_KM,
    PLANET_PALETTE,
    go,
    mo,
    nbody_solution,
    nbody_span_years,
    np,
    planet_names,
    planet_orbits,
    u,
):
    overlay_fig = go.Figure()
    overlay_fig.add_trace(
        go.Scatter(x=[0], y=[0], mode="markers", marker=dict(size=16, color="gold"), name="Star")
    )

    _span_years = nbody_span_years.value
    _rows = []

    for _i, (_name, _orbit) in enumerate(zip(planet_names, planet_orbits)):
        _color = PLANET_PALETTE[_i % len(PLANET_PALETTE)]

        _kepler_path = _orbit.sample(150).xyz.to(u.AU).value.T
        overlay_fig.add_trace(
            go.Scatter(
                x=_kepler_path[:, 0], y=_kepler_path[:, 1], mode="lines",
                name=f"{_name} — unperturbed Kepler", line=dict(color=_color, dash="dot"),
            )
        )

        _nbody_path_km = nbody_solution.y[3 * _i : 3 * _i + 3, :].T
        overlay_fig.add_trace(
            go.Scatter(
                x=_nbody_path_km[:, 0] / AU_KM, y=_nbody_path_km[:, 1] / AU_KM, mode="lines",
                name=f"{_name} — n-body integrated", line=dict(color=_color),
            )
        )

        _nbody_final = nbody_solution.y[3 * _i : 3 * _i + 3, -1]
        _kepler_final = _orbit.propagate(_span_years * u.year).r.to(u.km).value
        _deviation_km = float(np.linalg.norm(_nbody_final - _kepler_final))
        _rows.append(f"| {_name} | {_deviation_km:.3e} km ({_deviation_km / AU_KM:.5f} AU) |")

    overlay_fig.update_layout(
        title=f"N-Body vs Kepler — divergence after {_span_years:g} years",
        xaxis_title="x (AU)", yaxis_title="y (AU)",
        yaxis=dict(scaleanchor="x"), height=600,
    )

    mo.md(f"""### Positional Deviation from Unperturbed Kepler Orbit (after {_span_years:g} years)

    | Planet | Deviation |
    |---|---|
    {chr(10).join(_rows)}
    """)
    return (overlay_fig,)


@app.cell
def _(overlay_fig):
    overlay_fig
    return


@app.cell
def _(mo):
    get_time_offset, set_time_offset = mo.state(0.0)
    return get_time_offset, set_time_offset


@app.cell
def _(mo):
    animation_refresh = mo.ui.refresh(
        options=["0.1s", "0.25s", "0.5s", "1s", "2s"],
        default_interval="0.5s",
        label="Auto-play tick rate",
    )
    animation_autoplay = mo.ui.switch(value=False, label="Auto-play")
    animation_step_days = mo.ui.number(
        start=0.1, stop=3650.0, step=0.1, value=5.0, label="Days advanced per tick"
    )
    mo.vstack(
        [
            mo.md("## Animation"),
            mo.hstack([animation_refresh, animation_autoplay, animation_step_days]),
        ]
    )
    return animation_autoplay, animation_refresh, animation_step_days


@app.cell
def _(
    animation_autoplay,
    animation_refresh,
    animation_step_days,
    set_time_offset,
):
    animation_refresh  # noqa: B018 - referenced so this cell reruns on every tick
    if animation_autoplay.value:
        set_time_offset(lambda t: t + animation_step_days.value)
    return


@app.cell
def _(get_time_offset, mo, set_time_offset):
    animation_time_slider = mo.ui.slider(
        start=-3650.0, stop=3650.0, step=0.5,
        value=get_time_offset(), on_change=set_time_offset,
        label="Days from Epoch (drag to scrub, or use auto-play above)",
        full_width=True,
    )
    animation_time_slider
    return (animation_time_slider,)


@app.cell
def _(
    PLANET_PALETTE,
    animation_time_slider,
    go,
    mo,
    moon_names,
    moon_orbits,
    moon_parent_indices,
    planet_names,
    planet_orbits,
    u,
):
    _t_offset = animation_time_slider.value * u.day

    anim_fig = go.Figure()
    anim_fig.add_trace(
        go.Scatter(x=[0], y=[0], mode="markers", marker=dict(size=16, color="gold"), name="Star")
    )

    _planet_positions_au = []
    for _idx, (_name, _orbit) in enumerate(zip(planet_names, planet_orbits)):
        _color = PLANET_PALETTE[_idx % len(PLANET_PALETTE)]
        _path = _orbit.sample(150).xyz.to(u.AU).value.T
        anim_fig.add_trace(
            go.Scatter(
                x=_path[:, 0], y=_path[:, 1], mode="lines",
                line=dict(color=_color, width=1), name=f"{_name} orbit",
                showlegend=False, opacity=0.4,
            )
        )

        _propagated = _orbit.propagate(_t_offset)
        _pos_au = _propagated.r.to(u.AU).value
        _planet_positions_au.append(_pos_au)
        anim_fig.add_trace(
            go.Scatter(
                x=[_pos_au[0]], y=[_pos_au[1]], mode="markers+text",
                marker=dict(size=12, color=_color), text=[_name],
                textposition="top center", name=_name,
            )
        )

    for _name, _orbit, _parent_idx in zip(moon_names, moon_orbits, moon_parent_indices):
        _moon_path_rel = _orbit.sample(60).xyz.to(u.AU).value.T
        _moon_path_abs = _moon_path_rel + _planet_positions_au[_parent_idx]
        anim_fig.add_trace(
            go.Scatter(
                x=_moon_path_abs[:, 0], y=_moon_path_abs[:, 1], mode="lines",
                line=dict(color="lightgray", width=0.5), showlegend=False, opacity=0.3,
            )
        )

        _propagated_moon = _orbit.propagate(_t_offset)
        _moon_rel_au = _propagated_moon.r.to(u.AU).value
        _abs_pos = _planet_positions_au[_parent_idx] + _moon_rel_au
        anim_fig.add_trace(
            go.Scatter(
                x=[_abs_pos[0]], y=[_abs_pos[1]], mode="markers",
                marker=dict(size=6, color="lightgray", symbol="circle-open"), name=_name,
            )
        )

    _sign = "+" if animation_time_slider.value >= 0 else ""
    anim_fig.update_layout(
        title=f"System Animation — t = epoch {_sign}{animation_time_slider.value:g} days",
        xaxis_title="x (AU)", yaxis_title="y (AU)",
        yaxis=dict(scaleanchor="x"), height=650,
    )

    mo.vstack([anim_fig])
    return


@app.cell
def _(
    atmosphere_composition_table,
    epoch_input,
    json,
    mo,
    moon_mechanics,
    moon_table,
    os,
    planet_atmosphere_computed,
    planet_habitability,
    planet_mechanics,
    planet_rows,
    star_density_dsol,
    star_habitable_zone_au,
    star_luminosity,
    star_max_age_gyr,
    star_radius_rsol,
    star_supports_earthlike_life,
    star_table,
    star_temperature_k,
    state_file_path,
    system_description_input,
    system_name_input,
):
    _star_row = (star_table.value or [{}])[0]
    _composition_rows = atmosphere_composition_table.value or []
    _moon_rows = moon_table.value or []

    def _composition_dict(planet_name):
        return {
            _c["species"]: _c["fraction"]
            for _c in _composition_rows
            if _c.get("planet") == planet_name
        }

    _planets = []
    for _prow in planet_rows:
        _pname = _prow["name"]
        _p_mech = planet_mechanics.get(_pname, {})

        _moons = [
            {
                "type": "moon",
                "metadata": {
                    "name": _m["name"],
                    "description": _m.get("description", ""),
                },
                "properties": {
                    "orbit": {
                        "input": {
                            "semi_major_axis_parent_radii": _m[
                                "semi_major_axis_parent_radii"
                            ],
                            "eccentricity": _m["eccentricity"],
                            "inclination_deg": _m["inclination_deg"],
                            "arg_periapsis_deg": _m["arg_periapsis_deg"],
                            "true_anomaly_deg": _m["true_anomaly_deg"],
                        },
                        "computed": moon_mechanics.get(_m["name"], {}).get(
                            "orbit", {}
                        ),
                    },
                    "physical": {
                        "input": {
                            "mass_mearth": _m["mass_mearth"],
                            "radius_rearth": _m["radius_rearth"],
                        },
                        "computed": {},
                    },
                },
            }
            for _m in _moon_rows
            if _m.get("parent_planet") == _pname
        ]

        _planets.append(
            {
                "type": "planet",
                "metadata": {
                    "name": _pname,
                    "description": _prow.get("description", ""),
                },
                "properties": {
                    "orbit": {
                        "input": {
                            "semi_major_axis_au": _prow["semi_major_axis_au"],
                            "eccentricity": _prow["eccentricity"],
                            "inclination_deg": _prow["inclination_deg"],
                            "raan_deg": _prow["raan_deg"],
                            "arg_periapsis_deg": _prow["arg_periapsis_deg"],
                            "true_anomaly_deg": _prow["true_anomaly_deg"],
                        },
                        "computed": _p_mech.get("orbit", {}),
                    },
                    "physical": {
                        "input": {
                            "mass_mearth": _prow["mass_mearth"],
                            "radius_rearth": _prow["radius_rearth"],
                        },
                        "computed": _p_mech.get("physical", {}),
                    },
                    "atmosphere": {
                        "input": {
                            "surface_temperature_k": _prow.get(
                                "atm_surface_temp_k", 0.0
                            ),
                            "surface_pressure_pa": _prow.get(
                                "atm_surface_pressure_pa", 0.0
                            ),
                            "lapse_rate_k_per_km": _prow.get(
                                "atm_lapse_rate_k_per_km", 0.0
                            ),
                            "top_km": _prow.get("atm_top_km", 0.0),
                            "composition": _composition_dict(_pname),
                        },
                        "computed": planet_atmosphere_computed.get(_pname, {}),
                    },
                    "habitability": {
                        "input": {},
                        "computed": planet_habitability.get(_pname, {}),
                    },
                },
                "moons": _moons,
            }
        )

    system_state = {
        "type": "solar_system",
        "metadata": {
            "name": system_name_input.value,
            "description": system_description_input.value,
        },
        "properties": {
            "epoch": epoch_input.value.isoformat(),
        },
        "star": {
            "type": "star",
            "metadata": {
                "name": _star_row.get("name", "Star"),
                "description": _star_row.get("description", ""),
            },
            "properties": {
                "physical": {
                    "input": {
                        "mass_msol": _star_row.get("mass_msol", 1.0),
                        "age_gyr": _star_row.get("age_gyr", 4.6),
                    },
                    "computed": {
                        "luminosity_lsol": star_luminosity,
                        "radius_rsol": star_radius_rsol,
                        "density_dsol": star_density_dsol,
                        "temperature_k": star_temperature_k,
                        "max_age_gyr": star_max_age_gyr,
                        "habitable_zone_au": list(star_habitable_zone_au),
                        "supports_earthlike_life": star_supports_earthlike_life,
                    },
                },
            },
        },
        "planets": _planets,
    }

    os.makedirs(os.path.dirname(state_file_path.value) or ".", exist_ok=True)
    with open(state_file_path.value, "w") as _f:
        json.dump(system_state, _f, indent=2)

    mo.md(f"State auto-saved to `{state_file_path.value}`.")
    return


@app.cell
def _(mo):
    mo.md("""
    ## Notes & Assumptions

    - **omniastro** (a maintained fork of the archived poliastro, with an
      added custom-atmosphere model) powers every `Body`/`Orbit` in this
      notebook; the two-body/N-body/Hill-sphere logic is otherwise
      identical to poliastro's.
    - **Input tables** are live-editing spreadsheets (`mo.ui.data_editor`):
      add or delete rows directly instead of setting a separate "count"
      field. Everything downstream recomputes on every edit — there's no
      submit button to click.
    - **Multiple planets**: each is an independent Keplerian orbit around
      the star (patched-conic approximation) unless you look at the
      N-body section, which integrates their mutual gravity numerically.
      The star is held fixed at the origin there — a standard
      simplification since it vastly outweighs the planets.
    - **Moons**: a separate two-body system around their parent planet
      (the star's pull on the moon is ignored), accurate as long as the
      moon stays well inside its parent's Hill sphere — flagged in the
      Moons output matrix. `parent_planet` is matched by name against the
      Planets table, so keep names in sync between the two tables.
    - **Atmospheres**: each planet gets a single well-mixed layer with a
      constant temperature lapse rate from the surface up to
      `atm_top_km`, in the same spirit as the troposphere of the U.S.
      Standard Atmosphere — not a full multi-layer thermosphere model.
      Set `atm_surface_pressure_pa` to 0 to skip a planet entirely.
    - **Animation** re-derives every position from the same Kepler/
      Hill-sphere orbits at a chosen epoch offset; it doesn't re-run the
      N-body integration per frame.
    - **State file**: every edit auto-saves a hierarchical JSON snapshot
      to the path above — a `solar_system` object with a `star` and a
      list of `planets`, each planet with a list of `moons` (child
      collections are named after what they hold, not a generic
      `children` key). Every node has `metadata` (name/description) and
      `properties`; every property category (`physical`, `orbit`,
      `atmosphere`, `habitability`) is itself split into `input` (what
      you typed) and `computed` (everything derived from it). Loading
      only ever reads back each category's `input` — `computed` is saved
      for reference but always recalculated fresh, never imported. Point
      the state file at a different path to switch between saved
      systems.

    Further extensions this structure would support: multiple stars
    (binary/hierarchical systems), true N-body-driven animation, orbital
    resonance detection, and multi-layer atmospheres.
    """)
    return


if __name__ == "__main__":
    app.run()

from __future__ import annotations

import json
import math
from pathlib import Path

import shamash as sh
from naturedynamics import constants
from naturedynamics.astrophysics import atmospheric, orbital, photometry, planetary

EXPOSURE_TARGET = 0.8

ATMOSPHERE_SCALE_HEIGHTS = 12

RIM_FRACTION = 0.6

FRAMES = 240
FPS = 24

CLOUD_ALTITUDE = 10_000.0

NIGHT_FRACTION = 0.5

OBSERVER_FRAMES = 7200
OBSERVER_KEY_EVERY = 10
OBSERVER_LENS = 18

GROUND_REACH = 4.0

SKY_DISTANCE = 10_000.0
OBSERVER_NEAR = 0.1

RGB_WAVELENGTHS = (612.0, 549.0, 465.0)

VIEW_ALTITUDES = (0, 0.5, 1, 2, 3, 5, 7, 10, 15, 20, 30, 45, 60, 90)

SKY_SUN_IRRADIANCE = 164.0

STARFIELD_FRACTION = 1e-6

SYSTEM_UNIT = 10.0
SIZE_SHARE = 0.4
STAR_SHARE = 0.12
INNER_ORBITS = 3
ORBIT_POINTS = 256
SYSTEM_IRRADIANCE = 5.0
SYSTEM_STARFIELD = 0.3
SYSTEM_STAR_GLOW = 20.0
GOLDEN_ANGLE = math.pi * (3 - math.sqrt(5))


def _srgb_to_linear(rgb_255) -> list:
    return [photometry.srgb_to_linear(channel / 255) for channel in rgb_255]


def _unit(v) -> tuple:
    length = math.sqrt(sum(c * c for c in v))
    return tuple(c / length for c in v)


def _cross(a, b) -> tuple:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _lat_lon(v) -> tuple:
    return math.asin(v[2] / math.sqrt(sum(c * c for c in v))), math.atan2(v[1], v[0])


def _wrap(angle: float) -> float:
    return (angle + math.pi) % (2 * math.pi) - math.pi


def _transmission(depths, altitude: float) -> list:
    mass = atmospheric.air_mass(max(altitude, 0.0))
    return [atmospheric.beer_lambert_transmission(depth, mass) for depth in depths]


def _apply(rotation, v) -> list:
    return [sum(r * c for r, c in zip(row, v)) for row in rotation]


def _project(axes, v) -> list:
    return [sum(a * c for a, c in zip(axis, v)) for axis in axes]


def _away_from(normal, v) -> tuple:
    along = sum(a * b for a, b in zip(normal, v))
    return tuple(b - along * a for a, b in zip(normal, v))


def _columns(x, y, z) -> list:
    return [[x[i], y[i], z[i]] for i in range(3)]


def _towards(azimuth_deg: float, elevation_deg: float, distance: float) -> list:
    azimuth, elevation = math.radians(azimuth_deg), math.radians(elevation_deg)
    return [
        distance * math.cos(elevation) * math.cos(azimuth),
        distance * math.cos(elevation) * math.sin(azimuth),
        distance * math.sin(elevation),
    ]


def _drawn(position) -> list:
    distance = math.sqrt(sum(c * c for c in position))
    if distance == 0:
        return [0.0, 0.0, 0.0]
    scale = _drawn_radius(distance) / distance
    return [c * scale for c in position]


def _drawn_radius(distance: float) -> float:
    return SYSTEM_UNIT * math.sqrt(distance / constants.ASTRONOMICAL_UNIT)


def _orbit_point(orbit, true_anomaly: float) -> list:
    raan = orbit.raan or 0.0
    return list(
        orbital.orbital_position(
            orbit.semi_major_axis,
            orbit.eccentricity,
            orbit.inclination,
            raan,
            orbit.longitude_of_periapsis - raan,
            true_anomaly,
        )
    )


def _orbit_at(orbit, mean_anomaly: float) -> list:
    e = orbit.eccentricity
    eccentric = orbital.eccentric_anomaly(mean_anomaly, e)
    return _orbit_point(orbit, orbital.true_from_eccentric_anomaly(eccentric, e))


class SceneService:
    def write_blender(self, directory: Path) -> None:
        manifest = sh.services.cartography.read_manifest(directory)
        scene = {
            "shamash_core": sh.__version__,
            "systems": [
                self._system(directory, star, manifest)
                for star in sh.god.summons_all_of_type(sh.models.Star)
            ],
        }
        try:
            planet_id = sh.services.cartography.mapped_planet(manifest)
        except sh.core.exceptions.MapProjectError as refusal:
            sh.logger.info("No orbit or observer scenes: %s", refusal.message)
        else:
            scene.update(self._orbit_scene(directory, manifest, sh.god.summons(planet_id)))
        blender = directory / "blender"
        blender.mkdir(exist_ok=True)
        sh.utils.write_if_changed(blender / "scene.json", json.dumps(scene) + "\n")
        script = blender / "build_scene.py"
        sh.utils.write_if_changed(
            script,
            (sh.services.cartography.APPS / "blender" / "build_scene.py").read_text(encoding="utf-8"),
        )
        sh.logger.info(
            "Wrote %s (%d solar systems%s). Build the scene with: "
            "blender -b --python-exit-code 1 -P %s  (then open %s)",
            blender / "scene.json",
            len(scene["systems"]),
            ", {} in {} frames".format(scene["animation"]["loop"], FRAMES) if "animation" in scene else "",
            script,
            blender / "scene.blend",
        )

    def _system(self, directory: Path, star, manifest) -> dict:
        planets = sorted(
            (
                planet
                for planet in sh.god.summons_all_of_type(sh.models.Planet)
                if planet.parent_star == star._id
            ),
            key=lambda planet: sh.god.summons(planet.parent_orbit).semi_major_axis,
        )
        orbits = [sh.god.summons(planet.parent_orbit) for planet in planets]
        drawn = [_drawn_radius(orbit.semi_major_axis) for orbit in orbits]
        gaps = [
            min(
                drawn[i] - (drawn[i - 1] if i else 0.0),
                drawn[i + 1] - drawn[i] if i + 1 < len(drawn) else math.inf,
            )
            for i in range(len(drawn))
        ]
        size = min(
            (SIZE_SHARE * gap / planet.radius for gap, planet in zip(gaps, planets)),
            default=None,
        )
        star_radius = (
            min(size * star.radius, STAR_SHARE * _drawn_radius(orbits[0].perihelion_distance))
            if planets
            else 1.0
        )
        loop = INNER_ORBITS * orbits[0].orbital_period if planets else 0.0
        times = [frame * loop / FRAMES for frame in range(FRAMES)] if planets else [0.0]

        def pose(index, t):
            orbit = orbits[index]
            mean = index * GOLDEN_ANGLE + 2 * math.pi * t / orbit.orbital_period
            return _drawn(_orbit_at(orbit, mean))

        def exported(planet):
            path = directory / planet._id / "map.png"
            mapped = planet._id in manifest["bodies"]
            return "../{}/map.png".format(planet._id) if mapped and path.is_file() else None

        belts = []
        for name in ("asteroid_belt", "kuiper_belt"):
            try:
                belts.append([_drawn_radius(r) for r in getattr(star, name)])
            except sh.core.exceptions.MissingModelDataError:
                pass
        zone = [_drawn_radius(r) for r in star.habitable_zone]
        frost = _drawn_radius(star.frost_line)
        outer = max(
            [_drawn_radius(orbit.aphelion_distance) for orbit in orbits]
            + [zone[1], frost]
            + [belt[1] for belt in belts]
        )
        au = constants.ASTRONOMICAL_UNIT
        return {
            "id": star._id,
            "name": star.name or star._id,
            "scene": "solar system {}".format(star.name or star._id),
            "units": "{} Blender units at 1 AU, distances as their square root".format(
                SYSTEM_UNIT
            ),
            "star": {
                "radius": star_radius,
                "color": _srgb_to_linear(star.star_color[0]),
                "glow": SYSTEM_STAR_GLOW,
                "energy": 4 * math.pi * SYSTEM_IRRADIANCE * SYSTEM_UNIT**2,
            },
            "planets": [
                {
                    "id": planet._id,
                    "name": planet.name or planet._id,
                    "radius": size * planet.radius,
                    "giant": planet.mass >= sh.models.GAS_GIANT_MASS,
                    "albedo": planet.albedo_bond,
                    "texture": exported(planet),
                    "label": "{} · {:.3g} AU".format(
                        planet.name or planet._id, orbit.semi_major_axis / au
                    ),
                    "orbit": [
                        _drawn(_orbit_point(orbit, 2 * math.pi * k / ORBIT_POINTS))
                        for k in range(ORBIT_POINTS)
                    ],
                    "poses": [pose(index, t) for t in times],
                }
                for index, (planet, orbit) in enumerate(zip(planets, orbits))
            ],
            "zone": zone,
            "frost_line": frost,
            "belts": belts,
            "frames": len(times),
            "fps": FPS,
            "loop": (
                "{} orbits of {}".format(INNER_ORBITS, planets[0]._id) if planets else "still"
            ),
            "seconds_per_frame": loop / FRAMES,
            "starfield_emission": SYSTEM_STARFIELD,
            "camera": {
                "name": "overview {}".format(star._id),
                "location": _towards(-60, 30, 3.2 * outer),
                "lens": 35,
                "clip_end": 24 * outer,
            },
        }

    def _orbit_scene(self, directory: Path, manifest, planet) -> dict:
        star = planet.habitability_star()
        tilt = self.tilt(planet)
        moons = [sh.god.summons(moon_id) for moon_id in planet.moons]

        def bodies_at(t):
            return self._poses(planet, tilt, moons, t)

        direction, irradiance, star_angle = self._starlight(planet, star, 0.0)
        white = irradiance / math.pi
        reach = max(
            (
                sh.god.summons(m.parent_orbit).aphelion_distance / planet.radius
                for m in moons
            ),
            default=10.0,
        )
        period, loop = self._loop(planet, moons)
        times = [frame * period / FRAMES for frame in range(FRAMES)]
        start = bodies_at(0.0)
        return {
            "units": "1 Blender unit = the radius of {}".format(planet._id),
            "moment": "vernal equinox of {}".format(planet._id),
            "exposure": math.log2(EXPOSURE_TARGET / white),
            "star": {
                "id": star._id,
                "name": star.name or star._id,
                "direction": direction,
                "irradiance": irradiance,
                "angle": star_angle,
                "color": _srgb_to_linear(star.star_color[0]),
            },
            "starfield_emission": STARFIELD_FRACTION * white,
            "bodies": [
                {
                    **self._surface(directory, body, planet, manifest, white),
                    "radius": body.radius / planet.radius,
                    "location": start[body._id][0],
                    "rotation": start[body._id][1],
                    "atmosphere": (
                        self._atmosphere(body, white) if body is planet else None
                    ),
                }
                for body in [planet] + moons
            ],
            "cameras": [
                {"name": "close", "location": _towards(40, 20, 3.0), "lens": 35},
                {
                    "name": "wide",
                    "location": _towards(-60, 30, 4.5 * reach),
                    "lens": 50,
                },
            ]
            + [
                self._locked_camera(body, planet, manifest["bodies"][body._id])
                for body in [planet] + moons
            ],
            "clip_end": 7.0 * reach,
            "observers": [
                self._observer(
                    body, planet, tilt, moons, star, manifest["bodies"][body._id]
                )
                for body in [planet] + moons
            ],
            "animation": {
                "fps": FPS,
                "frames": FRAMES,
                "loop": loop,
                "seconds_per_frame": period / FRAMES,
                "star": [
                    dict(
                        zip(
                            ("direction", "irradiance"),
                            self._starlight(planet, star, t),
                        )
                    )
                    for t in times
                ],
                "bodies": {
                    body_id: [
                        dict(zip(("location", "rotation"), poses[body_id]))
                        for poses in map(bodies_at, times)
                    ]
                    for body_id in start
                },
            },
        }

    def tilt(self, planet) -> float:
        if planet.axial_tilt is None:
            sh.logger.warning(
                "%s has no axial_tilt; the scene draws it upright.", planet._id
            )
            return 0.0
        return planet.axial_tilt

    def ground_track(self, moon, planet, tilt: float) -> list:
        moons = [sh.god.summons(moon_id) for moon_id in planet.moons]
        period, _ = self._loop(planet, moons)
        orbit = sh.god.summons(moon.parent_orbit)
        drift = abs(1 / planet.rotation_period - 1 / orbit.orbital_period) * 360
        samples = max(360, math.ceil(period * drift / 0.8))
        solves = math.ceil(360 * period / orbit.orbital_period)
        directions = [
            self._equatorial(moon, planet, tilt, period * j / solves)
            for j in range(solves + 1)
        ]
        track = []
        for k in range(samples + 1):
            j, fraction = divmod(k * solves / samples, 1)
            a, b = directions[int(j)], directions[min(int(j) + 1, solves)]
            lat, lon = _lat_lon([p + fraction * (q - p) for p, q in zip(a, b)])
            track.append((lat, _wrap(lon - self._turn(planet, period * k / samples))))
        return track

    def _equatorial(self, moon, planet, tilt: float, t: float) -> list:
        x, y, z = self._moon_pose(moon, planet, t)[0]
        ct, st = math.cos(-tilt), math.sin(-tilt)
        return [x, ct * y + st * z, -st * y + ct * z]

    def _turn(self, planet, t: float) -> float:
        return -planet.subsolar_longitude + 2 * math.pi * t / planet.rotation_period

    def _poses(self, planet, tilt: float, moons, t: float) -> dict:
        return {
            planet._id: ([0.0, 0.0, 0.0], self._planet_rotation(planet, tilt, t)),
            **{moon._id: self._moon_pose(moon, planet, t) for moon in moons},
        }

    def _observer(self, body, planet, tilt: float, moons, star, entry: dict) -> dict:
        spot = sh.services.cartography.placement(
            entry, "observer", sh.services.cartography.OBSERVER
        )
        lat, lon, azimuth = (math.radians(spot[k]) for k in ("lat", "lon", "azimuth"))
        up = (
            math.cos(lat) * math.cos(lon),
            math.cos(lat) * math.sin(lon),
            math.sin(lat),
        )
        east = (-math.sin(lon), math.cos(lon), 0.0)
        north = _cross(up, east)
        height = self._observer_height(body, planet)
        stand = (body.radius + height) / planet.radius
        day = (
            planet.rotation_period
            if body is planet
            else sh.god.summons(body.parent_orbit).orbital_period
        )
        keys = OBSERVER_FRAMES // OBSERVER_KEY_EVERY
        others = [other for other in [planet] + moons if other is not body]
        atmosphere = sh.god.summons_companion(body._id, sh.models.Atmosphere)
        depths = (
            atmosphere.rayleigh_optical_depths(RGB_WAVELENGTHS)
            if atmosphere
            else [0.0, 0.0, 0.0]
        )
        frames = []
        for k in range(keys + 1):
            t = day * k / keys
            poses = self._poses(planet, tilt, moons, t)
            location, rotation = poses[body._id]
            axes = [_apply(rotation, v) for v in (east, north, up)]
            eye = [c + stand * u for c, u in zip(location, axes[2])]
            direction, irradiance, _ = self._starlight(planet, star, t)
            sun = _project(axes, direction)
            frames.append(
                {
                    "star": {"direction": sun, "irradiance": irradiance},
                    "ground_light": _transmission(depths, math.asin(sun[2])),
                    "sky": [math.asin(sun[2]), math.atan2(sun[0], sun[1])],
                    "bodies": {
                        other._id: {
                            "location": _project(
                                axes, [p - e for p, e in zip(poses[other._id][0], eye)]
                            ),
                            "rotation": [
                                [
                                    sum(
                                        a * row[j]
                                        for a, row in zip(axis, poses[other._id][1])
                                    )
                                    for j in range(3)
                                ]
                                for axis in axes
                            ],
                        }
                        for other in others
                    },
                }
            )
        _, irradiance, angle = self._starlight(planet, star, 0.0)
        farthest = max(
            (
                math.hypot(*f["bodies"][o._id]["location"])
                for f in frames
                for o in others
            ),
            default=1.0,
        )
        scale = SKY_DISTANCE / farthest
        for frame in frames:
            for pose in frame["bodies"].values():
                pose["location"] = [scale * c for c in pose["location"]]
        far = 2 * SKY_DISTANCE
        view = (math.sin(azimuth), math.cos(azimuth), 0.0)
        return {
            "body": body._id,
            "name": "observer on {}".format(body.name or body._id),
            "loop": "one day on {}".format(body._id),
            "frames": OBSERVER_FRAMES,
            "key_every": OBSERVER_KEY_EVERY,
            "seconds_per_frame": day / OBSERVER_FRAMES,
            "scale": scale,
            "camera": {
                "rotation": _columns(
                    _cross((0.0, 0.0, 1.0), [-c for c in view]),
                    (0.0, 0.0, 1.0),
                    [-c for c in view],
                ),
                "lens": OBSERVER_LENS,
                "clip_start": OBSERVER_NEAR,
                "clip_end": 2 * far,
            },
            "ground": {
                "level": -height,
                "radius": GROUND_REACH
                * planetary.distance_to_horizon(height, body.radius),
                "uv": [(spot["lon"] + 180) / 360, (spot["lat"] + 90) / 180],
            },
            "star_disc": {
                "distance": far,
                "radius": far * math.tan(angle / 2),
                "radiance": irradiance / (2 * math.pi * (1 - math.cos(angle / 2))),
            },
            "air": atmosphere
            and {
                "sky": self._sky(atmosphere, star, irradiance),
                "view": [
                    [math.sin(math.radians(a)), _transmission(depths, math.radians(a))]
                    for a in VIEW_ALTITUDES
                ],
            },
            "keys": frames,
        }

    def _observer_height(self, body, planet) -> float:
        own = getattr(body, "height_observer", None)
        return planet.height_observer if own is None else own

    def _sky(self, atmosphere, star, irradiance: float) -> dict:
        air = constants.DRY_AIR_COMPOSITION
        dry = atmospheric.rayleigh_optical_depth(
            550,
            atmospheric.mixture_refractivity(air, constants.REFRACTIVITY_STP),
            atmospheric.mixture_refractivity(air, constants.KING_FACTOR),
            atmospheric.column_number_density(
                constants.STANDARD_PRESSURE,
                constants.EARTH_GRAVITY,
                atmospheric.mixture_refractivity(air, constants.MOLAR_MASSES),
            ),
        )
        return {
            "air_density": atmosphere.rayleigh_optical_depths([550])[0] / dry,
            "strength": irradiance / SKY_SUN_IRRADIANCE,
            "tint": _srgb_to_linear(star.star_color[0]),
        }

    def _loop(self, planet, moons) -> tuple:
        if not moons:
            return planet.rotation_period, "one rotation of {}".format(planet._id)
        outermost = max(
            moons, key=lambda m: sh.god.summons(m.parent_orbit).semi_major_axis
        )
        period = sh.god.summons(outermost.parent_orbit).orbital_period
        return period, "one orbit of {}".format(outermost._id)

    def _starlight(self, planet, star, t: float) -> tuple:
        orbit = sh.god.summons(planet.parent_orbit)
        e = orbit.eccentricity
        at_equinox = orbital.mean_from_eccentric_anomaly(
            orbital.eccentric_from_true_anomaly(
                math.pi - orbit.longitude_of_periapsis, e
            ),
            e,
        )
        mean = at_equinox + 2 * math.pi * t / orbit.orbital_period
        true = orbital.true_from_eccentric_anomaly(
            orbital.eccentric_anomaly(mean, e), e
        )
        distance = orbital.conic_radius(orbit.semi_major_axis, e, true)
        longitude = orbit.longitude_of_periapsis + true
        return (
            [-math.cos(longitude), -math.sin(longitude), 0.0],
            photometry.inverse_square_flux(star.luminosity, distance),
            photometry.angular_diameter(star.radius, distance),
        )

    def _planet_rotation(self, planet, tilt: float, t: float) -> list:
        turn = self._turn(planet, t)
        c, s = math.cos(turn), math.sin(turn)
        ct, st = math.cos(-tilt), math.sin(-tilt)
        return [
            [c, -s, 0.0],
            [ct * s, ct * c, -st],
            [st * s, st * c, ct],
        ]

    def _moon_pose(self, moon, planet, t: float) -> tuple:
        orbit = sh.god.summons(moon.parent_orbit)
        e = orbit.eccentricity
        raan = orbit.raan or 0.0
        eccentric = orbital.eccentric_anomaly(2 * math.pi * t / orbit.orbital_period, e)
        position = orbital.orbital_position(
            orbit.semi_major_axis / planet.radius,
            e,
            orbit.inclination,
            raan,
            orbit.longitude_of_periapsis - raan,
            orbital.true_from_eccentric_anomaly(eccentric, e),
        )
        north = orbital.orbit_normal(orbit.inclination, raan)
        facing = _unit(tuple(-c for c in position))
        return list(position), _columns(facing, _cross(north, facing), north)

    def _locked_camera(self, body, planet, entry: dict) -> dict:
        spot = sh.services.cartography.placement(
            entry, "camera", sh.services.cartography.CAMERA
        )
        lat, lon = math.radians(spot["lat"]), math.radians(spot["lon"])
        up = (
            math.cos(lat) * math.cos(lon),
            math.cos(lat) * math.sin(lon),
            math.sin(lat),
        )
        north = _unit(
            _away_from(up, (0.0, 0.0, 1.0) if abs(up[2]) < 0.999 else (1.0, 0.0, 0.0))
        )
        reach = spot["distance"] * body.radius / planet.radius
        return {
            "name": "{} locked".format(body._id),
            "parent": body._id,
            "location": [reach * c for c in up],
            "rotation": _columns(_cross(north, up), north, up),
            "lens": 35,
        }

    def _surface(self, directory: Path, body, planet, manifest, white) -> dict:
        def exported(name):
            path = directory / body._id / (name + ".png")
            return "../{}/{}.png".format(body._id, name) if path.is_file() else None

        entry = manifest["bodies"][body._id]
        (low, high), _ = sh.services.cartography.snapped_elevation(
            body._id, entry["elevation"]
        )
        return {
            "id": body._id,
            "name": body.name or body._id,
            "texture": exported("map"),
            "albedo": body.albedo_bond,
            "channels": {name: exported(name) for name in sh.services.svg.CHANNELS},
            "relief": (high - low) / planet.radius,
            "clouds_radius": (body.radius + CLOUD_ALTITUDE) / planet.radius,
            "night_emission": NIGHT_FRACTION * white,
            "ocean_below": (
                -low / (high - low) + 0.5 / 255
                if sh.services.cartography.has_ocean(body._id, entry)
                else None
            ),
        }

    def _atmosphere(self, planet, white: float):
        atmosphere = sh.god.summons_companion(planet._id, sh.models.Atmosphere)
        if atmosphere is None:
            return None
        height = sum(atmosphere.scale_height) / 2
        pressure = atmosphere.atmospheric_pressure / constants.STANDARD_PRESSURE
        return {
            "radius": 1.0 + ATMOSPHERE_SCALE_HEIGHTS * height / planet.radius,
            "color": _srgb_to_linear(atmosphere.sky_color[0]),
            "emission": RIM_FRACTION * white * pressure,
        }

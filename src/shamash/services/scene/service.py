"""A planet system as a Blender scene: the numbers, not the scene itself.

`SceneService.write_blender` bakes everything Blender needs into
`blender/scene.json` -- positions, orientations, light, exposure -- and
copies the bpy script that builds the `.blend` from it. Every calculation
happens here, through naturedynamics; the script only creates objects.

The frame is the planet's own orbital plane (x-y), with +x the vernal
equinox direction: the way the star lies, seen from the planet, at the
moment the scene shows. That moment is the vernal equinox, because that is
when the model defines `subsolar_longitude`. The north pole leans towards
+y, as Earth's does (the star is over the northern tropic a quarter orbit
later). One Blender unit is the planet's radius, and nothing is scaled
further: at true scale Earth's Moon is 60 units away and a speck.

Conventions the model has no data for, documented rather than hidden:
a moon sits at its periapsis at the moment shown (no epoch), an unset
`Orbit.raan` is 0, moons are tidally locked (lon 0 faces the planet), and
an unset `axial_tilt` is 0, with a warning.
"""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import shamash as sh
from naturedynamics import constants
from naturedynamics.astrophysics import atmospheric, orbital, photometry, planetary

#: The display value a white, sunlit surface facing the star should reach.
#: Exposure follows from it and the irradiance, so every world reads as
#: bright as Earth does to us: eye-adapted, only the star's colour differs.
EXPOSURE_TARGET = 0.8

#: How deep the drawn atmosphere is, in scale heights. The visible limb glow
#: of Earth reaches roughly 6-12 of them.
ATMOSPHERE_SCALE_HEIGHTS = 12

#: Emitted radiance of the limb glow, as a fraction of a white surface's
#: E/pi. Artistic, tuned by eye on Earth in Eevee; scaled by pressure.
RIM_FRACTION = 0.6

#: The loop: one orbit of the outermost moon in FRAMES frames at FPS. At
#: 240 frames Earth turns ~41° per frame -- under 180°, so interpolating
#: between adjacent keys is unambiguous.
FRAMES = 240
FPS = 24

#: Height of the cloud layer above the ground, metres, true scale: Earth's
#: clouds sit mostly below ~12 km, so they hug the surface from orbit.
CLOUD_ALTITUDE = 10_000.0

#: Emitted radiance of fully painted night lights, as a fraction of a white
#: surface's E/pi. Artistic: real city lights are ~1e-4 of daylight and
#: would vanish at a daylight exposure, like the stars.
NIGHT_FRACTION = 0.05

#: The observer's day: one rotation of the body they stand on, in
#: OBSERVER_FRAMES frames at FPS, keyed every OBSERVER_KEY_EVERY (Earth turns
#: 0.5° between keys, and linear interpolation is (0.5°)^2/8 ~ 0.0005° off,
#: a twentieth of the sun's disc). Earth's star takes about ten frames to
#: clear the horizon.
OBSERVER_FRAMES = 7200
OBSERVER_KEY_EVERY = 10
OBSERVER_LENS = 18

#: The ground under an observer is a flat disc this many horizon distances
#: across, standing in for the body: its edge sits within a hundredth of a
#: degree of eye level, where the true horizon dips by 0.03° on Earth.
GROUND_REACH = 4.0

#: Observer scenes are in metres. The farthest body in their sky is scaled
#: to sit this far away, the star twice as far; nearer than OBSERVER_NEAR
#: is not drawn, which leaves the ground under a 1.8 m observer in view
#: from 3 m away, at the bottom of an 18 mm frame.
SKY_DISTANCE = 10_000.0
OBSERVER_NEAR = 0.1

#: The dominant wavelengths (nm) of the sRGB primaries, at which the air's
#: extinction is taken for each colour channel: a three-sample stand-in for
#: integrating Beer-Lambert over the spectrum.
RGB_WAVELENGTHS = (612.0, 549.0, 465.0)

#: Altitudes (degrees) at which the transmission towards the sky is
#: tabulated for the script's lookup, densest near the horizon where it
#: changes fastest; the script interpolates linearly in sin(altitude).
VIEW_ALTITUDES = (0, 0.5, 1, 2, 3, 5, 7, 10, 15, 20, 30, 45, 60, 90)

#: The irradiance of the sun built into Blender's sky texture, above its
#: atmosphere -- the sky's own scale, so the world is multiplied by E over
#: it. Measured in Cycles on Blender 5.2 by integrating the sun disc at 60°
#: and 30° elevation (137 and 120) and extrapolating through Beer-Lambert.
SKY_SUN_IRRADIANCE = 164.0

#: Starfield radiance as a fraction of a white surface's E/pi. A guess at
#: the order of magnitude, chosen so stars are invisible at a daylight
#: exposure (as in real photos from orbit) and appear when exposure is
#: raised by about 20 stops.
STARFIELD_FRACTION = 1e-6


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
    """An angle in radians brought into [-pi, pi)."""
    return (angle + math.pi) % (2 * math.pi) - math.pi


def _transmission(depths, altitude: float) -> list:
    """The fraction of a beam towards `altitude` (rad) that crosses the air,
    per colour channel. At or below the horizon it is the horizon's: nothing
    there is seen through more air than that, and the ground is not lit from
    below."""
    mass = atmospheric.air_mass(max(altitude, 0.0))
    return [atmospheric.beer_lambert_transmission(depth, mass) for depth in depths]


def _apply(rotation, v) -> list:
    """A row-major rotation applied to a vector."""
    return [sum(r * c for r, c in zip(row, v)) for row in rotation]


def _project(axes, v) -> list:
    """v in the frame whose axes (unit, orthogonal) are given."""
    return [sum(a * c for a, c in zip(axis, v)) for axis in axes]


def _away_from(normal, v) -> tuple:
    """v less its component along the unit vector `normal`."""
    along = sum(a * b for a, b in zip(normal, v))
    return tuple(b - along * a for a, b in zip(normal, v))


def _columns(x, y, z) -> list:
    """A rotation matrix, row-major, whose columns are the body's own axes."""
    return [[x[i], y[i], z[i]] for i in range(3)]


def _towards(azimuth_deg: float, elevation_deg: float, distance: float) -> list:
    azimuth, elevation = math.radians(azimuth_deg), math.radians(elevation_deg)
    return [
        distance * math.cos(elevation) * math.cos(azimuth),
        distance * math.cos(elevation) * math.sin(azimuth),
        distance * math.sin(elevation),
    ]


class SceneService:
    """Bakes a map project's planet system for Blender. Adds nothing to the world."""

    def write_blender(self, directory: Path) -> None:
        manifest = sh.services.cartography.read_manifest(directory)
        planet = sh.god.summons(manifest["body"])
        if not sh.utils.provides(type(planet), "moons"):
            raise sh.core.exceptions.MapProjectError(
                str(directory),
                "a Blender scene is built around a planet; {} is a {}".format(
                    manifest["body"], type(planet).__name__
                ),
            )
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
        scene = {
            "shamash_core": sh.__version__,
            "units": "1 Blender unit = the radius of {}".format(manifest["body"]),
            "moment": "vernal equinox of {}".format(manifest["body"]),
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
        blender = directory / "blender"
        blender.mkdir(exist_ok=True)
        (blender / "scene.json").write_text(json.dumps(scene) + "\n", encoding="utf-8")
        script = blender / "build_scene.py"
        shutil.copyfile(
            sh.services.cartography.APPS / "blender" / "build_scene.py", script
        )
        sh.logger.info(
            "Wrote %s (%s in %d frames). Build the scene with: "
            "blender -b --python-exit-code 1 -P %s  (then open %s)",
            blender / "scene.json",
            loop,
            FRAMES,
            script,
            blender / "scene.blend",
        )

    def tilt(self, planet) -> float:
        """The planet's axial tilt, or 0 with a warning: an untilted planet
        is the scene's convention for one without."""
        if planet.axial_tilt is None:
            sh.logger.warning(
                "%s has no axial_tilt; the scene draws it upright.", planet._id
            )
            return 0.0
        return planet.axial_tilt

    def ground_track(self, moon, planet, tilt: float) -> list:
        """(lat, lon) in radians of the point directly beneath the moon over
        the Blender loop, at most 1° of longitude apart.

        R = Rx(-tilt) Rz(turn), so the moon's direction in the planet's own
        axes is Rz(turn)^T applied to its direction in the planet's
        non-rotating equatorial frame: the same latitude, and the longitude
        less the turn. The planet turns under the moon at the difference of
        the two angular rates; sampling that at 0.8° keeps the uneven speed
        of the sub-point under 1°.

        The spin is exact at every point. The moon's equatorial direction,
        which changes over its orbit rather than over a day, is solved at
        every degree of its orbit and interpolated linearly between: under
        (1°)^2/8 ~ 0.002° off, and a 40th of the Kepler solves.
        """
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
        """The moon's direction in the planet's equatorial frame, which leans
        with the pole but does not turn: Rx(-tilt)^T applied to its position."""
        x, y, z = self._moon_pose(moon, planet, t)[0]
        ct, st = math.cos(-tilt), math.sin(-tilt)
        return [x, ct * y + st * z, -st * y + ct * z]

    def _turn(self, planet, t: float) -> float:
        """How far the planet has turned about its pole t seconds after the
        equinox, from the turn that puts the star over subsolar_longitude."""
        return -planet.subsolar_longitude + 2 * math.pi * t / planet.rotation_period

    def _poses(self, planet, tilt: float, moons, t: float) -> dict:
        """{id: (location, rotation)} of every body t seconds after the
        equinox, in the planet's frame."""
        return {
            planet._id: ([0.0, 0.0, 0.0], self._planet_rotation(planet, tilt, t)),
            **{moon._id: self._moon_pose(moon, planet, t) for moon in moons},
        }

    def _observer(self, body, planet, tilt: float, moons, star, entry: dict) -> dict:
        """The view from someone standing on the body, over one of its days.

        Baked topocentric, in metres: the observer is the origin, with x
        east, y north and z up, all fixed to the body. Their own body is a
        flat ground disc at z = -height, and everything else -- the other
        bodies, the star -- moves around them. In the planet's frame they
        would sit at ~1 + 3e-7 Blender units, finer than float32 resolves
        (the camera landed at 1.52 m instead of 1.80), on a mesh whose facets
        sag ~480 m between vertices.

        The sky is scaled about the observer: every body's distance and size
        shrink by one factor, `scale` (scene units per planet radius), so the
        farthest sits SKY_DISTANCE away. Directions, angular sizes and which
        body covers which are unchanged, and the lamp is directional, so
        nothing the eye sees moves; but the depth range stays near 1e5. At
        true distance it was ~1e9, and Eevee drew the sky as one flat colour.

        A moon's day is its orbit, since it is tidally locked. The sky, when
        the body has air, is Blender's own scaled to this star: see `_sky`.
        """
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
        """Eye height in metres: the body's own, or a moon without one stands
        as tall as on its planet."""
        own = getattr(body, "height_observer", None)
        return planet.height_observer if own is None else own

    def _sky(self, atmosphere, star, irradiance: float) -> dict:
        """Blender's multiple-scattering sky for a body with air: Earth's air
        under a Sun-like spectrum, made this world's by scaling.

        Its air density is the ratio of this column's Rayleigh optical depth
        to dry air's at 550 nm, both through the same naturedynamics chain so
        the model's own bias cancels; Blender's 1.0 is Earth's air. Its
        brightness is E over the sky's built-in sun, and it is tinted by the
        star's colour. An approximation for any other world, and documented
        as one.

        What the sky texture does not do, the observer's `air` adds: the
        transmission towards each altitude (`view`), which the script lays
        over everything beyond the air -- the other bodies, the star, the
        stars -- before adding the sky in front of them; and the
        transmission towards the star (`ground_light`), the only light that
        reaches the ground through the air. Both are Beer-Lambert over the
        air's own Rayleigh depth at RGB_WAVELENGTHS, along Kasten & Young's
        air mass. Rayleigh only: no aerosols and no ozone, like sky_color.
        """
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
        """(seconds, description) of the cycle the animation loops: one orbit
        of the outermost moon, or one rotation of a moonless planet."""
        if not moons:
            return planet.rotation_period, "one rotation of {}".format(planet._id)
        outermost = max(
            moons, key=lambda m: sh.god.summons(m.parent_orbit).semi_major_axis
        )
        period = sh.god.summons(outermost.parent_orbit).orbital_period
        return period, "one orbit of {}".format(outermost._id)

    def _starlight(self, planet, star, t: float) -> tuple:
        """Direction to the star (unit, planet frame), irradiance (W/m^2) and
        the star's angular diameter (rad), t seconds after the vernal equinox.

        At the equinox the star lies along +x, so the planet is at
        heliocentric longitude 180° and its true anomaly is 180° minus its
        longitude of periapsis; Kepler's equation carries it on from there.
        """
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
        """The planet's pole leant towards +y by the tilt, turned so the star
        is over subsolar_longitude at the equinox and spinning eastwards once
        per rotation_period: R = Rx(-tilt) Rz(-subsolar_longitude + 2 pi t/P)."""
        turn = self._turn(planet, t)
        c, s = math.cos(turn), math.sin(turn)
        ct, st = math.cos(-tilt), math.sin(-tilt)
        return [
            [c, -s, 0.0],
            [ct * s, ct * c, -st],
            [st * s, st * c, ct],
        ]

    def _moon_pose(self, moon, planet, t: float) -> tuple:
        """(location, rotation) of a moon t seconds after the equinox, when it
        was at periapsis. Tidally locked: lon 0 faces the planet, north along
        its orbit's normal (so it does not show the libration of an
        eccentric orbit)."""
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
        """A camera parented to the body, so it turns with it: above the
        map.yml `camera` lat/lon, `distance` body radii from the centre,
        looking at it with north up. Location and rotation are in the body's
        own axes (lon 0 on +x, north on +z), in Blender units."""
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
        """What a body's ground is made of: its albedo, its exported colour
        map, and whichever channels have been exported, with the numbers each
        needs -- relief span and cloud height in planet radii, night-light
        radiance, and for a body with an ocean the height-map value below
        which ground is sea (None without one).

        Height is painted in 8-bit greys, so ground within half a grey of sea
        level is sea: unpainted ground, which exports exactly at sea level,
        is ocean, and the first grey above it is land.
        """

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

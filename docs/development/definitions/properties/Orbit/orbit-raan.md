---
tags:
title: Orbit.raan
cover:
draft: false
updated: 2027-01-02T13:00:00
ai-written: true
---
Longitude of the ascending node, Ω, 0-360°: the direction, measured in the
primary world's orbital plane from the vernal equinox direction, at which a
tilted orbit crosses that plane heading north. Together with
`inclination` it fixes the orientation of the orbital plane; the argument
of periapsis then follows as `longitude_of_periapsis` − Ω.

Optional. It only means something for an orbit with an `inclination` above
0°. It decides which new and full moons are eclipses in the planet's Calendar
lens, and it turns the orbit in a Blender scene built by `shamash map blender`.
Both treat an unset one as 0°. The Moon's node regresses
around the ecliptic every 18.6 years, so for Earth's Moon any value is
right at some time.

Stored in radians, written in degrees.

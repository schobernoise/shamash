---
tags:
title: Planet.days_per_year (computed)
cover:
draft: false
updated: 2027-01-02T13:00:00
ai-written: true
---
How often the star goes round the sky in a year: the year counted in days
from noon to noon ([solar days](https://en.wikipedia.org/wiki/Synodic_day)).

$$
N = \left|\frac{T_{\text{year}}}{T_{\text{rotation}}} - 1\right|
$$

with the orbit's `orbital_period` and the planet's `rotation_period`, which
counts as negative at an `axial_tilt` above 90°: a planet that spins
backwards has one day more than rotations, not one less.

| World | Days per year |
| --- | --- |
| Earth | 365.25 |
| Venus | 1.92 |
| Mercury | 0.5 |
| a planet that always shows its star the same face | 0 |

At 1 or less, a day lasts as long as the year or longer. The Climate lens and
the Climate layer then say so: both compute the climate as if every place had
day and night. The Calendar lens then has no calendar.

Below 0.01 the planet counts as always showing its star the same face. Both then
compute a day side and a night side, and a change of its orbit or star in the
app changes `rotation_period` along with the year.

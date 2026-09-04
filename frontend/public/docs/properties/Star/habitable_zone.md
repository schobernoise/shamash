# Star.habitable_zone (computed)

The (inner, outer) distance range, in AU, where a planet receives
Earth-like levels of stellar heating. A planet orbiting within this band
receives roughly the same flux Earth receives from the Sun; outside it,
runaway greenhouse or a frozen surface become likely (subject to the
planet's own `albedo_bond`/`greenhouse_effect`, which this bound doesn't
account for).

1 AU (astronomical unit) = the Earth-Sun distance = ~150,000,000 km.

## How it's computed

Standard inverse-square-law bounds around the star's `luminosity`
(converted to solar luminosities first): inner edge at `(L/1.1)^0.5` AU,
outer edge at `(L/0.53)^0.5` AU. Earth's own orbit (1 AU) sits inside Sol's
zone by construction.

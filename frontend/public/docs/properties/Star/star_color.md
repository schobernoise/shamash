# Star.star_color (computed)

A blackbody-to-sRGB approximation of the star's colour, from
`temperature`. Exports as `[[r,g,b], "#hex"]` — the swatch shown on the
Star panel and in the Overview's Starlight card. Sol: `#FFF1EA`, a
believable warm white rather than the cartoon "yellow sun" — real
sunlight is close to white, and the yellow appearance from the ground is
mostly atmospheric scattering (see `Atmosphere.sky_color`), not the
star's intrinsic colour.

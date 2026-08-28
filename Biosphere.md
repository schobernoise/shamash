There's a real pipeline for this, and it's roughly the one Kiang et al. used in their 2007 *Astrobiology* papers on photosynthesis around other stars. It has five stages: stellar spectrum → atmospheric filtering → photochemical constraints on pigments → leaf reflectance → perceived color.

## 1. Top-of-atmosphere stellar flux

Start with the star's emergent spectrum. A blackbody at T_eff is a crude first pass but bad for M dwarfs, which have deep TiO and VO bands carving up the visible, plus flare-driven UV. Use a model grid instead — PHOENIX/BT-Settl, or the MUSCLES survey if you need real M dwarf UV.

Scale to the planet's orbit:

F_λ(planet) = F_λ(star surface) × (R★ / d)²

## 2. Push it through the atmosphere

You want the spectral irradiance reaching the surface, direct plus diffuse. The direct beam is Beer–Lambert:

I(λ) = I_TOA(λ) · exp(−τ(λ)/μ₀)

with τ summed over:

- **Rayleigh scattering**, σ ∝ (n²−1)²/λ⁴ with a King correction for molecular anisotropy. This depends on your gas mix and column density, and it sets both the sky color and how much diffuse blue light reaches the ground.
- **Molecular absorption** — pull line lists from HITRAN (or ExoMol for exotic/hot species) and run line-by-line or a correlated-k scheme. The species that matter most for visible light: O₃ (Chappuis band, a broad 500–700 nm dip, plus total UV cutoff), H₂O (notches at 720, 820, 940 nm), CH₄ (eats red and NIR hard in reducing atmospheres — think Titan), CO₂ (mostly NIR).
- **Aerosols and clouds** via Mie theory, given a size distribution and complex refractive index. Often the largest single term for total flux.

For anything aquatic, add the water column: liquid water is nearly transparent at 450–500 nm and effectively opaque past ~700 nm, which is why deep-water Earth organisms use phycobilins tuned to green rather than chlorophyll's red peak.

Tooling: libRadtran is the mature choice for surface-flux radiative transfer; petitRADTRANS or PICASO if you're already in an exoplanet workflow. A two-stream approximation is fine for a first cut.

**Critical unit conversion:** photosynthesis is quantum-driven, not energy-driven. Convert to photon flux density before doing any biology:

N(λ) = I(λ) · λ / (hc)

This shifts the apparent "peak" redward compared to the energy spectrum, and it's where a lot of naive treatments go wrong.

## 3. Constrain what pigments are even possible

Two hard limits:

- **Energy per photon.** Oxygenic photosynthesis needs to split water, which sets a practical red limit near 700 nm (~1.77 eV) per photon in a two-photon Z-scheme. Anoxygenic pathways using H₂S, Fe²⁺, or H₂ are cheaper and let bacteriochlorophylls reach 1000–1100 nm.
- **Photon availability.** Around a cool M dwarf, visible photons are scarce and NIR is abundant. Models suggest either NIR-shifted pigments or three- and four-photon schemes, both of which imply organisms that absorb across nearly the whole available band — i.e., they'd look dark, possibly near-black.

Then there's the empirical wrinkle: Earth plants are green *not* because green is the least available light. It's the most available. Chlorophyll's absorption peaks sit at the edges of the peak, which is likely about photoprotection, quantum-yield stability, and evolutionary lock-in from a purple-bacteria-dominated early ocean. So "peak flux = pigment absorption maximum" is a hypothesis your model can test, not a law you should assume.

If the star flares heavily in UV, add screening pigments — the analog of anthocyanins and flavonoids — which push the reflected color toward red and purple.

## 4. Build a leaf reflectance spectrum

Pigment absorbance sums linearly:

A(λ) = Σᵢ cᵢ · εᵢ(λ) · ℓ

but a leaf is not a cuvette. Use PROSPECT (or PROSPECT-D/PRO), the standard plate model — you feed it pigment concentrations, water content, dry matter, and a structure parameter, and it returns reflectance and transmittance from 400–2500 nm. It's available in Python through the `prosail` package.

Two structural effects survive regardless of pigment chemistry: a few percent specular reflection off the cuticle, and a sharp rise in reflectance wherever pigment absorption stops, caused by refractive index mismatch at cell wall–air interfaces. That's Earth's "red edge," and any spongy multicellular light-harvesting tissue should have an analog — just at whatever wavelength its pigments cut off. That edge is the actual biosignature people search for, more than the color itself.

## 5. Convert to a color

Multiply reflectance by the surface illumination you computed in step 2, then integrate against the CIE 1931 color matching functions:

X = ∫ R(λ)·I(λ)·x̄(λ) dλ  (likewise Y, Z)

Normalize against a perfect diffuse reflector under the *same* illuminant, apply a chromatic adaptation transform (von Kries or CAT02) to your chosen white point, then convert XYZ → linear RGB → sRGB with gamma encoding. Watch for gamut clipping; saturated results under exotic illuminants will fall outside sRGB.

The `colour-science` Python package handles this whole stage properly, including adaptation.

The adaptation step is worth thinking about rather than treating as boilerplate. A human standing on a planet orbiting an M dwarf would adapt to that illuminant, so "what color would it look" and "what color is the reflectance spectrum" give different answers. Decide which question you're asking.

## What you'd expect to fall out

Rough gradient from the literature: F stars (blue-rich, high UV) tend to favor pigments absorbing strongly in the blue, so foliage might read as yellow or orange. G stars land near Earth's case. K and M stars push toward broad absorption and dark, near-black or deep-red foliage, with NIR reflectance still high from structure.

The honest caveat is that this pipeline constrains the answer without determining it. Earth alone produced purple sulfur bacteria, red algae, and green plants under one star and one atmosphere, and the winner was partly historical accident. What you're computing is a plausibility envelope — which pigments are energetically permitted and photometrically sensible — not a prediction.

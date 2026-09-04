# Biosphere.pigment_absorption_peak (computed)

Where the plant pigment's main absorption band (the Qy band) sits —
`photon_flux_peak`, capped at `photosynthesis_type`'s red limit. Around
cool stars, where the true photon peak sits past that limit, the pigment
settles at the reddest wavelength that can still usefully drive
photosynthesis.

A second, fixed band (the Soret band, near 430 nm — porphyrin chemistry
sets it) also exists in the underlying model but isn't exported
separately; only the Qy peak is.

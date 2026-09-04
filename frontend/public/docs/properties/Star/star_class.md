# Star.star_class (computed)

Spectral classification (letter + subclass number, e.g. `G2.9`) from
`temperature` alone, by matching against known class temperature ranges
(O, B, A, F, G, K, M — most to least massive/luminous, each split 0-9,
where 0 is hottest within the class). Sol = G2.9.

Raises `ValueError` if `temperature` falls outside every supported range
— this is what silently broke the whole export when `Star.radius`'s unit
bug made temperature come out at 0.35 K; fixing the underlying bug is
what made this reliably classify again.

The trailing `V` real stars carry (e.g. `G2V`) — meaning "main
sequence" — isn't tracked here; this model assumes every star is on the
main sequence.

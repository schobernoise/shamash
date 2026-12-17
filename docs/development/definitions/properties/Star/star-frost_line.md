---
tags:
title: Star.frost_line (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The distance from the star, in AU, where water ice condensed in its
protoplanetary disk. Inside it, only rock and metal could condense, so rocky
planets formed there. Beyond it, ice added to the solids, and cores grew big
enough to gather gas: the first orbit past the frost line is where a system's
largest gas giant usually sits, with an asteroid belt just inside it.

## How it's computed

$$
d_{\mathrm{frost}} = 2.7\ \mathrm{AU}\,\sqrt{L/L_\odot}
$$

This is Hayashi's optically thin disk, T = 280 K · (r/AU)^−½ · (L/L☉)^¼,
which reaches 170 K, the condensation temperature of water ice, at 2.7 AU
around the Sun (Hayashi 1981, *Prog. Theor. Phys. Suppl.* 70, 35,
[doi:10.1143/PTPS.70.35](https://doi.org/10.1143/PTPS.70.35)). The 2.7 AU and
the 170 K are as quoted by later papers on the snow line, for example
[Lecar et al. 2006](https://arxiv.org/abs/astro-ph/0602217). The original
paper wasn't read for this.

It is the line in the disk where the planets formed, not today's
temperature. Real disks are optically thick and accrete, which moves the line
inwards; Lecar et al. discuss how far. Sol reads 2.7 AU.

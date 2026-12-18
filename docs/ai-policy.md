---
tags:
title: ai-policy
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: false
---
> I am trying to get as much human as possible into this project. **AI-Usage is addictive and the shear speed of developing with it is making me dizzy.** So please forgive any text that sounds like it came out of a marketing agency or any User Experience that feels like a machine came up with it.

Every page in this documentation that has been written by AI due to to time/energy restraints has been marked by a badge near the title. Most of the time you notice it instantly, anyways. 

## [[shamash-core]]

Up until v0.0.3 I coded by hand. The architecture is my design and I am proud of it. Claude is not making any architectural decisions and uses my structure. 

[[shamash-orogen]]

Is soley written by claude as a means of separating heuristic algorithms (the ones that are used for generation, rather than for scientific calculation) from the physical model. The algorithms are based on scientifc research, though.

[[shamash-server]]

This is a mere wrapper for the core-cli, also written by claude.

[[shamash-desktop]]

All of the user-interface, the graphics, the UX and most of the wording is my design. Claude writes the angular code and packages the electron app.

[[naturedynamics]]

I forked this library by hand from fphysics, an archived python physics library (2024) and extended it. After introducing the CIE 1931 Color Space conversion for the Plant colors I started using claude to extend it as well.


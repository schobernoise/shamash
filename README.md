<p align="center">
<img src="desktop/public/logo.png" alt="shamash" width="240">
<h2  align="center">Physically accurate worldbuilding.</h2>
<p  align="center">
<img  src="desktop/screenshots/01_sigma_sol_foundation.png" alt="shamash" width="800">
</p>
</p>


> A toolbox for building a physically modelled world: stars, planets, moons and their atmospheres, then the planet's plates, terrain, climate, rivers and cities, mapped in Inkscape, QGIS and Blender. A lot of these calculations are rather educated guesses than well-founded scientific principals, but they all have their foundation in recent scientific discoveries and laws of nature.

Based on the great [Artifexian](https://www.artifexian.com/)'s Work "The Worldsmith" I wanted to continue his journey.

## About

Ok, look. This project comes from my heart and I am very greatful that this was able to happen. My worldbuilding travels started in 2019, manifesting as something completely different, now finally becoming the tool that they were supposed to be. **I am using Claude a lot to build it these days.** And I don't think I would have come this far without it. Tinkering with a script for days is fun at first. But I have a life as well, still.

The initial idea was to see if I can create a language. But without climate and topography it didn't seem plausible to argue about _why_ a language sounds like it sounds. It needs facts! Since then I learned programming, became a programmer, became a scientific researcher, studied four semesters of geology and am now studying geography. The goal was never to have something _finished_. The goal is to learn about the universe and how our world works.

Worldbuilding is an incredibly complex process. This application will never aim at calculating EVERYTHING, you know. I know some of you (including me) have those thoughts and it is only natural to desire a feeling of absolute control over reality. Understanding, caluclating, quantifiying everything to the smallest detail. But look into yourself. The motivation will most likely be fear, or some derivation of it. You are afraid to not be able to hold the world you are building in the palm of your hand.

But the very thing you are seeking to do - describing a reality by natural laws - is something we humans perfected since 300.000 years by immitating our natural surroundings (impressions), using them to express our feelings, pain and pleasure (expressions). This enables you to describe your newly formed reality in a way far more complex than any table of figures can. **Put your world into writing and drawing rather than a table, so other humans can comprehend what you are creating.**

So you should use this tool as a basis to argue _why_ something is where, but not as a complete world-generation tool.

| Directory             | Package                                                                    | Description                                                   |
| --------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------- |
| [`core/`](core)       | [shamash-core](https://pypi.org/project/shamash-core/)                     | the engine and the `shamash` CLI                              |
| [`orogen/`](orogen)   | [shamash-orogen](https://pypi.org/project/shamash-orogen/)                 | terrain, climate, hydrology and network algorithms core calls |
| [`server/`](server)   | Docker image                                                               | the HTTP API, serving desktop's interface in a browser        |
| [`desktop/`](desktop) | AppImage on [Releases](https://codeberg.org/schobernoise/shamash/releases) | the app: Σ for the world's parameters, φ for its maps         |

The physics formulas live in [naturedynamics](https://codeberg.org/schobernoise/naturedynamics), a forked and greatly extended physics library.

## Releases

Tags name the package they release: `core-v2026.6.0`, `orogen-v0.3.0`, `server-v2026.3.0`, `desktop-v0.1.0`, `web-v2026.3.1`. A plain `v` tag, `v0.1.0` to `v0.3.0`, released the executables of the discontinued `gui/` (removed on 2026-11-20; its history is in git).

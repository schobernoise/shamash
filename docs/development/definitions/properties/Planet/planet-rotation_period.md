---
tags:
title: Planet.rotation_period
cover:
draft: false
updated: 2026-12-28T21:00:00
ai-written: true
---
Length of the planet's day — the time for one full rotation about its
axis. From the original spreadsheet: habitable Earth-like planets should
have days between roughly 6 and 48 hours. Earth = 23.9345 hours (a
sidereal day, not the 24-hour solar day).

## How it's used here

Together with the orbit it gives [[planet-days_per_year|days_per_year]].

`rotation_period` feeds `magnetic_moment` (via the core's angular
velocity, `2π / rotation_period`) when a core is modelled — a faster spin
drives a stronger dynamo, all else equal.

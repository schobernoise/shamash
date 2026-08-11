# Mushkhushshu

> The mušḫuššu (𒈲𒍽; formerly also read as sirrušu or sirrush) or mushkhushshu (Akkadian pronunciation: [muʃˈχuʃ.ʃum]) is a creature from ancient Mesopotamian mythology. A mythological hybrid, it is a scaly animal with hind legs resembling the talons of an eagle, lion-like forelimbs, a long neck and tail, two horns on its head, a snake-like tongue, and a crest. The mušḫuššu most famously appears on the Ishtar Gate of the city of Babylon, dating to the sixth century BCE.
>
> > https://en.wikipedia.org/wiki/Mu%C5%A1%E1%B8%ABu%C5%A1%C5%A1u

This aims to be a physically accurate-ish worldcreator. A lot of these calculations are stil highly speculative,
but have their foundation in recent scientific discoveries and fundamental concepts of nature.

## Releases

### v2026.0.3 (Not Released

- [ ] Refactor and Introduce Atmospheric model
  - Maybe even in naturedynamics, taking atmospheric models from omniastro
- [ ] Introduce Plant Color and Biosphere Module
  - Based on Star and Atmosphere
- [ ] Geomagnetic Dynamics/ Solarmagnetic Dynamics
- [ ] Make Apparent Brightness, etc a function that can be calculated at any given point of the orbit.
- [ ] Make Habitability not true or false but a probability scale, taking into account:
  - Class of the Star and Brightness
  - Calculation Method relative habitability to how far the planet is away
- [ ] Add Habitable Zone Shift Factor for planets, to shift habitable zone bonds,
  - regarding how many greenhouse gases exist
  - Axial Tilt
  - Orbital Period++
- [ ] Introduce cli verbs capability
  - [ ] `world create`
    - [ ] `orbits <star/planet_id> <resonanz_ratio>`
      - if no orbits yet: create without further questions
      - if one orbit:
        - warning! Use this as first orbit or wipe and recreate as first orbit with same id?
      - if multiple orbits:
        - warning! Multiple Orbits exist already. Should orbits be added or existing regenerated, reusing ids?
- [ ] Add LSol as Unit for Luminosity
- [ ] Change ASol to AU

### v2026.0.2

Settled on name for project: Mushkhushshu.

- [x] Rename Project
- [x] Refactor export/import handling
  - do not use pprint, but format in cli as well
  - use flag for cli dump
- [x] Unify Units handling, refactor bad claude code
  - Every function should have their units as metadata with them - decorators?
  - Distances in space are AU/Parsecs/Lightyears
- [x] Fix main_star_apparent_size=<error: division by zero>
- [x] Improve logging
  - [x] Add a flag to write to a log file
- [x] Star Class Calculation
- [x] Add Star Classes as Enums, maybe directly into naturedynamics
- [x] Fix Hillsphere Calculation and Inner/Outer Moon Zone Error
- [x] Also push naturedynamics when pushing worldcreator
  - Release Versioning and Cycle ?
- [x] Add Horizon Distance
- [x] Add proper error handling
- [x] Add a flag to init a new world yaml file
  - `world init new_world`
- [x] Add Flag to point to yaml world file
- [x] Make color calculation refined and add Hexcolor support

### v2026.0.1

Finally, first working version finished, mushkhushshu.

## Notes

```python
class Planet(Enum):
     MERCURY = (3.303e+23, 2.4397e6)
     VENUS   = (4.869e+24, 6.0518e6)
     EARTH   = (5.976e+24, 6.37814e6)
     MARS    = (6.421e+23, 3.3972e6)
     JUPITER = (1.9e+27,   7.1492e7)
     SATURN  = (5.688e+26, 6.0268e7)
     URANUS  = (8.686e+25, 2.5559e7)
     NEPTUNE = (1.024e+26, 2.4746e7)
     def __init__(self, mass, radius):
         self.mass = mass       # in kilograms
         self.radius = radius   # in meters
     @property
     def surface_gravity(self):
         # universal gravitational constant  (m3 kg-1 s-2)
         G = 6.67300E-11
         return G * self.mass / (self.radius * self.radius)

>>> Planet.EARTH.value
(5.976e+24, 6378140.0)
>>> Planet.EARTH.surface_gravity
9.802652743337129
```

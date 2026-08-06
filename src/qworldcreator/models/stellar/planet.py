from dataclasses import dataclass, field
from qworldcreator.models.planetary.athmosphere import Atmosphere
from qworldcreator.naturedynamics.naturedynamics.astrophysics import planetary,tidal
from qworldcreator.models.god import god

@dataclass(kw_only=True)
class Planet:
    albedo_bond: float
    greenhouse_effect: float
    height_observer: float
    rotation_period: float
    subsolar_longitude: float

    parent_star: str
    parent_orbit: str
    moons: list[str] = field(default_factory=list)
    # atmosphere: str = field(default_factory=str)
    orbits: str = field(default_factory=str)
    
    @property
    def radius(self) -> float:
        pass
    
    @property
    def gravity(self) -> float:
        pass

    @property
    def escape_velocity(self) -> float:
        pass

    @property
    def surface_gravity(self) -> float:
        pass
    
    # TODO should take into account orbit in habitable zone,
    # atmospheric composition
    # 
    @property
    def habitable(self -> bool:
        pass

    @property
    def main_star_apparent_size(self) -> float:
        return god.summons(self.parent_star).apparent_size(_id)

    @property
    def main_star_apparent_brightness(self) -> float:
        return god.summons(self.parent_star).apparent_brightness(_id)

    @property
    def main_star_apparent_magnitude(self) -> float:
        return god.summons(self.parent_star).apparent_magnitude(_id)

    @property
    def main_star_tidal_forces(self) -> tuple[float]:
        _star = god.summons(self.parent_star)
        _orbit = god.summons(self.parent_orbit)
        min_tidal_force = tidal.tidal_force(_star.mass,self.mass,_orbit.self.radius, _orbit.aphelion_distance)
        max_tidal_force = tidal.tidal_force(_star.mass,self.mass,_orbit.self.radius, _orbit.perihelion_distance)
        return (min_tidal_forces,max_tidal_forces)

    # TODO Take into account tidal forces of parent star
    # and tidal forces of all moons combined

    @property
    def max_total_tidal_forces(self):        
        max_force = main_star_tidal_forces[1]
        _moons = []
        for moon_id in moons:
            max_force += god.summons(moon_id).main_planet_tidal_forces[1]
        return max_force
        



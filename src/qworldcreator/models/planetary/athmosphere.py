from dataclasses import field


@dataclass
class Atmosphere:
    parent_moon_planet: str = field(default_factory=str)
    composition: dict = field(default_factory=dict)

    @property
    def atm_molar_mass(self) -> float:
        pass

    @property
    def specific_gas_constant(self) -> float:
        pass

    @property
    def surface_density(self) -> float:
        pass

    @property
    def probe_temperature(self) -> float:
        pass

    @property
    def probe_pressure(self) -> float:
        pass

    @property
    def probe_density(self) -> float:
        pass

    @property
    def sound_speed(self) -> float:
        pass

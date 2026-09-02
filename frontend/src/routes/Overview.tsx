/**
 * The headline tab: the numbers you check first, from every entity at once.
 *
 * Curated rather than generated -- every other tab shows a type exhaustively,
 * so this one earns its place only by choosing. The choices are the values a
 * change is most likely to move: the star's classification, the planet's
 * surface conditions, the habitability score and its limiting factor.
 */
import { useWorld } from "../state/WorldContext";
import { ReadRow, ScoreRow } from "../components/values";
import { OrbitDiagram } from "../components/OrbitDiagram";
import { ErrorBanner } from "../components/ErrorBanner";
import type { Entity } from "../api/types";
import { isColorPair } from "../api/types";

function Headline({
  entity,
  keys,
  title,
}: {
  entity: Entity | undefined;
  keys: string[];
  title: string;
}) {
  if (!entity) return null;
  const unavailable = entity._unavailable ?? {};
  return (
    <section className="panel">
      <header>
        <span className="type">{title}</span>
        <span className="id">{entity.id}</span>
      </header>
      <div className="rows">
        {keys.map((key) =>
          key === "habitability" || key === "photon_availability" ? (
            <ScoreRow key={key} name={key} value={entity[key]} />
          ) : (
            <ReadRow
              key={key}
              name={key}
              value={entity[key]}
              computed
              unavailable={unavailable[key]}
            />
          ),
        )}
      </div>
    </section>
  );
}

/** A big swatch is the honest way to show a colour that a whole modelling
 *  pipeline exists to produce. */
function ColorCard({ entity, keyName, title }: { entity: Entity | undefined; keyName: string; title: string }) {
  const value = entity?.[keyName];
  if (!isColorPair(value)) return null;
  return (
    <section className="panel">
      <header>
        <span className="type">{title}</span>
        <span className="id">{entity?.id}</span>
      </header>
      <div style={{ display: "flex", alignItems: "stretch", gap: 0 }}>
        <div style={{ background: value[1], width: 84, minHeight: 62 }} />
        <div className="rows" style={{ flex: 1 }}>
          <ReadRow name={keyName} value={value} computed />
          <ReadRow name="rgb" value={value[0]} computed />
        </div>
      </div>
    </section>
  );
}

export function Overview() {
  const { byType, byId, entities } = useWorld();
  const star = byType.get("Star")?.[0];
  const planet = byType.get("Planet")?.[0];
  const moon = byType.get("Moon")?.[0];
  const atmosphere = byType.get("Atmosphere")?.[0];
  const biosphere = byType.get("Biosphere")?.[0];
  const magnetosphere = byType.get("Magnetosphere")?.[0];
  const orbits = byType.get("Orbit") ?? [];

  const occupantOf = (orbitId: string) =>
    [...byId.values()].find((entity) => entity.parent_orbit === orbitId);

  return (
    <>
      <ErrorBanner />
      <div className="grid">
        <Headline
          title="Star"
          entity={star}
          keys={[
            "star_class",
            "temperature",
            "radius",
            "density",
            "luminosity",
            "magnitude",
            "habitable_zone",
            "max_age",
            "star_supports_earthlike_life",
          ]}
        />
        <ColorCard entity={star} keyName="star_color" title="Starlight" />
        <Headline
          title="Planet"
          entity={planet}
          keys={[
            "radius",
            "gravity",
            "surface_gravity",
            "escape_velocity",
            "surface_temperature",
            "main_star_apparent_size",
            "main_star_apparent_magnitude",
            "habitability",
            "habitability_limiting_factor",
            "habitability_factors",
          ]}
        />
        <Headline
          title="Atmosphere"
          entity={atmosphere}
          keys={[
            "temperature",
            "atmospheric_density",
            "atm_molar_mass",
            "sound_speed",
            "specific_gas_constant",
            "nitrogen",
          ]}
        />
        <ColorCard entity={biosphere} keyName="plant_color" title="Biosphere" />
        <Headline
          title="Biosphere"
          entity={biosphere}
          keys={[
            "photon_availability",
            "photon_flux_peak",
            "pigment_absorption_peak",
            "red_edge_wavelength",
          ]}
        />
        <Headline
          title="Magnetosphere"
          entity={magnetosphere}
          keys={[
            "shielded",
            "magnetopause_standoff",
            "bow_shock_distance",
            "magnetosheath_thickness",
            "magnetotail_length",
            "stellar_wind_pressure",
          ]}
        />
        <Headline
          title="Moon"
          entity={moon}
          keys={[
            "radius",
            "escape_velocity",
            "stable",
            "habitability",
            "habitability_limiting_factor",
            "tidal_force",
            "absolute_magnitude",
          ]}
        />
      </div>

      <div className="section-label" style={{ margin: "12px 0 8px", border: 0 }}>
        orbits
      </div>
      <div className="grid wide">
        {orbits.map((orbit) => (
          <section className="panel" key={orbit.id}>
            <header>
              <span className="type">Orbit</span>
              <span className="id">{orbit.id}</span>
            </header>
            <OrbitDiagram
              orbit={orbit}
              parent={
                typeof orbit.parent_celestial_object === "string"
                  ? byId.get(orbit.parent_celestial_object)
                  : undefined
              }
              body={occupantOf(orbit.id)}
              entities={entities}
            />
          </section>
        ))}
      </div>
    </>
  );
}

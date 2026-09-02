/**
 * The one place a failure is explained.
 *
 * The dividing line the API draws is worth keeping visible: a 422 is about the
 * world that was submitted and names the entity and field, so it is the user's
 * to fix; a 5xx is about the deployment and names nothing, because the message
 * may mention a path or a world that is not theirs.
 */
import { useWorld } from "../state/WorldContext";

export function ErrorBanner() {
  const { error, stale } = useWorld();
  if (!error) return null;

  const entity = typeof error.details.entity_id === "string" ? error.details.entity_id : null;
  const field = typeof error.details.field === "string" ? error.details.field : null;
  const missing = Array.isArray(error.details.missing)
    ? (error.details.missing as string[])
    : null;

  return (
    <div className="banner">
      <span className="code">
        {error.status} {error.code}
      </span>
      {error.message}
      {error.isServerFault ? null : (
        <div style={{ color: "var(--fg-dim)", marginTop: 4 }}>
          {entity ? `entity ${entity}` : null}
          {field ? ` · field ${field}` : null}
          {missing ? ` · missing ${missing.join(", ")}` : null}
          {stale
            ? " · showing the last world that computed; the highlighted field is the one to fix"
            : null}
        </div>
      )}
    </div>
  );
}

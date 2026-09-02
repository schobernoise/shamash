/**
 * The system, full width, with everything else out of the way.
 */
import { useWorld } from "../state/WorldContext";
import { SystemView } from "../components/SystemView";
import { ErrorBanner } from "../components/ErrorBanner";

export function LiveView() {
  const { entities } = useWorld();
  return (
    <div className="liveview">
      <ErrorBanner />
      <SystemView entities={entities} />
    </div>
  );
}

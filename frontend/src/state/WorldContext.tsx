/**
 * One computed world per screen, shared by every tab and the status bar.
 *
 * The query itself is deduplicated by TanStack Query, but the debounce is
 * local state -- calling `useComputedWorld()` in five places would run five
 * independent debounce timers against the same draft. Hoisting it here means
 * one timer, one round trip, one snapshot.
 */
import { createContext, useContext } from "react";
import type { ReactNode } from "react";
import type { ComputedWorld } from "./useWorld";
import { useComputedWorld } from "./useWorld";

const WorldContext = createContext<ComputedWorld | null>(null);

export function WorldProvider({ children }: { children: ReactNode }) {
  const world = useComputedWorld();
  return <WorldContext.Provider value={world}>{children}</WorldContext.Provider>;
}

export function useWorld(): ComputedWorld {
  const value = useContext(WorldContext);
  if (!value) throw new Error("useWorld outside WorldProvider");
  return value;
}

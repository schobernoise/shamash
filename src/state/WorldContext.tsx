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

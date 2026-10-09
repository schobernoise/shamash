import { useEffect, useRef, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import type { Entity, Envelope } from "../api/types";
import { computeWorld, fetchDefaultWorld } from "../api/client";
import type { ApiError } from "../api/client";
import { useDraft } from "./store";

export const DEBOUNCE_MS = 120;

export function useDebounced<T>(value: T, ms = DEBOUNCE_MS): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), ms);
    return () => clearTimeout(timer);
  }, [value, ms]);
  return settled;
}

export function useSeed() {
  const seed = useDraft((s) => s.seed);
  const draft = useDraft((s) => s.draft);
  const query = useQuery({
    queryKey: ["default-world"],
    queryFn: () => fetchDefaultWorld(true),
    staleTime: Infinity,
    retry: false,
  });

  useEffect(() => {
    if (query.data && !draft) seed(query.data);
  }, [query.data, draft, seed]);

  return { loading: query.isLoading, error: query.error as ApiError | null };
}

export interface ComputedWorld {
  snapshot: Envelope | undefined;
  roundTripMs: number | null;
  entities: Entity[];
  byId: Map<string, Entity>;
  byType: Map<string, Entity[]>;
  error: ApiError | null;
  errorKeys: ReadonlySet<string>;
  stale: boolean;
  computing: boolean;
  pending: boolean;
}

export function useComputedWorld(): ComputedWorld {
  const draft = useDraft((s) => s.draft);
  const diagnostics = useDraft((s) => s.diagnostics);
  const debounced = useDebounced(draft);
  const pending = draft !== debounced;

  const key = debounced ? JSON.stringify(debounced) : "";
  const query = useQuery({
    queryKey: ["world", key, diagnostics],
    queryFn: async () => {
      const started = performance.now();
      const envelope = await computeWorld(debounced as Envelope, diagnostics);
      return { envelope, ms: performance.now() - started };
    },
    enabled: debounced !== null,
    placeholderData: keepPreviousData,
    staleTime: Infinity,
    retry: false,
    gcTime: 60_000,
  });

  const lastGood = useRef<Envelope | undefined>(undefined);
  if (query.data) lastGood.current = query.data.envelope;

  const envelope = query.data?.envelope ?? lastGood.current;
  const error = (query.error as ApiError) ?? null;
  const entities = envelope?.world.entities ?? [];
  const byId = new Map(entities.map((e) => [e.id, e]));
  const byType = new Map<string, Entity[]>();
  for (const entity of entities) {
    const list = byType.get(entity.type);
    if (list) list.push(entity);
    else byType.set(entity.type, [entity]);
  }

  return {
    snapshot: envelope,
    roundTripMs: query.data?.ms ?? null,
    errorKeys: highlightKeys(error, debounced),
    stale: error !== null && envelope !== undefined,
    entities,
    byId,
    byType,
    error,
    computing: query.isFetching,
    pending,
  };
}

function highlightKeys(
  error: ApiError | null,
  draft: Envelope | null,
): ReadonlySet<string> {
  if (!error) return new Set();
  const keys = new Set(error.fieldKeys);
  const missing = error.details.entity_id;
  if (typeof missing === "string" && draft) {
    for (const entity of draft.world.entities) {
      if (entity.id === missing) continue;
      for (const [key, value] of Object.entries(entity)) {
        if (value === missing) keys.add(`${entity.id}.${key}`);
      }
    }
  }
  return keys;
}

export function useFlash(text: string, ms = 700): boolean {
  const previous = useRef(text);
  const [flashing, setFlashing] = useState(false);

  useEffect(() => {
    if (previous.current === text) return;
    previous.current = text;
    setFlashing(true);
    const timer = setTimeout(() => setFlashing(false), ms);
    return () => clearTimeout(timer);
  }, [text, ms]);

  return flashing;
}

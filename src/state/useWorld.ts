/**
 * The round trip.
 *
 * A full seed-world compute measures ~18 ms server-side and 7.7 KB of JSON,
 * which is what makes the naive architecture the right one: every edit
 * debounces into one POST and the whole snapshot is replaced. There is no
 * client-side physics and no incremental invalidation, because the reactive
 * graph already exists on the server -- `god.summons()` plus lazy
 * `@property` *is* one.
 *
 * `keepPreviousData` is the load-bearing option. Without it every keystroke
 * blanks the interface to a loading state and the "watch it all update" effect
 * becomes a flicker; with it the previous numbers stay on screen until the new
 * ones land, and a ~30 ms round trip reads as instant.
 */
import { useEffect, useRef, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import type { Entity, Envelope } from "../api/types";
import { computeWorld, fetchDefaultWorld } from "../api/client";
import type { ApiError } from "../api/client";
import { useDraft } from "./store";

/** ~120 ms: long enough that a typed number is one request rather than five,
 *  short enough that it still reads as immediate. */
export const DEBOUNCE_MS = 120;

export function useDebounced<T>(value: T, ms = DEBOUNCE_MS): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), ms);
    return () => clearTimeout(timer);
  }, [value, ms]);
  return settled;
}

/** Fetch the packaged seed world once and seed the draft from it. */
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
  /** Wall-clock round trip of the last compute, in ms. Server-side the work
   *  is ~18 ms; the rest is transport and JSON. Shown because "is this fast
   *  enough to feel live" is the question the whole design rests on. */
  roundTripMs: number | null;
  entities: Entity[];
  byId: Map<string, Entity>;
  byType: Map<string, Entity[]>;
  error: ApiError | null;
  /** `entityId.field` keys to highlight: the ones the API named, plus any
   *  draft field whose value *is* the id it could not resolve. */
  errorKeys: ReadonlySet<string>;
  /** True when the entities on screen are from before the current error. */
  stale: boolean;
  /** A request is in flight. The previous snapshot is still on screen. */
  computing: boolean;
  /** An edit has been made but not yet sent. */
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
    // A world the API called unreadable will be unreadable the second time
    // too. Retrying would just delay the 422 the user needs to see.
    retry: false,
    gcTime: 60_000,
  });

  // `keepPreviousData` only holds the previous result while a request is in
  // flight; on an *error* TanStack Query drops `data` entirely. That would
  // blank the whole interface on one mistyped id, which is the opposite of
  // what this app is for -- the failure should be legible *against* the world
  // that still works. So the last successful envelope is kept here.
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

/**
 * Which fields to mark as the cause of an error.
 *
 * `EntityDoesNotExistError` names the id it could not find, which is the id
 * that is *missing* -- not the field that referred to it, and that field is
 * the only thing the user can actually fix. So the draft is scanned for
 * whatever points at the missing id.
 */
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

/**
 * Flash a cell whose *displayed text* changed.
 *
 * Comparing the rendered string rather than the value is deliberate: every
 * response deconstructs into fresh objects, so identity comparison flashes
 * everything on every compute, and a deep compare would flash on a change in
 * the sixteenth significant figure that the cell does not even show. What the
 * user should see highlighted is what visibly changed.
 */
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

/**
 * The draft world -- everything a request may set.
 *
 * Two worlds exist in this app and conflating them is the one mistake that
 * would break it: the **draft** is what the user edits and what gets POSTed,
 * the **snapshot** is what comes back computed. The snapshot never overwrites
 * the draft (that would be a feedback loop), and the draft never carries a
 * computed value (that would put a stale number in front of the user, and the
 * loader would ignore it anyway -- `_build_entity` filters incoming keys
 * against `dataclasses.fields(cls)`).
 */
import { create } from "zustand";
import type { Entity, Envelope, Quantity } from "../api/types";
import { isQuantity } from "../api/types";
import { computedOf, fieldsOf } from "../api/generated/entities";

/**
 * Reduce a computed world to just its settable fields.
 *
 * The API round-trips: a computed response can be posted straight back, and
 * the extra keys are ignored. But keeping them would mean showing the user an
 * "input" panel full of things they cannot change, so the generated schema is
 * used to keep only what `fields` declares.
 */
export function toDraft(envelope: Envelope): Envelope {
  return {
    world: {
      ...envelope.world,
      entities: envelope.world.entities.map((entity) => {
        const names = new Set(fieldsOf(entity.type).map((f) => f.name));
        const next: Entity = { type: entity.type, id: entity.id };
        for (const [key, value] of Object.entries(entity)) {
          if (names.has(key)) next[key] = value;
        }
        return next;
      }),
    },
  };
}

/** Every key a response carries that a request cannot set. */
export function computedNames(type: string): string[] {
  return computedOf(type).map((c) => c.name);
}

interface DraftState {
  draft: Envelope | null;
  /** Ask the API to report the properties it could not compute. On by
   *  default: without it a property that raises is silently omitted and the
   *  matrix shows a confidently blank cell. */
  diagnostics: boolean;
  /** Set while an edit is typed but not yet sent, so the status bar can say
   *  "pending" rather than looking idle. */
  seed(envelope: Envelope): void;
  setField(entityId: string, key: string, value: unknown): void;
  setQuantity(entityId: string, key: string, value: number): void;
  setListItem(entityId: string, key: string, index: number, value: number): void;
  setMapEntry(entityId: string, key: string, mapKey: string, value: number): void;
  setDiagnostics(on: boolean): void;
  replace(envelope: Envelope): void;
  /** Append a brand-new entity to the draft. The creation dialogs are the
   *  only callers -- everything else patches an entity that already
   *  exists. `entity` is already draft-shaped (no computed keys), since it
   *  was built from `fieldsOf`/`requiredFields` rather than round-tripped
   *  through the API. */
  addEntity(entity: Entity): void;
}

function patchEntity(
  draft: Envelope,
  entityId: string,
  patch: (entity: Entity) => Entity,
): Envelope {
  return {
    world: {
      ...draft.world,
      entities: draft.world.entities.map((e) =>
        e.id === entityId ? patch(e) : e,
      ),
    },
  };
}

export const useDraft = create<DraftState>((set) => ({
  draft: null,
  diagnostics: true,

  seed: (envelope) => set({ draft: toDraft(envelope) }),

  replace: (envelope) => set({ draft: toDraft(envelope) }),

  setDiagnostics: (on) => set({ diagnostics: on }),

  setField: (entityId, key, value) =>
    set((s) =>
      s.draft
        ? {
            draft: patchEntity(s.draft, entityId, (e) => ({
              ...e,
              [key]: value as Entity[string],
            })),
          }
        : s,
    ),

  // Editing a quantity changes the number and keeps the unit the response came
  // back in. The API converts to SI on the way in, so the unit only has to
  // stay dimensionally right -- and it already is.
  setQuantity: (entityId, key, value) =>
    set((s) =>
      s.draft
        ? {
            draft: patchEntity(s.draft, entityId, (e) => {
              const current = e[key];
              const next: Quantity = isQuantity(current)
                ? { value, unit: current.unit }
                : { value, unit: "" };
              return { ...e, [key]: next };
            }),
          }
        : s,
    ),

  setListItem: (entityId, key, index, value) =>
    set((s) =>
      s.draft
        ? {
            draft: patchEntity(s.draft, entityId, (e) => {
              const current = e[key];
              const list = Array.isArray(current) ? [...current] : [];
              list[index] = value;
              return { ...e, [key]: list };
            }),
          }
        : s,
    ),

  addEntity: (entity) =>
    set((s) =>
      s.draft
        ? {
            draft: {
              world: {
                ...s.draft.world,
                entities: [...s.draft.world.entities, entity],
              },
            },
          }
        : s,
    ),

  setMapEntry: (entityId, key, mapKey, value) =>
    set((s) =>
      s.draft
        ? {
            draft: patchEntity(s.draft, entityId, (e) => {
              const current = e[key];
              const map =
                typeof current === "object" && current !== null && !Array.isArray(current)
                  ? { ...(current as Record<string, unknown>) }
                  : {};
              map[mapKey] = value;
              return { ...e, [key]: map };
            }),
          }
        : s,
    ),
}));

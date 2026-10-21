import { create } from "zustand";
import type { Entity, Envelope, Quantity } from "../api/types";
import { isQuantity } from "../api/types";
import { computedOf, fieldsOf } from "../api/generated/entities";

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

export function computedNames(type: string): string[] {
  return computedOf(type).map((c) => c.name);
}

interface DraftState {
  draft: Envelope | null;
  diagnostics: boolean;
  seed(envelope: Envelope): void;
  setField(entityId: string, key: string, value: unknown): void;
  setQuantity(entityId: string, key: string, value: number): void;
  setListItem(entityId: string, key: string, index: number, value: number): void;
  setMapEntry(entityId: string, key: string, mapKey: string, value: number): void;
  setDiagnostics(on: boolean): void;
  replace(envelope: Envelope): void;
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

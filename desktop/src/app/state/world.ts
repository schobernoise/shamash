import { Injectable, computed, effect, linkedSignal, resource, signal } from "@angular/core";
import {
  addLocalGroup,
  ApiError,
  computeWorld,
  computeWorldAsYaml,
  createEntity,
  deleteEntity,
  fetchDefaultWorld,
  yamlToEnvelope,
  type CreateEntityParams,
} from "@src/api/client";
import type { Entity, EntityValue, Envelope } from "@src/api/types";
import { fieldsOf } from "@src/api/generated/entities";

// Edits of the same fields closer together than this are one history step
// (typing a number); a press of the pointer is one step however long it lasts.
const MERGE_MS = 1000;

// One parameter change, for the History popover and ctrl+z (round 0.3).
// Session only; created and removed objects are not changes.
export interface Change {
  id: number;
  at: Date;
  entityId: string;
  before: Fields;
  after: Fields;
}

export interface Lock {
  entityId: string;
  field: "radius" | "surface_gravity";
}

export type Fields = Record<string, EntityValue | undefined>;

export function toDraft(envelope: Envelope): Envelope {
  const entities = envelope.world.entities.map((entity) => {
    const names = new Set(fieldsOf(entity.type).map((f) => f.name));
    const draft: Entity = { type: entity.type, id: entity.id };
    for (const [key, value] of Object.entries(entity)) {
      if (names.has(key)) draft[key] = value;
    }
    return draft;
  });
  return { world: { ...envelope.world, entities } };
}

@Injectable({ providedIn: "root" })
export class WorldState {
  readonly draft = signal<Envelope | null>(null);
  readonly selectedId = signal<string | null>(null);
  readonly systemId = signal<string | null>(null);
  readonly failure = signal<Error | null>(null);
  readonly lock = signal<Lock | null>(null);

  /** Oldest first. */
  readonly history = signal<Change[]>([]);
  /** Undone changes, the next to redo last. Cleared by a new edit. */
  readonly undone = signal<Change[]>([]);
  private nextChange = 1;

  private readonly settled = signal<Envelope | null>(null);
  private press: { change: number | null } | null = null;

  private readonly compute = resource({
    params: () => this.settled() ?? undefined,
    loader: ({ params }) => computeWorld(params, true, true),
  });
  private readonly seedWorld = resource({ loader: () => fetchDefaultWorld(false) });

  constructor() {
    effect(() => {
      if (!this.compute.isLoading()) this.settled.set(this.draft());
    });
  }

  readonly snapshot = linkedSignal<Envelope | undefined, Envelope | undefined>({
    source: () => (this.compute.hasValue() ? this.compute.value() : undefined),
    computation: (next, previous) => next ?? previous?.value,
  });
  readonly computing = computed(() => this.compute.isLoading());
  readonly error = computed(() => (this.compute.error() as ApiError | undefined) ?? this.failure());
  readonly errorKeys = computed(() => {
    const error = this.error();
    if (!(error instanceof ApiError)) return new Set<string>();
    const keys = new Set(error.fieldKeys);
    const missing = error.details["entity_id"];
    for (const entity of this.draft()?.world.entities ?? []) {
      for (const [key, value] of Object.entries(entity)) {
        if (value === missing && entity.id !== missing) keys.add(`${entity.id}.${key}`);
      }
    }
    return keys;
  });
  readonly entities = computed(() => this.snapshot()?.world.entities ?? []);
  readonly byId = computed(() => new Map(this.entities().map((e) => [e.id, e])));
  readonly selected = computed(() => this.byId().get(this.selectedId() ?? ""));
  readonly stars = computed(() => this.entities().filter((e) => e.type === "Star"));
  readonly activeStar = computed((): Entity | undefined => this.stars().find((e) => e.id === this.systemId()) ?? this.stars()[0]);
  private readonly seedEntities = computed(() =>
    this.seedWorld.hasValue() ? toDraft(this.seedWorld.value()).world.entities : [],
  );

  seedFor(type: string, parentType: string | null): Entity | undefined {
    const entities = this.seedEntities();
    const typeOf = new Map(entities.map((e) => [e.id, e.type]));
    const parentsOf = (entity: Entity) =>
      fieldsOf(type).filter((f) => f.parents).map((f) => typeOf.get(String(entity[f.name])));
    const candidates = entities.filter((e) => e.type === type);
    return candidates.find((e) => parentType !== null && parentsOf(e).includes(parentType)) ?? candidates[0];
  }

  loadDefault(): Promise<void> {
    return this.load(fetchDefaultWorld(true));
  }

  loadYaml(text: string): Promise<void> {
    return this.load(
      yamlToEnvelope(text).then((envelope) => {
        this.lock.set(null);
        return envelope;
      }),
    );
  }

  saveAsYaml(): Promise<string> {
    const draft = this.draft();
    if (!draft) return Promise.reject(new Error("no world loaded"));
    return computeWorldAsYaml(draft);
  }

  pressed(): void {
    this.press = { change: null };
  }

  released(): void {
    this.press = null;
  }

  edit(entityId: string, after: Fields, into?: number | null): number | null {
    const entity = this.draftEntity(entityId);
    const before = Object.fromEntries(Object.keys(after).map((key) => [key, entity?.[key]]));
    const at = new Date();
    let changed: number | null = null;
    this.history.update((list) => {
      const last = list.at(-1);
      if (last && this.continues(last, entityId, after, at, into)) {
        changed = last.id;
        const merged = { ...last, at, after };
        return same(merged.before, after) ? list.slice(0, -1) : [...list.slice(0, -1), merged];
      }
      if (same(before, after)) return list;
      const change = { id: this.nextChange++, at, entityId, before, after };
      changed = change.id;
      if (this.press && into === undefined) this.press.change = change.id;
      return [...list, change];
    });
    this.undone.set([]);
    this.apply(entityId, after);
    return changed;
  }

  private continues(last: Change, entityId: string, fields: Fields, at: Date, into?: number | null): boolean {
    if (last.entityId !== entityId || !same(Object.keys(last.after), Object.keys(fields))) return false;
    if (into !== undefined) return last.id === into;
    return this.press ? last.id === this.press.change : at.getTime() - last.at.getTime() < MERGE_MS;
  }

  /** Undo the newest change. */
  undo(): void {
    const last = this.history().at(-1);
    if (last) this.revert(last.id);
  }

  /** Redo the change undone last. */
  redo(): void {
    const next = this.undone().at(-1);
    if (!next) return;
    this.undone.update((list) => list.slice(0, -1));
    this.history.update((list) => [...list, next]);
    this.apply(next.entityId, next.after);
  }

  /** Back to just before change `id`: it and every later change are undone. */
  revert(id: number): void {
    const list = this.history();
    const from = list.findIndex((change) => change.id === id);
    if (from < 0) return;
    const undoing = list.slice(from).reverse();
    this.history.set(list.slice(0, from));
    this.undone.update((stack) => [...stack, ...undoing]);
    for (const change of undoing) this.apply(change.entityId, change.before);
  }

  private apply(entityId: string, fields: Fields): void {
    this.draft.update((draft) => draft && {
      world: {
        ...draft.world,
        entities: draft.world.entities.map((e) => (e.id === entityId ? withFields(e, fields) : e)),
      },
    });
  }

  async create(params: CreateEntityParams): Promise<void> {
    const draft = this.draft();
    if (!draft) throw new Error("no world loaded");
    const before = new Set(draft.world.entities.map((e) => e.id));
    const envelope = await createEntity(draft, params);
    this.replace(envelope);
    const made = envelope.world.entities.filter((e) => !before.has(e.id));
    this.selectedId.set((made.find((e) => e.type === params.type) ?? made[0])?.id ?? null);
  }

  async addLocalGroup(): Promise<void> {
    const draft = this.draft();
    if (!draft) throw new Error("no world loaded");
    this.replace(await addLocalGroup(draft));
  }

  async remove(id: string, cascade = false): Promise<void> {
    const draft = this.draft();
    if (!draft) throw new Error("no world loaded");
    const envelope = await deleteEntity(draft, id, cascade);
    this.replace(envelope);
    if (!envelope.world.entities.some((e) => e.id === this.selectedId())) {
      this.selectedId.set(envelope.world.entities[0]?.id ?? null);
    }
  }

  draftEntity(id: string): Entity | undefined {
    return this.draft()?.world.entities.find((e) => e.id === id);
  }

  private replace(envelope: Envelope): void {
    this.failure.set(null);
    this.draft.set(toDraft(envelope));
    this.settled.set(this.draft());
    const alive = new Set(envelope.world.entities.map((e) => e.id));
    this.history.update((list) => list.filter((change) => alive.has(change.entityId)));
    this.undone.update((list) => list.filter((change) => alive.has(change.entityId)));
  }

  load(loading: Promise<Envelope>): Promise<void> {
    return loading.then(
      (envelope) => {
        this.failure.set(null);
        this.draft.set(toDraft(envelope));
        this.settled.set(this.draft());
        this.history.set([]);
        this.undone.set([]);
        this.selectedId.set(envelope.world.entities.find((e) => e.type === "Star")?.id ?? null);
      },
      (error: Error) => this.failure.set(error),
    );
  }
}

function withFields(entity: Entity, fields: Fields): Entity {
  const kept = Object.entries({ ...entity, ...fields }).filter(([, value]) => value !== undefined);
  return Object.fromEntries(kept) as Entity;
}

function same(a: unknown, b: unknown): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

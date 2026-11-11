import { Injectable, computed, linkedSignal, resource, signal } from "@angular/core";
import {
  ApiError,
  computeWorld,
  computeWorldAsYaml,
  fetchDefaultWorld,
  yamlToEnvelope,
} from "@web/api/client";
import type { Entity, EntityValue, Envelope } from "@web/api/types";
import { fieldsOf } from "@web/api/generated/entities";

const DEBOUNCE_MS = 120;

function toDraft(envelope: Envelope): Envelope {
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
  readonly failure = signal<Error | null>(null);

  private readonly settled = signal<Envelope | null>(null);
  private timer?: ReturnType<typeof setTimeout>;

  private readonly compute = resource({
    params: () => this.settled() ?? undefined,
    loader: ({ params }) => computeWorld(params, true),
  });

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

  loadDefault(): void {
    this.attempt(fetchDefaultWorld(true));
  }

  loadYaml(text: string): void {
    this.attempt(yamlToEnvelope(text));
  }

  saveAsYaml(): Promise<string> {
    const draft = this.draft();
    if (!draft) return Promise.reject(new Error("no world loaded"));
    return computeWorldAsYaml(draft);
  }

  edit(entityId: string, key: string, value: EntityValue): void {
    this.draft.update((draft) => draft && {
      world: {
        ...draft.world,
        entities: draft.world.entities.map((e) => (e.id === entityId ? { ...e, [key]: value } : e)),
      },
    });
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.settled.set(this.draft()), DEBOUNCE_MS);
  }

  draftEntity(id: string): Entity | undefined {
    return this.draft()?.world.entities.find((e) => e.id === id);
  }

  private attempt(loading: Promise<Envelope>): void {
    loading.then(
      (envelope) => {
        this.failure.set(null);
        this.draft.set(toDraft(envelope));
        this.settled.set(this.draft());
        this.selectedId.set(envelope.world.entities.find((e) => e.type === "Star")?.id ?? null);
      },
      (error: Error) => this.failure.set(error),
    );
  }
}

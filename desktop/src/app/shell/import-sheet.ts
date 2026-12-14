import { Component, computed, inject, signal } from "@angular/core";
import { Router } from "@angular/router";
import { formatSnapshotId } from "@src/lib/format";
import { checkImport, listProjects, placeImport, readFrames, readSettings, readSnapshots, skeletonUrl, type ImportFound, type ImportGiven, type ImportLayer } from "../map/api";
import { nameOf } from "../sigma/model";
import { JobState } from "../state/jobs";
import { SheetState } from "../state/sheets";
import { WorldState } from "../state/world";
import { Select } from "./select";

type Intent = "land" | "plates" | "texture";

interface Entry {
  file: File;
  intent: Intent | null;
  layer: string | null;
  continentsLayer: string | null;
  fields: Record<string, string>;
  layers: ImportLayer[];
  found: ImportFound | null;
  error: string | null;
}

const INTENTS: [Intent, string][] = [
  ["land", "Land for the terrain"],
  ["plates", "Starting plates and continents"],
  ["texture", "Texture image"],
];
const FIELDS: Record<Intent, string[]> = { land: ["name"], plates: ["plate_id", "name", "direction", "speed", "spin"], texture: [] };
const NONE = "";
const SNAPSHOT_ID = /-(\d+)$/;

interface Timeline {
  start: number;
  snapshots: { snapshot: string; duration: number }[];
  duration: number;
  step: number;
}

@Component({
  selector: "sh-import-sheet",
  imports: [Select],
  template: `
    <div class="sh-page">
    <div class="sheet paged import-sheet" role="dialog" aria-label="Map Import">
      <button class="sh-cell close" aria-label="Close" (click)="sheets.open.set(null)">✕</button>
      <h2>Map Import</h2>

      <h3 class="sh-micro">1 · Source</h3>
      <div class="row">
        <sh-select label="Body" [options]="bodyOptions()" [value]="body()" (changed)="chooseBody($event)" />
        <label class="sh-button">Add files…<input type="file" multiple accept=".gpkg,.geojson,.json,.png,.tif,.tiff,.jpg,.jpeg" (change)="addFiles($event.target)" hidden /></label>
        @if (body(); as b) { <a class="sh-button" [href]="skeleton(b)" download>Download skeleton project</a> }
      </div>
      @for (e of entries(); track e.file; let i = $index) {
        <div class="file" [class.chosen]="i === selected()">
          <button class="pick" [attr.aria-pressed]="i === selected()" (click)="selected.set(i)">
            <span class="name">{{ e.file.name }}</span>
            <span class="sh-micro dim">{{ intentLabel(e) }}</span>
            <span class="sh-micro" [class.bad]="e.error || problem(e)" [class.ok]="ready(e)">{{ status(e) }}</span>
          </button>
          <button class="sh-cell remove" aria-label="Remove from the list" (click)="remove(i)">×</button>
        </div>
      } @empty {
        <p class="hint">GeoPackage or GeoJSON, in longitude/latitude, or an image of the whole globe; several at once.</p>
      }

      @if (current(); as e) {
        <h3 class="sh-micro">2 · Intent · {{ e.file.name }}</h3>
        <div class="sh-grid intents" role="group" aria-label="Intent">
          @for (i of INTENTS; track i[0]) {
            <button class="sh-cell" [attr.aria-pressed]="e.intent === i[0]" (click)="chooseIntent(i[0])">{{ i[1] }}</button>
          }
        </div>

        <h3 class="sh-micro">3 · Fields</h3>
        @if (e.intent === "texture") {
          <p class="hint">An image has no layers or fields.</p>
        } @else if (e.layers.length) {
          <div class="fields">
            <span class="sh-micro">layer</span>
            <sh-select label="Layer" [options]="layerOptions()" [value]="e.layer ?? NONE" (changed)="chooseLayer($event || null)" />
            @if (e.layer) {
              @if (e.intent === "plates") {
                <span class="sh-micro">continents</span>
                <sh-select label="Continents layer" [options]="continentOptions()" [value]="e.continentsLayer ?? NONE" (changed)="change({ continentsLayer: $event || null })" />
              }
              @for (field of fieldNames(); track field) {
                <span class="sh-micro">{{ field }}</span>
                <sh-select [label]="field" [options]="columnOptions()" [value]="column(e, field)" (changed)="chooseColumn(field, $event)" />
              }
            }
          </div>
        } @else if (!e.error) {
          <p class="hint">Reading the file…</p>
        }

        <h3 class="sh-micro">4 · Report</h3>
        <div class="sh-card report">
          @if (e.error; as message) { <p class="bad">{{ message }}</p> }
          @for (line of e.found?.lines ?? []; track $index) { <p class="line">{{ line }}</p> }
        </div>

        <h3 class="sh-micro">5 · Clean</h3>
        @for (line of e.found?.repairs ?? []; track $index) { <p class="line">{{ line }}</p> }
        @if (e.found && !e.found.repairs.length) { <p class="hint">Nothing to repair.</p> }
      }

      <h3 class="sh-micro">6 · Place</h3>
      @if (conflict(); as reason) { <p class="bad">{{ reason }}</p> }
      @if (newSnapshot() && timeline()) {
        <div class="track" #track>
          @for (band of bands(); track band.snapshot) {
            <div class="band" [class.new]="band.added" [style.left.%]="band.start" [style.width.%]="band.end - band.start"></div>
          }
          <div class="mark" [style.left.%]="endAt()" role="slider" tabindex="0" [attr.aria-label]="newId()" [attr.aria-valuenow]="duration()"
            (pointerdown)="grab($event, track)" (pointermove)="drag($event, track)" (pointerup)="release($event)" (keydown)="nudge($event)"></div>
        </div>
        <p class="line">{{ newId() }} · {{ duration() }} Myr</p>
      }
      @if (askingStill()) {
        <p class="line">{{ stillCount() }} {{ stillCount() === 1 ? "plate stands" : "plates stand" }} still, so the snapshot shows no movement</p>
        <div class="row">
          <button class="sh-button go" [disabled]="busy()" (click)="place(true)">Give them motion</button>
          <button class="sh-button" [disabled]="busy()" (click)="place(false)">Place anyway</button>
          <button class="sh-button" [disabled]="busy()" (click)="askingStill.set(false)">Cancel</button>
        </div>
      } @else {
        <button class="sh-button go" [disabled]="!placeable() || busy()" (click)="stillCount() ? askingStill.set(true) : place(false)">Place</button>
      }
      @for (line of placed(); track $index) { <p class="line">{{ line }}</p> }
    </div>
    </div>
  `,
  styles: `
    h3 { margin: 18px 0 8px; }
    .row { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 8px; }
    .file { display: flex; align-items: center; gap: 6px; max-width: 640px; }
    .file .pick { all: unset; flex: 1; display: grid; grid-template-columns: minmax(0, 1fr) max-content max-content; gap: 12px; align-items: baseline; padding: 6px 10px; border-radius: var(--radius-cell); cursor: pointer; }
    .file .pick:hover { background: var(--hover-wash); }
    .file .pick[aria-pressed="true"] { box-shadow: var(--shadow-press); }
    .file .pick:focus-visible { outline: 1.5px solid var(--accent); outline-offset: 2px; }
    .file .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 13px; }
    .file .remove { min-width: 28px; height: 28px; }
    .intents { display: flex; gap: 0; }
    .intents button { padding: 0 12px; width: auto; }
    .fields { display: grid; grid-template-columns: max-content 22ch; gap: 8px 14px; align-items: center; }
    .report { display: block; height: 12lh; overflow-y: auto; max-width: 640px; line-height: 1.5; }
    .line { margin: 0; font-size: 13px; }
    .report .line, .report .bad { margin: 0; }
    .bad { color: var(--bad); font-size: 13px; }
    .track { position: relative; height: 32px; max-width: 640px; margin: 4px 8px; }
    .track .band { position: absolute; top: 14px; height: 4px; border-radius: 2px; background: var(--hair-strong); }
    .track .band.new { background: var(--accent); }
    .track .mark { position: absolute; top: 4px; width: 12px; height: 24px; margin-left: -6px; cursor: ew-resize; touch-action: none; }
    .track .mark::after { content: ""; position: absolute; left: 5px; top: 0; width: 2px; height: 24px; background: var(--accent); }
    .track .mark:focus-visible { outline: 1.5px solid var(--accent); outline-offset: 2px; }
    .ok { color: var(--ok); }
    .dim { color: var(--ink-dim); }
    @media (max-width: 599px) { .file .pick { grid-template-columns: minmax(0, 1fr) max-content; } .file .pick .dim { display: none; } }
  `,
})
export class ImportSheet {
  protected readonly sheets = inject(SheetState);
  private readonly jobs = inject(JobState);
  private readonly world = inject(WorldState);
  private readonly router = inject(Router);
  private readonly project = signal<string | null>(null);
  protected readonly INTENTS = INTENTS;
  protected readonly NONE = NONE;
  private readonly mapped = signal<string[]>([]);
  protected readonly body = signal<string | null>(null);
  protected readonly entries = signal<Entry[]>([]);
  protected readonly selected = signal(0);
  protected readonly timeline = signal<Timeline | null>(null);
  protected readonly duration = signal(0);
  private readonly heldSpan = signal<number | null>(null);
  protected readonly placed = signal<string[]>([]);
  protected readonly busy = signal(false);

  protected readonly current = computed(() => this.entries()[this.selected()] ?? null);
  protected readonly bodyOptions = computed(() =>
    this.mapped().map((id): [string, string] => {
      const entity = this.world.byId().get(id);
      return [id, entity ? nameOf(entity) : id];
    }),
  );
  protected readonly layerOptions = computed((): [string, string][] => [[NONE, "none"], ...(this.current()?.layers ?? []).map((l): [string, string] => [l.name, `${l.name} · ${l.count}`])]);
  protected readonly continentOptions = computed((): [string, string][] => this.layerOptions().filter(([name]) => name !== this.current()?.layer));
  protected readonly fieldNames = computed(() => (this.current()?.intent ? FIELDS[this.current()!.intent!] : []));
  protected readonly columnOptions = computed((): [string, string][] => {
    const entry = this.current();
    return [[NONE, "none"], ...(entry?.layers.find((l) => l.name === entry.layer)?.fields ?? []).map((f): [string, string] => [f, f])];
  });
  protected readonly conflict = computed(() => {
    const intents = this.entries().map((e) => e.intent).filter((i) => i !== null);
    const twice = intents.some((intent, k) => intents.indexOf(intent) !== k);
    return twice || (intents.includes("land") && intents.includes("plates")) ? "Two files of one intent, or land and plates together, cannot be placed at once." : null;
  });
  protected readonly placeable = computed(() => this.entries().length > 0 && this.entries().every((e) => this.ready(e)) && !this.conflict());
  protected readonly newSnapshot = computed(() => this.entries().some((e) => e.intent === "land" || e.intent === "plates"));
  private readonly existing = computed(() => (this.timeline()?.snapshots ?? []).reduce((sum, s) => sum + s.duration, 0));
  private readonly span = computed(() => this.heldSpan() ?? this.existing() + Math.max(2 * (this.timeline()?.duration ?? 1), 1.25 * this.duration()));
  protected readonly endAt = computed(() => (100 * (this.existing() + this.duration())) / this.span());
  protected readonly bands = computed(() => {
    let at = 0;
    const band = (snapshot: string, duration: number, added: boolean) => ({ snapshot, added, start: (100 * at) / this.span(), end: (100 * (at += duration)) / this.span() });
    return [...(this.timeline()?.snapshots ?? []).map((s) => band(s.snapshot, s.duration, false)), band("new", this.duration(), true)];
  });
  protected readonly newId = computed(() => formatSnapshotId(`${this.body()}-${Math.round((this.timeline()?.start ?? 0) + this.duration() * 1e6)}`));

  constructor() {
    listProjects().then(([first]) => {
      this.project.set(first?.name ?? null);
      this.mapped.set(first?.bodies ?? []);
      this.body.set(first?.bodies[0] ?? null);
      this.loadTimeline();
    }).catch((error: Error) => this.world.failure.set(error));
  }

  protected skeleton(body: string): string {
    return skeletonUrl(body);
  }

  protected intentLabel(entry: Entry): string {
    return INTENTS.find(([intent]) => intent === entry.intent)?.[1] ?? "no intent";
  }

  protected problem(entry: Entry): boolean {
    const report = entry.found?.report;
    return !!report && (!!(report.problems ?? []).length || !!report.problem);
  }

  protected ready(entry: Entry): boolean {
    return !!entry.found?.report && !entry.error && !this.problem(entry);
  }

  protected status(entry: Entry): string {
    if (entry.error || this.problem(entry)) return "problem";
    return this.ready(entry) ? "ready" : "not ready";
  }

  protected chooseBody(body: string): void {
    this.body.set(body);
    this.loadTimeline();
    this.entries().forEach((entry) => this.check(entry.file));
  }

  protected addFiles(input: EventTarget | null): void {
    const element = input as HTMLInputElement;
    const known = new Set(this.entries().map((e) => e.file.name));
    const added = Array.from(element.files ?? []).filter((file) => !known.has(file.name));
    element.value = "";
    if (!added.length) return;
    this.selected.set(this.entries().length);
    this.entries.update((list) => [...list, ...added.map((file): Entry => ({ file, intent: null, layer: null, continentsLayer: null, fields: {}, layers: [], found: null, error: null }))]);
    added.forEach((file) => this.check(file));
  }

  protected remove(index: number): void {
    this.entries.update((list) => list.filter((_, i) => i !== index));
    this.selected.set(Math.min(this.selected(), Math.max(this.entries().length - 1, 0)));
    this.reset();
  }

  protected chooseIntent(intent: Intent): void {
    const entry = this.current()!;
    this.update(entry.file, {
      intent,
      layer: defaultLayer(entry.layers, intent),
      continentsLayer: intent === "plates" && entry.layers.some((l) => l.name === "continents") ? "continents" : null,
      fields: {},
    });
    this.check(entry.file);
  }

  protected chooseLayer(layer: string | null): void {
    this.change({ layer, continentsLayer: layer && this.current()!.continentsLayer !== layer ? this.current()!.continentsLayer : null, fields: {} });
  }

  protected change(patch: Partial<Entry>): void {
    const file = this.current()!.file;
    this.update(file, patch);
    this.check(file);
  }

  protected column(entry: Entry, field: string): string {
    const columns = entry.layers.find((l) => l.name === entry.layer)?.fields ?? [];
    return entry.fields[field] ?? (columns.includes(field) ? field : NONE);
  }

  protected chooseColumn(field: string, column: string): void {
    this.change({ fields: { ...this.current()!.fields, [field]: column } });
  }

  protected grab(event: PointerEvent, track: HTMLElement): void {
    (event.target as HTMLElement).setPointerCapture(event.pointerId);
    this.heldSpan.set(this.span());
    this.drag(event, track);
  }

  protected drag(event: PointerEvent, track: HTMLElement): void {
    if (this.heldSpan() === null) return;
    const box = track.getBoundingClientRect();
    this.setDuration((Math.min(Math.max((event.clientX - box.left) / box.width, 0), 1) * this.heldSpan()!) - this.existing());
  }

  protected release(event: PointerEvent): void {
    (event.target as HTMLElement).releasePointerCapture(event.pointerId);
    this.heldSpan.set(null);
  }

  protected nudge(event: KeyboardEvent): void {
    const step = this.timeline()?.step ?? 1;
    const by = { ArrowRight: step, ArrowUp: step, ArrowLeft: -step, ArrowDown: -step }[event.key];
    if (by === undefined) return;
    event.preventDefault();
    this.setDuration(this.duration() + by);
  }

  protected readonly askingStill = signal(false);
  protected readonly stillCount = computed(() =>
    this.entries().filter((e) => e.intent === "plates").reduce((sum, e) => sum + ((e.found?.report?.["still"] as unknown[] | undefined)?.length ?? 0), 0));

  protected async place(giveMotion: boolean): Promise<void> {
    this.askingStill.set(false);
    const body = this.body()!;
    const drawings = this.entries().filter((e) => e.intent !== "texture");
    const textures = this.entries().filter((e) => e.intent === "texture");
    this.busy.set(true);
    this.placed.set([]);
    try {
      for (const entry of drawings) await this.placeOne(body, entry, this.duration(), null, giveMotion && entry.intent === "plates");
      if (!drawings.length) {
        for (const entry of textures) await this.placeOne(body, entry, null, null);
        this.openLayer(body, "texture");
        return;
      }
      this.jobs.start(["tectonics"], null, false, false, null, body, false, () => void this.placeTextures(body, textures));
    } catch (error) {
      this.stopped(error as Error);
    }
  }

  private async placeTextures(body: string, textures: Entry[]): Promise<void> {
    try {
      const { latest } = await readSnapshots(this.project()!, body);
      for (const entry of textures) await this.placeOne(body, entry, null, latest);
      this.openLayer(body, "tectonics");
    } catch (error) {
      this.stopped(error as Error);
    }
  }

  private async placeOne(body: string, entry: Entry, duration: number | null, snapshot: string | null, giveMotion = false): Promise<void> {
    const found = await placeImport(body, entry.file, { ...given(entry), snapshot }, false, duration, giveMotion).catch((error: Error) => {
      this.update(entry.file, { error: error.message });
      throw error;
    });
    this.placed.update((lines) => [...lines, `${entry.file.name}: placed as ${found.report?.["placed"]}.`]);
  }

  private stopped(error: Error): void {
    this.placed.update((lines) => [...lines, `Stopped: ${error.message}`]);
    this.busy.set(false);
  }

  private openLayer(body: string, layer: string): void {
    this.busy.set(false);
    this.sheets.open.set(null);
    this.router.navigate(["/phi", body, layer]);
  }

  private setDuration(myr: number): void {
    const step = this.timeline()?.step ?? 1;
    this.duration.set(Math.max(step, Math.round(myr / step) * step));
  }

  private loadTimeline(): void {
    const [project, body] = [this.project(), this.body()];
    this.timeline.set(null);
    if (!project || !body) return;
    Promise.all([readFrames(project, body), readSettings(project, body)])
      .then(([frames, settings]) => {
        const snapshots = frames.snapshots.filter((s) => SNAPSHOT_ID.test(s.snapshot) && s.duration !== null).map((s) => ({ snapshot: s.snapshot, duration: s.duration! }));
        const last = snapshots.at(-1);
        const tectonics = settings["tectonics"] ?? {};
        this.timeline.set({ start: last ? Number(SNAPSHOT_ID.exec(last.snapshot)![1]) : frames.start, snapshots, duration: tectonics["duration"], step: tectonics["step"] });
        this.duration.set(tectonics["duration"]);
      })
      .catch((error: Error) => this.world.failure.set(error));
  }

  private update(file: File, patch: Partial<Entry>): void {
    this.entries.update((list) => list.map((e) => (e.file === file ? { ...e, ...patch } : e)));
  }

  private reset(): void {
    this.placed.set([]);
  }

  private check(file: File): void {
    const body = this.body();
    const entry = this.entries().find((e) => e.file === file);
    this.reset();
    if (!body || !entry) return;
    const reading = !entry.layers.length;
    if (!reading && entry.intent !== "texture" && entry.intent && !entry.layer) {
      this.update(file, { found: null, error: null });
      return;
    }
    checkImport(body, file, reading ? { intent: null, layer: null, continentsLayer: null, fields: {} } : given(entry))
      .then((found) => {
        const layers = found.layers ?? [];
        this.update(file, reading ? { layers, error: null } : { layers, found, error: null });
        const now = this.entries().find((e) => e.file === file);
        if (reading && now?.intent) {
          this.update(file, { layer: defaultLayer(layers, now.intent), continentsLayer: now.intent === "plates" && layers.some((l) => l.name === "continents") ? "continents" : null });
          this.check(file);
        }
      })
      .catch((error: Error) => this.update(file, { error: error.message, found: null }));
  }
}

function defaultLayer(layers: ImportLayer[], intent: Intent): string | null {
  if (intent === "texture") return null;
  const names = layers.map((l) => l.name);
  const wanted = intent === "land" ? "continents" : "plates";
  return names.includes(wanted) ? wanted : (names[0] ?? null);
}

function given(entry: Entry): ImportGiven {
  const columns = entry.layers.find((l) => l.name === entry.layer)?.fields ?? [];
  const fields = Object.fromEntries(
    (entry.intent ? FIELDS[entry.intent] : [])
      .map((field) => [field, entry.fields[field] ?? (columns.includes(field) ? field : NONE)])
      .filter(([field, column]) => column && column !== field),
  );
  return { intent: entry.intent, layer: entry.layer, continentsLayer: entry.continentsLayer, fields };
}

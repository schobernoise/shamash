import { Component, computed, inject, signal } from "@angular/core";
import { checkImport, listProjects, placeImport, skeletonUrl, type ImportFound, type ImportGiven } from "../map/api";
import { nameOf } from "../sigma/model";
import { JobState } from "../state/jobs";
import { SheetState } from "../state/sheets";
import { WorldState } from "../state/world";
import { Select } from "./select";

type Intent = "land" | "plates" | "texture";

const INTENTS: [Intent, string][] = [
  ["land", "Land for the terrain"],
  ["plates", "Starting plates and continents"],
  ["texture", "Texture image"],
];
const FIELDS: Record<Intent, string[]> = { land: ["name"], plates: ["plate_id", "name", "direction", "speed", "spin"], texture: [] };
const NONE = "";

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
        <label class="sh-button">Choose file…<input type="file" accept=".gpkg,.geojson,.json,.png,.tif,.tiff,.jpg,.jpeg" (change)="chooseFile($event.target)" hidden /></label>
        <span class="sh-micro dim">{{ file()?.name ?? "GeoPackage or GeoJSON, in longitude/latitude, or an image of the whole globe" }}</span>
      </div>
      @if (body(); as b) { <a class="sh-button" [href]="skeleton(b)" download>Download skeleton project</a> }

      <h3 class="sh-micro">2 · Intent</h3>
      <div class="sh-grid intents" role="group" aria-label="Intent">
        @for (i of INTENTS; track i[0]) {
          <button class="sh-cell" [attr.aria-pressed]="intent() === i[0]" (click)="chooseIntent(i[0])">{{ i[1] }}</button>
        }
      </div>

      <h3 class="sh-micro">3 · Fields</h3>
      @if (intent() === "texture") {
        <p class="hint">An image has no layers or fields.</p>
      } @else if (layerOptions().length) {
        <div class="fields">
          <span class="sh-micro">layer</span>
          <sh-select label="Layer" [options]="layerOptions()" [value]="layer()" (changed)="set(layer, $event)" />
          @if (intent() === "plates") {
            <span class="sh-micro">continents</span>
            <sh-select label="Continents layer" [options]="continentOptions()" [value]="continentsLayer() ?? NONE" (changed)="set(continentsLayer, $event || null)" />
          }
          @for (field of fieldNames(); track field) {
            <span class="sh-micro">{{ field }}</span>
            <sh-select [label]="field" [options]="columnOptions()" [value]="column(field)" (changed)="chooseColumn(field, $event)" />
          }
        </div>
      } @else {
        <p class="hint">Choose a file first.</p>
      }

      <h3 class="sh-micro">4 · Report</h3>
      @if (error(); as e) { <p class="bad">{{ e }}</p> }
      @for (line of found()?.lines ?? []; track $index) { <p class="line">{{ line }}</p> }

      <h3 class="sh-micro">5 · Clean</h3>
      @for (line of found()?.repairs ?? []; track $index) { <p class="line">{{ line }}</p> }
      @if (found() && !found()!.repairs.length) { <p class="hint">Nothing to repair.</p> }

      <h3 class="sh-micro">6 · Place</h3>
      @if (asking(); as question) {
        <p>{{ question }}</p>
        <div class="row">
          <button class="sh-button go" (click)="place(true)">Place and build</button>
          <button class="sh-button" (click)="asking.set(null)">Cancel</button>
        </div>
      } @else {
        <button class="sh-button go" [disabled]="!placeable() || busy()" (click)="placeOrAsk()">Place</button>
      }
      @if (placed(); as p) { <p class="line">{{ p }}</p> }
    </div>
    </div>
  `,
  styles: `
    h3 { margin: 18px 0 8px; }
    .row { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 8px; }
    .intents { display: flex; gap: 0; }
    .intents button { padding: 0 12px; width: auto; }
    .fields { display: grid; grid-template-columns: max-content 22ch; gap: 8px 14px; align-items: center; }
    .line { margin: 2px 0; font-size: 13px; }
    .bad { color: var(--bad); font-size: 13px; }
    .dim { color: var(--ink-dim); }
  `,
})
export class ImportSheet {
  protected readonly sheets = inject(SheetState);
  private readonly jobs = inject(JobState);
  private readonly world = inject(WorldState);
  protected readonly INTENTS = INTENTS;
  protected readonly NONE = NONE;
  private readonly mapped = signal<string[]>([]);
  protected readonly body = signal<string | null>(null);
  protected readonly file = signal<File | null>(null);
  protected readonly intent = signal<Intent | null>(null);
  protected readonly layer = signal<string | null>(null);
  protected readonly continentsLayer = signal<string | null>(null);
  private readonly fields = signal<Record<string, string>>({});
  protected readonly found = signal<ImportFound | null>(null);
  private readonly layers = signal<NonNullable<ImportFound["layers"]>>([]);
  protected readonly error = signal<string | null>(null);
  protected readonly asking = signal<string | null>(null);
  protected readonly placed = signal<string | null>(null);
  protected readonly busy = signal(false);

  protected readonly bodyOptions = computed(() =>
    this.mapped().map((id): [string, string] => {
      const entity = this.world.byId().get(id);
      return [id, entity ? nameOf(entity) : id];
    }),
  );
  protected readonly layerOptions = computed(() => this.layers().map((l): [string, string] => [l.name, `${l.name} · ${l.count}`]));
  protected readonly continentOptions = computed((): [string, string][] => [[NONE, "none"], ...this.layerOptions().filter(([name]) => name !== this.layer())]);
  protected readonly fieldNames = computed(() => (this.intent() ? FIELDS[this.intent()!] : []));
  protected readonly columnOptions = computed((): [string, string][] => [[NONE, "none"], ...(this.layers().find((l) => l.name === this.layer())?.fields ?? []).map((f): [string, string] => [f, f])]);
  protected readonly placeable = computed(() => !!this.found()?.report && !this.error() && !(this.found()!.report!.problems ?? []).length && !this.found()!.report!.problem);

  constructor() {
    listProjects().then(([first]) => {
      this.mapped.set(first?.bodies ?? []);
      this.body.set(first?.bodies[0] ?? null);
    }).catch((error: Error) => this.world.failure.set(error));
  }

  protected skeleton(body: string): string {
    return skeletonUrl(body);
  }

  protected chooseBody(body: string): void {
    this.body.set(body);
    this.check();
  }

  protected chooseFile(input: EventTarget | null): void {
    const chosen = (input as HTMLInputElement).files?.[0] ?? null;
    this.file.set(chosen);
    this.layers.set([]);
    this.layer.set(null);
    this.continentsLayer.set(null);
    this.fields.set({});
    this.check();
  }

  protected chooseIntent(intent: Intent): void {
    this.intent.set(intent);
    this.layer.set(this.defaultLayer(intent));
    this.continentsLayer.set(intent === "plates" && this.layers().some((l) => l.name === "continents") ? "continents" : null);
    this.fields.set({});
    this.check();
  }

  protected set(target: { set(value: string | null): void }, value: string | null): void {
    target.set(value);
    this.check();
  }

  protected column(field: string): string {
    const columns = this.layers().find((l) => l.name === this.layer())?.fields ?? [];
    return this.fields()[field] ?? (columns.includes(field) ? field : NONE);
  }

  protected chooseColumn(field: string, column: string): void {
    this.fields.update((fields) => ({ ...fields, [field]: column }));
    this.check();
  }

  protected placeOrAsk(): void {
    const report = this.found()?.report;
    if (this.intent() === "land" && report?.needs_tectonics) {
      const name = this.bodyOptions().find(([id]) => id === this.body())?.[1] ?? this.body();
      this.asking.set(`${name} has no tectonic snapshot yet, and Terrain needs one. Placing the land also generates plates and builds Tectonics (about ${report.seconds} s).`);
      return;
    }
    this.place(false);
  }

  protected place(build: boolean): void {
    this.asking.set(null);
    this.busy.set(true);
    placeImport(this.body()!, this.file()!, this.given(), build)
      .then((found) => {
        this.placed.set(`Placed as ${found.report?.["placed"]}.`);
        if (found.report?.generated) this.jobs.start(["tectonics"], null, false, false, null, this.body());
      })
      .catch((error: Error) => this.error.set(error.message))
      .finally(() => this.busy.set(false));
  }

  private defaultLayer(intent: Intent): string | null {
    if (intent === "texture") return null;
    const names = this.layers().map((l) => l.name);
    const wanted = intent === "land" ? "continents" : "plates";
    return names.includes(wanted) ? wanted : (names[0] ?? null);
  }

  private given(): ImportGiven {
    const fields = Object.fromEntries(this.fieldNames().map((field) => [field, this.column(field)]).filter(([field, column]) => column && column !== field));
    return { intent: this.intent(), layer: this.layer(), continentsLayer: this.continentsLayer(), fields };
  }

  private check(): void {
    const body = this.body();
    const file = this.file();
    this.placed.set(null);
    this.asking.set(null);
    if (!body || !file) return;
    const given = this.layers().length ? this.given() : { intent: null, layer: null, continentsLayer: null, fields: {} };
    checkImport(body, file, given)
      .then((found) => {
        this.error.set(null);
        this.layers.set(found.layers ?? []);
        if (given.intent || !this.intent()) this.found.set(found);
        else this.chooseIntent(this.intent()!);
      })
      .catch((error: Error) => {
        this.error.set(error.message);
        this.found.set(null);
      });
  }
}

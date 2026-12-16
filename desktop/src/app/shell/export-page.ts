import { Component, computed, effect, inject, signal, untracked } from "@angular/core";
import { DomSanitizer } from "@angular/platform-browser";
import { formatSnapshotId } from "@src/lib/format";
import { COLUMNS, buildRows, download, matrixCsv, matrixYaml } from "../lenses/matrix-rows";
import { describeProject, listProjects, readSnapshots, type Snapshots } from "../map/api";
import { mp4Offered, recordVideo, renderForVideo, toMp4, videoFrames } from "../map/video";
import { downloadBlob } from "@src/lib/graphic";
import { EXPORT_HELP, EXPORT_TABS, type ExportKind } from "../phi/export-tabs";
import { nameOf, stellarObjects } from "../sigma/model";
import { JobState } from "../state/jobs";
import { LogState } from "../state/log";
import { ProjectState, desktop } from "../state/project";
import { SheetState } from "../state/sheets";
import { WatchState } from "../state/watch";
import { WorldState } from "../state/world";
import { Info } from "./info";
import { Select } from "./select";
import { Tip } from "./tooltip";

const LAYERS = ["tectonics", "terrain", "climate", "erosion", "hydrology", "deserts", "networks", "texture"];
const ICON = '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M9 11V2.5M6 5.5l3-3 3 3M3.5 9v6.5h11V9" /></svg>';
const TABLE_HELP = {
  csv: "Every value of the world, one row each: entity, type, property, source, value, unit, dimension; the Matrix lens shows the same rows.",
  yaml: "The same rows as YAML, one mapping per row, numbers raw.",
  pdf: "The same rows as a PDF table, landscape.",
};

@Component({
  selector: "sh-export-page",
  imports: [Info, Select, Tip],
  template: `
    <div class="sh-page">
    <div class="sheet paged export-page" role="dialog" aria-label="Export">
      <button class="sh-cell close" aria-label="Close" (click)="sheets.open.set(null)">✕</button>
      <h2>Export<sh-info text="Files to take elsewhere: the table of every value, and for one snapshot of a mapped body its QGIS project, painting files, Blender scenes and layer images." docs="user-interface/export" /></h2>
      <div class="columns">
        <section class="formats">
          <h3 class="sh-micro">Table · {{ rowCount() }} values</h3>
          @for (t of TABLE; track t.kind) {
            <div class="format">
              <span class="name">{{ t.name }}</span><sh-info [text]="t.help" />
              <button class="sh-cell go" [attr.aria-label]="'Export ' + t.name" [shTip]="'Save the table as ' + t.name" [innerHTML]="icon" (click)="saveTable(t.kind)"></button>
            </div>
          }
          <hr />
          <h3 class="sh-micro">Maps</h3>
          @if (project.info()) {
            <div class="choose">
              <sh-select label="Body" [options]="bodyOptions()" [value]="body()" (changed)="chooseBody($event)" />
              <sh-select label="Snapshot" [options]="snapshotOptions()" [value]="snapshot()" [disabled]="!snapshotOptions().length" (changed)="snapshot.set($event)" />
            </div>
            @for (tab of tabs; track tab.kind) {
              <div class="format">
                <span class="glyph" [innerHTML]="tab.glyph"></span><span class="name">{{ tab.name }}</span><sh-info [text]="help(tab.kind)" docs="user-interface/export" />
                <button class="sh-cell go" [attr.aria-label]="'Export ' + tab.name" [attr.aria-disabled]="!!refusal()" [shTip]="refusal() ?? 'Export ' + tab.name + ' of ' + shownSnapshot()" [innerHTML]="icon" (click)="refusal() || exportKind(tab.kind)"></button>
              </div>
            }
            <div class="format">
              <span class="glyph" [innerHTML]="videoGlyph"></span><span class="name">Video</span>
              <div class="sh-grid kinds" role="group" aria-label="Video format">
                <button class="sh-cell" [attr.aria-pressed]="videoFormat() === 'webm'" (click)="videoFormat.set('webm')"><span class="sh-micro">webm</span></button>
                <button class="sh-cell" [attr.aria-pressed]="videoFormat() === 'mp4'" [attr.aria-disabled]="!mp4()" [shTip]="mp4() ? 'H.264 through ffmpeg' : 'MP4 needs ffmpeg on the server'" (click)="mp4() && videoFormat.set('mp4')"><span class="sh-micro">mp4</span></button>
              </div>
              <sh-info [text]="videoHelp()" docs="user-interface/export" />
              <button class="sh-cell go" aria-label="Export Video" [attr.aria-disabled]="!!recording()" [shTip]="recording() ?? 'Record the reconstruction of ' + (body() ?? '')" [innerHTML]="icon" (click)="recording() || saveVideo()"></button>
            </div>
            <div class="video-options" [inert]="!!recording()">
              <span class="sh-micro">Area</span>
              <div class="sh-grid kinds" role="group" aria-label="Video area">
                <button class="sh-cell" [attr.aria-pressed]="!videoMapArea()" (click)="videoMapArea.set(false)"><span class="sh-micro">default projection (global equirectangular)</span></button>
                <button class="sh-cell" [attr.aria-pressed]="videoMapArea()" [attr.aria-disabled]="!sheets.mapArea()" [shTip]="sheets.mapArea() ? 'What the map in φ shows now' : 'Open the export from φ to record its map area'" (click)="sheets.mapArea() && videoMapArea.set(true)"><span class="sh-micro">map area</span></button>
              </div>
              <span class="sh-micro">Long edge · px</span>
              <input class="sh-pill number" type="text" inputmode="numeric" [value]="videoLongEdge()" (change)="setLongEdge($event.target)" />
              <span class="sh-micro">Show</span>
              <div class="sh-grid multi kinds" role="group" aria-label="Video layers">
                @for (shown of VIDEO_LAYERS; track shown.key) {
                  <button class="sh-cell" [attr.aria-pressed]="videoShow()[shown.key]" (click)="toggleShown(shown.key)"><span class="sh-micro">{{ shown.label }}</span></button>
                }
              </div>
              @if (videoShow().topography || videoShow().climate) {
                <span class="sh-micro">Source</span>
                <div class="sh-grid kinds" role="group" aria-label="Topography and climate source">
                  <button class="sh-cell" [attr.aria-pressed]="!videoRenders()" [shTip]="'The timeline renders already made; other frames show plates only'" (click)="videoRenders.set(false)"><span class="sh-micro">rendered frames</span></button>
                  <button class="sh-cell" [attr.aria-pressed]="videoRenders()" [shTip]="'Renders every frame of the video first, at the preview resolution in Settings'" (click)="videoRenders.set(true)"><span class="sh-micro">render during export</span></button>
                </div>
              }
            </div>
            @if (recording(); as r) { <p class="sh-micro progress">{{ r }}</p> }
          } @else {
            <p class="hint">Maps need a project: save the world in a folder first.</p>
          }
        </section>
        <section class="status">
          <h3 class="sh-micro">Status</h3>
          <div class="sh-card box">
            <span class="title sh-micro">Objects · {{ objects().length }}</span>
            @for (o of objects(); track o.entity.id) {
              <div class="row"><span>{{ o.name }}</span><span class="sh-micro dim">{{ o.kind }}</span></div>
            }
          </div>
          @if (project.info()) {
            <div class="sh-card box">
              <span class="title sh-micro">Layers · {{ shownSnapshot() }}</span>
              @for (layer of layers(); track layer.name) {
                <div class="row"><span>{{ layer.name }}</span><span class="sh-pill" [class.warn]="!layer.built">{{ layer.built ? "built" : "not built" }}</span></div>
              }
            </div>
          }
        </section>
      </div>
    </div>
    </div>
    @if (printing()) {
      <table class="matrix-print">
        <thead><tr>@for (c of columns; track c[0]) { <th>{{ c[1] }}</th> }</tr></thead>
        <tbody>
          @for (row of rows(); track row.entity + row.key + row.source) {
            <tr><td>{{ row.entity }}</td><td>{{ row.type }}</td><td>{{ row.key }}</td><td>{{ row.source }}</td><td>{{ row.text }}</td><td>{{ row.unit }}</td><td>{{ row.dimension }}</td></tr>
          }
        </tbody>
      </table>
    }
  `,
  styles: `
    .export-page { width: min(860px, calc(100vw - 32px)); }
    .columns { display: grid; grid-template-columns: 1.2fr 1fr; gap: 32px; align-items: start; }
    h3 { margin: 0 0 10px; }
    hr { border: none; border-top: 1px solid var(--hair); margin: 18px 0; }
    .format { display: grid; grid-template-columns: 22px 1fr auto auto 38px; align-items: center; gap: 8px; padding: 5px 0; }
    .format > sh-info { grid-column: 4; }
    .format > .go { grid-column: 5; }
    .kinds { grid-column: 3; }
    .kinds .sh-cell { padding: 0 8px; height: 26px; }
    .kinds .sh-cell[aria-disabled="true"] { opacity: 0.4; cursor: default; }
    .progress { color: var(--ink-dim); margin: 2px 0 0 30px; }
    .video-options { display: grid; grid-template-columns: auto 1fr; align-items: center; gap: 8px 12px; margin: 4px 0 0 30px; }
    .video-options .kinds { grid-column: 2; justify-self: start; flex-wrap: wrap; }
    .video-options .number { width: 8ch; justify-self: start; }
    .format .name { grid-column: 2; }
    .format:not(:has(.glyph)) .name { grid-column: 1 / 3; }
    .glyph ::ng-deep svg, .go ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; stroke-linecap: round; stroke-linejoin: round; }
    .go { height: 30px; display: grid; place-items: center; box-shadow: var(--shadow-raise); }
    .go[aria-disabled="true"] { opacity: 0.4; cursor: default; }
    .choose { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 8px; }
    .status { display: grid; gap: 16px; }
    .box { display: grid; gap: 4px; padding: 12px 14px; }
    .box .title { margin-bottom: 4px; }
    .row { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
    .dim { color: var(--ink-dim); }
    .matrix-print { display: none; }
    @media (max-width: 599px) { .columns { grid-template-columns: 1fr; } }
  `,
  host: { "(document:keydown.escape)": "sheets.open.set(null)" },
})
export class ExportPage {
  protected readonly sheets = inject(SheetState);
  protected readonly project = inject(ProjectState);
  private readonly world = inject(WorldState);
  private readonly jobs = inject(JobState);
  private readonly notes = inject(LogState);
  private readonly watch = inject(WatchState);
  private readonly trust = inject(DomSanitizer);
  protected readonly icon = this.trust.bypassSecurityTrustHtml(ICON);
  protected readonly tabs = EXPORT_TABS.map((tab) => ({ ...tab, glyph: this.trust.bypassSecurityTrustHtml(tab.glyph) }));
  protected readonly columns = COLUMNS;
  protected readonly TABLE: { kind: "csv" | "yaml" | "pdf"; name: string; help: string }[] = [
    { kind: "csv", name: "CSV", help: TABLE_HELP.csv },
    { kind: "yaml", name: "YAML", help: TABLE_HELP.yaml },
    { kind: "pdf", name: "PDF", help: TABLE_HELP.pdf },
  ];
  protected readonly rows = computed(() => buildRows(this.world.entities()));
  protected readonly rowCount = computed(() => this.rows().length);
  protected readonly printing = signal(false);
  protected readonly objects = computed(() => stellarObjects(this.world.entities(), this.world.activeStar()?.id));
  private readonly projectName = signal<string | null>(null);
  private readonly mapped = signal<string[]>([]);
  protected readonly body = signal<string | null>(null);
  protected readonly snapshots = signal<Snapshots | null>(null);
  protected readonly snapshot = signal<string | null>(null);
  protected readonly videoGlyph = this.trust.bypassSecurityTrustHtml('<svg viewBox="0 0 18 18" aria-hidden="true"><rect x="2" y="4" width="10" height="10" rx="1.5" /><path d="M12 8l4-2.5v7L12 10" /></svg>');
  protected readonly videoFormat = signal<"webm" | "mp4">("webm");
  protected readonly mp4 = signal(false);
  protected readonly recording = signal<string | null>(null);
  protected readonly VIDEO_LAYERS = [
    { key: "plates", label: "plate boundaries" },
    { key: "continents", label: "continents" },
    { key: "topography", label: "topography" },
    { key: "climate", label: "climate" },
  ] as const;
  protected readonly videoMapArea = signal(false);
  protected readonly videoLongEdge = signal(1920);
  protected readonly videoShow = signal({ plates: true, continents: true, topography: false, climate: false });
  protected readonly videoRenders = signal(false);
  protected readonly videoHelp = computed(() => `${this.body() ?? "The body"}'s reconstruction from its starting plates to its newest snapshot, one frame per step at 4 a second, drawn like φ's map: the whole planet in equirectangular or the area φ's map shows now, with the layers chosen under it and the star's age. Topography is the relief and climate the Köppen classes, from the timeline renders at each frame's moment and the build at the present; a frame without one shows plates only.`);
  private pending: { kind: ExportKind; body: string; before: number | null } | null = null;

  protected readonly bodyOptions = computed(() =>
    this.mapped().map((id): [string, string] => {
      const entity = this.world.byId().get(id);
      return [id, entity ? nameOf(entity) : id];
    }),
  );
  protected readonly snapshotOptions = computed(() => (this.snapshots()?.snapshots ?? []).map((s): [string, string] => [s.snapshot, formatSnapshotId(s.snapshot)]));
  protected readonly shownSnapshot = computed(() => (this.snapshot() ? formatSnapshotId(this.snapshot()!) : "—"));
  protected readonly layers = computed(() => {
    const [body, chosen] = [this.body(), this.snapshots()?.snapshots.find((s) => s.snapshot === this.snapshot())];
    return LAYERS.map((name) => ({
      name,
      built: !!chosen && (name === "tectonics" ? chosen.folder.startsWith(`${body}/tectonics/`) : chosen.steps.includes(name)),
    }));
  });
  protected readonly refusal = computed(() => this.jobs.refusal() ?? (this.snapshot() ? null : "no snapshot to export"));

  constructor() {
    mp4Offered().then((offered) => this.mp4.set(offered), () => this.mp4.set(false));
    listProjects().then(
      (projects) => {
        const first = projects[0];
        if (!first) return;
        this.projectName.set(first.name);
        this.mapped.set(first.bodies);
        const selected = this.sheets.selectedSnapshot();
        this.chooseBody(selected && first.bodies.includes(selected.body) ? selected.body : first.bodies[0], selected?.id ?? null);
      },
      () => undefined,
    );
    effect(() => {
      this.watch.fingerprint();
      const [project, body] = [this.projectName(), untracked(() => this.body())];
      if (project && body) untracked(() => this.loadSnapshots(project, body, this.snapshot()));
    });
    effect(() => {
      const job = this.jobs.job();
      const pending = this.pending;
      if (!pending || !job || job.id === pending.before || job.state === "running") return;
      this.pending = null;
      untracked(() => (job.state === "succeeded" ? this.deliver(pending.kind, pending.body) : this.notes.fail(`the export ${job.state}`)));
    });
  }

  protected chooseBody(body: string | null, snapshot: string | null = null): void {
    this.body.set(body);
    const project = this.projectName();
    if (project && body) this.loadSnapshots(project, body, snapshot);
  }

  private loadSnapshots(project: string, body: string, wanted: string | null): void {
    readSnapshots(project, body).then(
      (snapshots) => {
        if (this.body() !== body) return;
        this.snapshots.set(snapshots);
        this.snapshot.set(snapshots.snapshots.some((s) => s.snapshot === wanted) ? wanted : (snapshots.snapshots.at(-1)?.snapshot ?? null));
      },
      (error: Error) => this.notes.fail(error.message),
    );
  }

  protected help(kind: ExportKind): string {
    return EXPORT_HELP[kind](this.body() ?? "", this.snapshot() ? formatSnapshotId(this.snapshot()!) : null);
  }

  protected exportKind(kind: ExportKind): void {
    const body = this.body();
    if (!body) return;
    this.pending = { kind, body, before: this.jobs.job()?.id ?? null };
    this.jobs.start(null, this.snapshot(), false, false, kind, body);
  }

  private deliver(kind: ExportKind, body: string): void {
    const folder = `exports/${body}-${kind}`;
    if (!desktop) return this.notes.inform(`Exported into the project's ${folder}`);
    desktop.exportFromProject(folder).then((result) => {
      if (result.error) this.notes.fail(result.error);
      else if (result.path) this.notes.inform(`Exported to ${result.path}`);
    });
  }

  protected setLongEdge(target: EventTarget | null): void {
    const input = target as HTMLInputElement;
    const value = Math.round(Number(input.value));
    if (Number.isFinite(value) && value >= 256 && value <= 7680) this.videoLongEdge.set(value);
    else input.value = String(this.videoLongEdge());
  }

  protected toggleShown(key: "plates" | "continents" | "topography" | "climate"): void {
    this.videoShow.update((shown) => ({ ...shown, [key]: !shown[key] }));
  }

  protected async saveVideo(): Promise<void> {
    const [project, body, format] = [this.projectName(), this.body(), this.videoFormat()];
    if (!project || !body) return;
    this.recording.set("reading the frames…");
    try {
      const [frames, info] = await Promise.all([videoFrames(project, body), describeProject(project)]);
      const merged = info.bodies.find((b) => b.id === body)?.view.merged ?? false;
      const area = this.videoMapArea() ? (this.sheets.mapArea()?.() ?? null) : null;
      if (this.videoMapArea() && !area) throw new Error("φ's map is not open");
      const options = { area, longEdge: this.videoLongEdge(), merged, ...this.videoShow() };
      const progress = (stage: string) => this.recording.set(stage);
      if (this.videoRenders()) await renderForVideo(body, frames, options, progress);
      const webm = await recordVideo(project, body, frames, options, progress);
      if (format === "mp4") this.recording.set("converting to MP4…");
      const video = format === "mp4" ? await toMp4(webm) : webm;
      const name = `${this.world.draft()?.world.name || "world"}-${body}-reconstruction.${format}`.replace(/[^\w.-]+/g, "_");
      downloadBlob(name, video);
      this.notes.inform(`saved ${name}`);
    } catch (error) {
      this.notes.fail(`the video was not saved: ${(error as Error).message}`);
    } finally {
      this.recording.set(null);
    }
  }

  private fileName(): string {
    return `${this.world.draft()?.world.name || "world"}-matrix`;
  }

  protected async saveTable(kind: "csv" | "yaml" | "pdf"): Promise<void> {
    if (kind === "csv") return download(`${this.fileName()}.csv`, matrixCsv(this.rows()), "text/csv");
    if (kind === "yaml") return download(`${this.fileName()}.yml`, matrixYaml(this.rows()), "application/yaml");
    this.printing.set(true);
    await new Promise((resolve) => requestAnimationFrame(() => setTimeout(resolve)));
    const root = document.documentElement;
    root.classList.add("printing-matrix");
    try {
      if (desktop) await desktop.savePdf(`${this.fileName()}.pdf`);
      else window.print();
    } finally {
      root.classList.remove("printing-matrix");
      this.printing.set(false);
    }
  }
}

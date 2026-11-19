import { Component, DestroyRef, ElementRef, afterNextRender, computed, effect, inject, signal, untracked, viewChild } from "@angular/core";
import type Feature from "ol/Feature";
import { describeProject, listProjects, type BodyInfo, type LayerInfo, type ProjectInfo } from "../map/api";
import { MapEditor, VIEWS, type Tool, type ViewName } from "../map/editor";
import { SpecTable, type SpecRow } from "../micro/spec-table";

@Component({
  selector: "sh-map",
  imports: [SpecTable],
  templateUrl: "./map.html",
  styleUrl: "./map.css",
  host: { "(document:keydown)": "onKey($event)" },
})
export class MapPage {
  protected readonly VIEWS = VIEWS;
  protected readonly projects = signal<{ name: string; bodies: string[] }[]>([]);
  protected readonly project = signal<ProjectInfo | null>(null);
  protected readonly bodyId = signal<string | null>(null);
  protected readonly view = signal<ViewName>("equirectangular");
  protected readonly basemap = signal<string | null>(null);
  protected readonly shownGenerated = signal<ReadonlySet<string>>(new Set());
  protected readonly shownEditable = signal<ReadonlySet<string>>(new Set());
  protected readonly editing = signal<string | null>(null);
  protected readonly tool = signal<Tool>("select");
  protected readonly selected = signal<Feature | null>(null);
  protected readonly failure = signal<string | null>(null);
  protected readonly cursor = signal<[number, number] | null>(null);
  protected readonly draft = signal<Record<string, string>>({});

  protected readonly body = computed(() => this.project()?.bodies.find((b) => b.id === this.bodyId()) ?? null);
  protected readonly rasters = computed(() => this.body()?.layers.filter((l) => l.kind === "raster") ?? []);
  protected readonly generated = computed(() => this.body()?.layers.filter((l) => l.kind === "vector" && !l.editable) ?? []);
  protected readonly drawings = computed(() => this.body()?.layers.filter((l) => l.editable) ?? []);
  protected readonly editLayer = computed(() => this.drawings().find((l) => l.name === this.editing()) ?? null);

  protected readonly spec = computed<SpecRow[]>(() => {
    const at = this.cursor();
    const body = this.body();
    return [
      ["body", body?.name ?? "—"],
      ["radius", body ? `${(body.radius_m / 1000).toFixed(0)} km` : "—"],
      ["view", this.view()],
      ["lon", at ? at[0].toFixed(3) : "—"],
      ["lat", at ? at[1].toFixed(3) : "—"],
    ];
  });

  private readonly target = viewChild.required<ElementRef<HTMLElement>>("map");
  private readonly destroyRef = inject(DestroyRef);
  private readonly ready = signal(false);
  private editor: MapEditor | null = null;

  constructor() {
    listProjects().then(
      (projects) => {
        this.projects.set(projects);
        if (projects.length) this.open(projects[0].name);
      },
      (error: Error) => this.failure.set(error.message),
    );
    afterNextRender(() => {
      this.editor = new MapEditor(this.target().nativeElement, {
        selected: (feature) => this.select(feature),
        failed: (error) => this.failure.set(error.message),
        cursor: (at) => this.cursor.set(at),
      });
      const theme = new MutationObserver(() => this.editor?.themeChanged());
      theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
      this.destroyRef.onDestroy(() => {
        theme.disconnect();
        this.editor?.dispose();
      });
      this.ready.set(true);
    });
    effect(() => {
      const [ready, project, body, view] = [this.ready(), this.project(), this.body(), this.view()];
      if (ready && project && body) untracked(() => this.show(project, body, view));
    });
    effect(() => {
      const [ready, basemap, rasters] = [this.ready(), this.basemap(), this.rasters()];
      if (ready) this.editor!.setBasemap(rasters.some((l) => l.name === basemap) ? basemap : null);
    });
  }

  protected open(name: string): void {
    describeProject(name).then(
      (project) => {
        this.project.set(project);
        this.bodyId.set(project.planet);
        this.editing.set(null);
        const rasters = new Set(project.bodies.find((b) => b.id === project.planet)?.layers.map((l) => l.name));
        this.basemap.set(BASEMAP_PREFERENCE.find((name) => rasters.has(name)) ?? null);
      },
      (error: Error) => this.failure.set(error.message),
    );
  }

  protected toggleGenerated(name: string): void {
    this.shownGenerated.update((names) => toggled(names, name));
    this.editor?.setGenerated(name, this.shownGenerated().has(name));
  }

  protected toggleEditable(name: string): void {
    this.shownEditable.update((names) => toggled(names, name));
    this.editor?.setEditableVisible(name, this.shownEditable().has(name));
  }

  protected chooseEdit(name: string | null, tool: Tool = "select"): void {
    if (name) this.shownEditable.update((names) => new Set([...names, name]));
    this.editing.set(name);
    this.tool.set(tool);
    this.editor?.edit(this.editLayer(), tool);
  }

  protected deleteSelected(): void {
    void this.editor?.deleteSelected();
  }

  protected setDraft(column: string, target: EventTarget | null): void {
    this.draft.update((draft) => ({ ...draft, [column]: (target as HTMLInputElement).value }));
  }

  protected saveProperties(): void {
    const feature = this.selected();
    const layer = this.editLayer();
    if (!feature || !layer) return;
    try {
      void this.editor?.saveProperties(feature, typed(layer, this.draft()));
    } catch (error) {
      this.failure.set((error as Error).message);
    }
  }

  protected onKey(event: KeyboardEvent): void {
    if (event.target instanceof HTMLInputElement) return;
    if (event.key === "Delete") this.deleteSelected();
    if (event.key === "Escape" && this.tool() === "draw") this.chooseEdit(this.editing(), "draw");
  }

  private select(feature: Feature | null): void {
    this.selected.set(feature);
    const layer = this.editLayer();
    this.draft.set(
      Object.fromEntries((layer?.columns ?? []).map((c) => [c.name, String(feature?.get(c.name) ?? "")])),
    );
  }

  private show(project: ProjectInfo, body: BodyInfo, view: ViewName): void {
    const editor = this.editor!;
    this.failure.set(null);
    editor.show(project, body, view);
    editor.setBasemap(this.rasters().some((l) => l.name === this.basemap()) ? this.basemap() : null);
    for (const name of this.shownGenerated()) editor.setGenerated(name, true);
    for (const layer of this.drawings()) editor.setEditableVisible(layer.name, this.shownEditable().has(layer.name));
    editor.edit(this.editLayer(), this.tool());
  }
}

const BASEMAP_PREFERENCE = ["dem", "height", "map"];

function toggled(names: ReadonlySet<string>, name: string): ReadonlySet<string> {
  const next = new Set(names);
  if (!next.delete(name)) next.add(name);
  return next;
}

function typed(layer: LayerInfo, draft: Record<string, string>): Record<string, unknown> {
  return Object.fromEntries(
    layer.columns.map(({ name, type }) => {
      const text = draft[name]?.trim() ?? "";
      if (text === "") return [name, null];
      if (type === "TEXT") return [name, text];
      const number = Number(text);
      if (Number.isNaN(number) || (type === "INTEGER" && !Number.isInteger(number))) {
        throw new Error(`${name} must be ${type === "INTEGER" ? "a whole number" : "a number"}, not ${JSON.stringify(text)}`);
      }
      return [name, number];
    }),
  );
}

import { Tip } from "../shell/tooltip";
import { Component, DestroyRef, ElementRef, afterNextRender, computed, effect, inject, input, signal, untracked, viewChild } from "@angular/core";
import { DomSanitizer, type SafeHtml } from "@angular/platform-browser";
import { Router } from "@angular/router";
import { ApiError } from "@src/api/client";
import type Feature from "ol/Feature";
import {
  changeSettings,
  chooseVariant,
  describeProject,
  listProjects,
  frameUrl,
  readFrames,
  writePainter,
  removePhase,
  readPreviews,
  readSettings,
  readStates,
  startPreview,
  readVariants,
  readWells,
  writeWells,
  layerUrl,
  type BodyInfo,
  type LayerInfo,
  type ProjectInfo,
  type Settings,
  type StepState,
  type Variants,
  type Frames,
  type Well,
} from "../map/api";
import { MapEditor, VIEWS, type Tool, type ViewName } from "../map/editor";
import { GENERATED_COLOUR } from "../map/styles";
import { Grid } from "../shell/grid";
import { MapWidth } from "../shell/new-world-sheet";
import { ProjectState } from "../state/project";
import { Info } from "../shell/info";
import { JobState } from "../state/jobs";
import { desktop } from "../state/project";
import { SheetState } from "../state/sheets";
import { WatchState } from "../state/watch";
import { BASEMAP_PREFERENCE, STACK, lensesOf, type StackLayer } from "./layers";

const PREVIEWED = ["tectonics", "terrain", "climate", "hydrology", "deserts", "networks", "texture"];
const STATE_STEP: Record<string, string> = { painted: "export" };
const COMMAND = /`shamash (map [a-z-]+|create)[^`]*`/g;
const COMMANDS: Record<string, string> = {
  "map plates": "Regenerate plates on Tectonics",
  "map tectonics": "Reconstruct on Tectonics",
  "map terrain": "Generate on Terrain",
  "map climate": "Generate on Climate",
  "map erosion": "Generate on Erosion",
  "map hydrology": "Generate on Hydrology",
  "map deserts": "Generate on Deserts",
  "map networks": "Generate on Networks",
  "map build": "Build… in the logo menu",
  create: "Σ's + on the body",
};
const PREVIEW_DEBOUNCE_MS = 800;

const COLOUR_TOKEN: Record<string, string> = {
  tectonics: "--m-tectonics",
  atmosphere: "--m-atmosphere",
  hydrosphere: "--m-hydrosphere",
  foundation: "--m-foundation",
  ink: "--ink",
};

function obliquePlane() {
  const [side, depth, skew, step] = [200, 52, 60, 40];
  const at = (u: number, v: number) => `${u * side + v * skew} ${v * depth}`;
  return {
    w: side + skew,
    h: depth,
    step,
    outline: `M${at(0, 0)}L${at(1, 0)}L${at(1, 1)}L${at(0, 1)}Z`,
    imageTransform: `matrix(${side} 0 ${skew} ${depth} 0 0)`,
    dot: [side + skew - 4, depth + 9],
  };
}

const PLANE = obliquePlane();
const MARK_LABEL_ROOM_PERCENT = 9;

function dotGrid(size: number, offsets: [number, number][]): [number, number][] {
  return offsets.map(([x, y]) => [x * size, y * size]);
}

const PLACEHOLDER_PATTERNS = [
  { id: "pl-dense4", size: 4, dots: dotGrid(4, [[0, 0], [0.5, 0.5]]), path: "" },
  { id: "pl-dense5", size: 6, dots: dotGrid(6, [[0, 0], [0.5, 0.5]]), path: "" },
  { id: "pl-dense6", size: 8, dots: dotGrid(8, [[0, 0]]), path: "" },
  { id: "pl-hor", size: 6, dots: [], path: "M0 3H6" },
  { id: "pl-ver", size: 6, dots: [], path: "M3 0V6" },
  { id: "pl-bdiag", size: 6, dots: [], path: "M0 6L6 0M-1 1L1 -1M5 7L7 5" },
  { id: "pl-fdiag", size: 6, dots: [], path: "M0 0L6 6M-1 5L1 7M5 -1L7 1" },
  { id: "pl-cross", size: 7, dots: [], path: "M0 3.5H7M3.5 0V7" },
  { id: "pl-diagcross", size: 7, dots: [], path: "M0 0L7 7M7 0L0 7" },
] as const;
const THUMBNAIL_WIDTH = 512;

function thumbnail(url: string): Promise<string> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => {
      const canvas = document.createElement("canvas");
      [canvas.width, canvas.height] = [THUMBNAIL_WIDTH, THUMBNAIL_WIDTH / 2];
      canvas.getContext("2d")!.drawImage(image, 0, 0, canvas.width, canvas.height);
      resolve(canvas.toDataURL("image/png"));
    };
    image.onerror = () => reject(new Error(`could not load ${url}`));
    image.src = url;
  });
}

const VIEW_ICONS: Record<ViewName, string> = {
  equirectangular: '<svg viewBox="0 0 18 18" aria-hidden="true"><rect x="1.5" y="4.5" width="15" height="9" rx="1" /></svg>',
  "north-polar": '<svg viewBox="0 0 18 18" aria-hidden="true"><circle cx="9" cy="9" r="7" /><path d="M9 2v4" /></svg>',
  "south-polar": '<svg viewBox="0 0 18 18" aria-hidden="true"><circle cx="9" cy="9" r="7" /><path d="M9 12v4" /></svg>',
  globe: '<svg viewBox="0 0 18 18" aria-hidden="true"><circle cx="9" cy="9" r="7" /><ellipse cx="9" cy="9" rx="3" ry="7" /><path d="M2 9h14" /></svg>',
};

const WELL_ICONS = {
  eye: '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M1.5 9c2-3.6 4.6-5.2 7.5-5.2S14.5 5.4 16.5 9c-2 3.6-4.6 5.2-7.5 5.2S3.5 12.6 1.5 9z" /><circle cx="9" cy="9" r="2.2" /></svg>',
  up: '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M6 15V3M3.5 5.5L6 3l2.5 2.5M12 15V3M9.5 5.5L12 3l2.5 2.5" /></svg>',
  down: '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M6 3v12M3.5 12.5L6 15l2.5-2.5M12 3v12M9.5 12.5L12 15l2.5-2.5" /></svg>',
  bin: '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M3 5h12M7 5V3h4v2M4.5 5l1 10h7l1-10M7.5 8v4.5M10.5 8v4.5" /></svg>',
  save: '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M3 3h9.5L15 5.5V15H3z" /><path d="M6 3v4h5V3M6 15v-4.5h6V15" /></svg>',
};

@Component({
  selector: "sh-phi",
  imports: [Tip, Grid, Info, MapWidth],
  host: { "(document:keydown)": "onKey($event)" },
  template: `
    @if (missing()) {
      <div class="no-project">
        @if (projects.info()?.has_world) {
          <h2>No maps yet</h2>
          <p class="hint">{{ projects.info()?.name }} holds a world but no maps. Start them for its planet and moons.</p>
          <sh-map-width (done)="load()" />
        } @else {
          <h2><span class="phi">φ</span> needs a project</h2>
          <p class="hint">φ maps the bodies of a project folder, and this server has none open.
            {{ bridge ? "Open a world folder from the logo menu." : "Run the desktop app, or start shamash-server with SHAMASH_PROJECT set to a project folder." }}</p>
        }
      </div>
    }
    <div class="mapping" [style.display]="missing() ? 'none' : null">
      <div class="stack-wrap">
        <svg class="defs" aria-hidden="true"><defs>
          <linearGradient id="half-accent"><stop offset="0.5" stop-color="var(--accent)" /><stop offset="0.5" stop-color="var(--ground)" /></linearGradient>
          @for (pattern of PLACEHOLDER_PATTERNS; track pattern.id) {
            <pattern [attr.id]="pattern.id" patternUnits="userSpaceOnUse" [attr.width]="pattern.size" [attr.height]="pattern.size">
              @for (d of pattern.dots; track $index) { <rect class="pattern-ink" [attr.x]="d[0]" [attr.y]="d[1]" width="1.2" height="1.2" /> }
              @if (pattern.path) { <path class="pattern-line" [attr.d]="pattern.path" /> }
            </pattern>
          }
        </defs></svg>
        <div class="sh-layers" role="group" aria-label="Layers" [style.height.px]="PLANE.h + (stackTopDown().length - 1) * PLANE.step">
          @for (s of stackTopDown(); track s.layer.id; let i = $index) {
            <button class="sh-layer" [attr.aria-pressed]="s.layer.id === layer()" [attr.aria-label]="s.title" [style.z-index]="stackTopDown().length - i" (click)="pick(s.layer.id)">
              <svg [attr.viewBox]="'0 0 ' + PLANE.w + ' ' + PLANE.h" aria-hidden="true">
                <path class="plane" [attr.d]="PLANE.outline" />
                @if (planeImages()[s.layer.id]; as image) {
                  <image [attr.href]="image" x="0" y="0" width="1" height="1" preserveAspectRatio="none" [attr.transform]="PLANE.imageTransform" />
                } @else {
                  <path class="placeholder" [attr.d]="PLANE.outline" [attr.fill]="'url(#' + placeholderPattern(i) + ')'" />
                }
                <path class="rim" [attr.d]="PLANE.outline" />
                <g class="dot-hit">
                  <circle [class]="'dot ' + s.dot" [attr.cx]="PLANE.dot[0]" [attr.cy]="PLANE.dot[1]" r="3.5" />
                  @if (s.state) { <text class="state-word" [attr.x]="PLANE.dot[0] + 8" [attr.y]="PLANE.dot[1] + 3">{{ s.state }}</text> }
                </g>
              </svg>
              <span class="label"><span class="sh-micro">{{ s.layer.name }}</span></span>
            </button>
          }
          @if (chosenIndex() >= 0) {
            <svg class="selector" [attr.viewBox]="'0 0 ' + PLANE.w + ' ' + PLANE.h" aria-hidden="true" [style.transform]="'translateY(' + chosenIndex() * PLANE.step + 'px)'">
              <path [attr.d]="PLANE.outline" />
            </svg>
          }
        </div>
      </div>

      <div class="mapcol">
        <div class="mapframe">
          <div class="mapbox">
            <div #map class="olmap"></div>
            <span class="mapbadge sh-micro">{{ badge() }}</span>
            <span class="cursor sh-micro">{{ cursorText() }}</span>
            @if (jobs.running()) {
              <div class="building"><i [style.width.%]="progress()"></i></div>
            }
          </div>
          <div class="bottombar">
            @if (current().variants) {
              <div class="sh-grid" shGrid role="group" aria-label="Variants">
                @for (n of numbers(); track n) {
                  <button class="sh-cell" [attr.aria-pressed]="n === chosen()" [disabled]="busy()" (click)="choose(n)">v{{ n }}</button>
                }
                <button class="sh-cell" [shTip]="'Generate v' + next()" [attr.aria-label]="'Generate v' + next()" [disabled]="busy()" (click)="generate(true)">+</button>
              </div>
            }
            @if (jobs.running()) { <button class="sh-button" (click)="jobs.cancel()">Cancel</button> }
            <div class="sh-grid multi" role="group" aria-label="Layer lenses">
              @for (lens of lenses(); track lens.name) {
                <button class="sh-cell lens" [attr.aria-pressed]="isShown(lens)" (click)="toggle(lens)">{{ lens.name }}</button>
              } @empty {
                <span class="sh-micro faint pad">nothing to show yet</span>
              }
            </div>
            <div class="sh-grid views" shGrid role="group" aria-label="View">
              @for (v of VIEWS; track v) {
                <button class="sh-cell" [attr.aria-pressed]="view() === v" [attr.aria-label]="v" [innerHTML]="VIEW_ICONS[v]" (click)="view.set(v)"></button>
              }
            </div>
          </div>
        </div>
        @if (layer() === "tectonics") {
          <div class="timeline phases">
            <button class="sh-button" [disabled]="!slots().length" (click)="togglePlay()" [attr.aria-label]="playing() ? 'Pause' : 'Play'">{{ playing() ? "❚❚" : "▶" }}</button>
            <button class="sh-button" [shTip]="'Set a marker for ' + nextPhase()" [attr.aria-label]="'Set a marker for ' + nextPhase()" [disabled]="busy() || !canStartPhase()" (click)="addMarker()">+</button>
            <div class="track">
              @for (seg of segments(); track seg.phase) {
                <span class="band" [class.applied]="seg.applied" [style.left.%]="seg.start" [style.width.%]="seg.end - seg.start"></span>
              }
              @if (slots().length) {
                <input class="sh-slider" type="range" min="0" [max]="slots().length - 1" [value]="frameSlot()" [style.width.%]="sliderWidth()" (input)="scrub($event.target)" aria-label="Moment" />
              }
              @for (seg of segments(); track seg.phase; let k = $index) {
                <span class="mark" [class.applied]="seg.applied" [class.up]="seg.up" [class.draggable]="k > 0 && segments()[k - 1].editable" [style.left.%]="seg.start"
                      (pointerdown)="grabMark($event, k)" (pointermove)="moveMark($event)" (pointerup)="dropMark(seg.phase)">
                  <span class="sh-micro">{{ seg.phase }}</span>
                  @if (seg.phase === frames().phase && frames().phases.length > 1 && !seg.planned) {
                    <button class="remove-mark" [shTip]="'Remove ' + seg.phase" [attr.aria-label]="'Remove ' + seg.phase" [disabled]="busy()" (pointerdown)="$event.stopPropagation()" (click)="removingPhase.set(true)">×</button>
                  }
                </span>
              }
              @if (segments().length) {
                <span class="end-mark" [class.draggable]="true" (pointerdown)="grabMark($event, segments().length)" (pointermove)="moveMark($event)" (pointerup)="dropMark(null)">
                  <i></i><span class="sh-micro">0 Ma</span>
                </span>
              }
            </div>
            @if (slots().length) {
              <span class="sh-micro moment">{{ moment() }} Ma{{ frames().phases.length > 1 ? " · " + slot()?.phase : "" }}</span>
            } @else {
              <span class="sh-micro faint">not reconstructed yet</span>
            }
          </div>
          <div class="timeline-actions">
            <button class="sh-button go" [disabled]="busy() || !pending()" (click)="applyPhases()">Apply Phases</button><sh-info [text]="APPLY_HELP" />
            @if (!confirming()) {
              <button class="sh-button" [disabled]="busy() || wellsDirty() || laterPhases()" (click)="platesExist() ? confirming.set(true) : regenerate()">{{ platesExist() ? "Regenerate plates" : "Generate plates" }}</button>
            } @else {
              <button class="sh-button go" (click)="regenerate()">Replace phase-1's plates</button>
              <button class="sh-button" (click)="confirming.set(false)">Keep</button>
            }
            @if (inLatest() && moment() > 0 && moment() < duration()) {
              <button class="sh-button" [disabled]="busy()" (click)="presentAsking.set(true)">Make {{ moment() }} Ma the present</button>
            }
          </div>
          @if (confirming()) { <p class="hint caution">{{ REGENERATE_CAUTION }}</p> }
          @if (presentAsking()) {
            <div class="timeline">
              <span class="hint">The last {{ moment() }} Myr of the history are dropped: the phase ends at this moment, and {{ built() ? "tectonics, terrain and climate rebuild" : "the preview reruns" }}.</span>
              <button class="sh-button go" (click)="makePresent()">Make it the present</button>
              <button class="sh-button" (click)="presentAsking.set(false)">Keep</button>
            </div>
          }
        }
      </div>

      <aside class="mpanel">
        <div>
          <div class="sh-micro">{{ body()?.name ?? "—" }} · layer</div>
          <h1>{{ current().name }}@if (layerHelp()) { <sh-info [text]="layerHelp()" /> }</h1>
          <button class="sh-micro status" shTip="Show the build log" (click)="sheets.open.set('job')">{{ jobLine() || "build log" }}@if (jobs.running()) {<span class="moving-dots" aria-hidden="true"><i></i><i></i><i></i></span>}</button>
        </div>
        @if (message(); as m) { <p class="hint bad">{{ m }}</p> }
        @if (layerState(); as st) {
          @if (st.reason && st.state !== "built") { <p class="hint" [class.warn]="st.state === 'stale'" [class.bad]="st.state === 'blocked'">{{ st.state }} · {{ st.reason }}</p> }
        }

        @if (editLayer(); as edited) {
          <section class="sh-card">
            <span class="title sh-micro">Editing {{ edited.name }}<sh-info [text]="tool() === 'draw' ? 'Click to place vertices, double-click to finish; Esc restarts.' : 'Click a feature to select it, drag its vertices to move them.'" /></span>
            <div class="row-buttons">
              <button class="sh-chip" [attr.aria-pressed]="tool() === 'select'" (click)="chooseEdit(edited.name, 'select')">select · move</button>
              <button class="sh-chip" [attr.aria-pressed]="tool() === 'draw'" (click)="chooseEdit(edited.name, 'draw')">draw {{ edited.geometry === "POINT" ? "point" : "polygon" }}</button>
              <button class="sh-chip" (click)="chooseEdit(null)">done</button>
            </div>
            @if (selected(); as feature) {
              <span class="sh-micro">fid {{ feature.getId() ?? "unsaved" }}</span>
              @for (column of edited.columns; track column.name) {
                <label class="setting"><span class="sh-micro">{{ column.name }}</span>
                  <input type="text" [value]="draft()[column.name] ?? ''" (input)="setDraft(column.name, $event.target)" /></label>
              }
              <div class="row-buttons">
                <button class="sh-button" (click)="saveProperties()">Save</button>
                <button class="sh-button" (click)="deleteSelected()">Delete</button>
              </div>
            }
          </section>
        } @else if (drawings().length) {
          <section class="sh-card">
            <span class="title sh-micro">Drawings</span>
            <div class="row-buttons">
              @for (d of drawings(); track d.name) { <button class="sh-chip" (click)="chooseEdit(d.name)">edit {{ d.name }}</button> }
            </div>
          </section>
        }

        @if (layer() === "tectonics") {
          <section class="sh-card">
            <span class="title sh-micro">Phases · {{ frames().phases.length }}<sh-info [text]="phasesHelp()" /></span>
            <ul class="list">
              @for (p of frames().phases; track p.phase) {
                <li><span>{{ p.phase }}{{ p.phase === frames().phase ? " · latest" : "" }}</span><span>{{ p.duration === null ? "not reconstructed" : p.duration + " Myr" }}@if (p.phase === frames().phase && frames().phases.length > 1) {<button class="remove-phase" [shTip]="'Remove ' + p.phase" [attr.aria-label]="'Remove ' + p.phase" [disabled]="busy()" (click)="removingPhase.set(true)">×</button>}</span></li>
              }
            </ul>
            @if (removingPhase() && frames().phases.length > 1) {
              <p class="hint">{{ frames().phase }} moves to {{ frames().phase }}.removed, and {{ previousPhase() }} is the latest again. Terrain built from it does not turn stale: rebuild it.</p>
              <div class="row-buttons">
                <button class="sh-button danger" (click)="dropPhase()">Remove {{ frames().phase }}</button>
                <button class="sh-button" (click)="removingPhase.set(false)">Keep</button>
              </div>
            }
          </section>
          <section class="sh-card">
            <span class="title sh-micro">Convection wells · {{ wells().length }}<sh-info [text]="wellsHelp()" /></span>
            <div class="sh-grid wells" role="group" aria-label="Convection wells">
              <button class="sh-cell" [attr.aria-pressed]="showWells()" [attr.aria-label]="(showWells() ? 'hide' : 'show') + ' on the map'" [shTip]="(showWells() ? 'hide' : 'show') + ' on the map'" [innerHTML]="WELL_ICONS.eye" (click)="toggleWells()"></button>
              <button class="sh-cell" aria-label="+ upwelling" shTip="+ upwelling" [disabled]="laterPhases()" [innerHTML]="WELL_ICONS.up" (click)="addWell('up')"></button>
              <button class="sh-cell" aria-label="+ downwelling" shTip="+ downwelling" [disabled]="laterPhases()" [innerHTML]="WELL_ICONS.down" (click)="addWell('down')"></button>
              <button class="sh-cell" aria-label="remove the last" shTip="remove the last" [disabled]="!wells().length || laterPhases()" [innerHTML]="WELL_ICONS.bin" (click)="removeWell()"></button>
              <button class="sh-cell" aria-label="Save wells" shTip="Save wells" [disabled]="!wellsDirty()" [innerHTML]="WELL_ICONS.save" (click)="saveWells()"></button>
            </div>
          </section>
        }

        @if (sectionValues(); as values) {
          <section class="sh-card">
            <span class="title sh-micro">Settings</span>
            @for (entry of values; track entry[0]) {
              <label class="setting"><span class="sh-micro">{{ entry[0] }}</span>
                <input type="number" step="any" [value]="entry[1]" (change)="setSetting(entry[0], $event.target)" /></label>
            }
          </section>
        }

        @if (legend().length) {
          <div class="legend">
            <span class="sh-micro">Legend</span>
            @for (item of legend(); track item.name) { <div><i [style.background]="item.colour"></i>{{ item.name }}</div> }
          </div>
        }

        <section class="sh-card exports">
          <span class="title sh-micro">Assemble</span>
          <button class="sh-button" (click)="assembling.set('qgis')">QGIS project <span class="sh-micro">{{ body()?.id }}.qgz</span></button>
          <button class="sh-button" (click)="assembling.set('blender')">Blender scene <span class="sh-micro">all bodies</span></button>
          <button class="sh-button" (click)="assembling.set('inkscape')">Inkscape <span class="sh-micro">map.svg{{ body()?.painter === "inkscape" ? " · paints" : "" }}</span></button>
          <button class="sh-button" (click)="assembling.set('photoshop')">Photoshop <span class="sh-micro">map.psd{{ body()?.painter === "photoshop" ? " · paints" : "" }}</span></button>
        </section>

      </aside>
    </div>

    @if (assembling(); as kind) {
      <div class="sh-page">
      <div class="sheet paged" role="dialog" aria-label="Assemble">
        <button class="sh-cell close" aria-label="Close" (click)="assembling.set(null)">✕</button>
        <div class="tabs sh-grid" shGrid role="tablist" aria-label="Assemble">
          @for (tab of ASSEMBLE_TABS; track tab.kind) {
            <button class="sh-cell" role="tab" [attr.aria-pressed]="kind === tab.kind" (click)="assembling.set(tab.kind)">{{ tab.name }}</button>
          }
        </div>
        @switch (kind) {
          @case ("qgis") {
            <h2>QGIS project<sh-info [text]="qgisHelp()" /></h2>
            <span class="sh-micro">Variant configuration</span>
            @for (row of chosenRows(); track row.step) {
              <div class="row"><span>{{ row.step }}</span><span class="sh-pill" [class.warn]="!row.built">{{ row.built ? "v" + row.chosen : "not built" }}</span></div>
            }
            <div class="row-buttons">
              <button class="sh-button go" [disabled]="!!jobs.refusal()" (click)="assemble(['qgis-inputs', 'qgis'])">Assemble {{ body()?.id }}.qgz</button>
              @if (bridge) { <button class="sh-button" (click)="openFile(body()!.id + '/qgis/' + body()!.id + '.qgz')">Open</button> }
            </div>
          }
          @case ("blender") {
            <h2>Blender scene<sh-info text="One solar-system scene per star first (orbits, habitable zone, frost line and belts, distances as square roots), then the orbit and observer scenes of the mapped planet, into blender/scene.blend." /></h2>
            <div class="row-buttons">
              <button class="sh-button go" [disabled]="!!jobs.refusal()" (click)="assemble(['blender-inputs', 'blender'])">Assemble scene.blend</button>
              @if (bridge) { <button class="sh-button" (click)="openFile('blender/scene.blend')">Open</button> }
            </div>
          }
          @case ("photoshop") {
            <h2>Photoshop<sh-info [text]="photoshopHelp()" /></h2>
            <div class="row-buttons">
              @for (p of PAINTERS; track p) { <button class="sh-chip" [attr.aria-pressed]="body()?.painter === p" (click)="choosePainter(p)">paint in {{ p }}</button> }
            </div>
            @if (body()?.painter === "photoshop") {
              <div class="row-buttons">
                <button class="sh-button" [disabled]="!!jobs.refusal()" (click)="assemble(['refresh'])">Write map.psd</button>
                @if (bridge) { <button class="sh-button" (click)="openFile(body()!.id + '/photoshop/map.psd')">Open map.psd</button> }
                <button class="sh-button go" [disabled]="!!jobs.refusal()" (click)="assemble(['export', 'georeference'])">Export the PNGs</button>
              </div>
            }
          }
          @case ("inkscape") {
            <h2>Inkscape<sh-info [text]="inkscapeHelp()" /></h2>
            <div class="row-buttons">
              @for (p of PAINTERS; track p) { <button class="sh-chip" [attr.aria-pressed]="body()?.painter === p" (click)="choosePainter(p)">paint in {{ p }}</button> }
            </div>
            <div class="row-buttons">
              @if (bridge) { <button class="sh-button" (click)="openFile(body()!.id + '/inkscape/map.svg')">Open map.svg</button> }
              <button class="sh-button go" [disabled]="!!jobs.refusal()" (click)="assemble(['export', 'georeference'])">Export the PNGs</button>
            </div>
          }
        }
        @if (jobs.refusal(); as reason) { <p class="hint">{{ reason }}</p> }
        @if (opened(); as m) { <p class="hint bad">{{ m }}</p> }
      </div>
      </div>
    }
  `,
  styles: `
    :host { display: block; height: 100%; }
    .no-project { max-width: 520px; margin: 18vh auto 0; }
    .no-project .phi { text-transform: none; }
    .no-project h2 { margin: 0 0 12px; font-size: 20px; font-weight: 400; letter-spacing: 0.1em; text-transform: uppercase; }
    .olmap { position: absolute; inset: 0; }
    .mapbadge { left: auto; right: 14px; }
    :host ::ng-deep .sh-scale { position: absolute; left: 16px; bottom: 62px; }
    :host ::ng-deep .sh-scale-inner { border: var(--hairline) solid var(--ink-dim); border-top: none; color: var(--ink-dim); font-family: var(--font-micro); font-weight: 300; font-size: 10px; letter-spacing: 0.14em; text-align: center; }
    .mapbox { width: 100%; height: 100%; aspect-ratio: auto; }
    .lens { padding: 0 10px; font-size: 10px; }
    .pad { padding: 8px 10px; }
    .faint { color: var(--ink-faint); }
    .warn { color: var(--warn); }
    .bad { color: var(--bad); }
    .bad { color: var(--bad); }
    .status { all: unset; display: block; margin-top: 6px; color: var(--accent-ink); cursor: pointer; font-family: var(--font-micro); font-size: 10px; letter-spacing: 0.14em; text-transform: uppercase; }
    .status:hover { text-decoration: underline; }
    .moving-dots { display: inline-flex; gap: 2px; margin-left: 5px; vertical-align: middle; }
    .moving-dots i { width: 3px; height: 3px; border-radius: 50%; background: currentColor; animation: sh-moving-dot 900ms ease-in-out infinite; }
    .moving-dots i:nth-child(2) { animation-delay: 150ms; }
    .moving-dots i:nth-child(3) { animation-delay: 300ms; }
    @keyframes sh-moving-dot { 0%, 100% { opacity: 0.2; transform: translateY(0); } 50% { opacity: 1; transform: translateY(-2px); } }
    @media (prefers-reduced-motion: reduce) { .moving-dots i { animation: none; opacity: 0.6; } }
    .group { display: grid; gap: 8px; }
    .row-buttons { display: flex; flex-wrap: wrap; gap: 6px; }
    .setting { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
    .setting input { width: 11ch; font: inherit; font-size: 13px; text-align: right; color: var(--on-ink); background: var(--ink); border: none; border-radius: 3px; padding: 3px 10px; font-variant-numeric: tabular-nums; }
    .defs { position: absolute; width: 0; height: 0; }
    .bottombar { position: absolute; left: 12px; right: 12px; bottom: 12px; display: flex; justify-content: center; align-items: center; gap: 10px; pointer-events: none; }
    .bottombar > * { pointer-events: auto; }
    .bottombar .sh-cell { min-width: 40px; padding: 0 9px; font: 600 11px var(--font-ui); }
    .views .sh-cell { min-width: 34px; }
    .views ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; }
    .cursor { position: absolute; right: 14px; bottom: 60px; color: var(--ink-dim); pointer-events: none; }
    .sh-pill.warn { color: var(--warn); }
    .sh-layer .label { align-items: baseline; }
    .moment { min-width: 7ch; text-align: right; }
    .track { position: relative; flex: 1; height: 44px; margin-right: 56px; }
    .track .band { position: absolute; top: 20px; height: 4px; border-radius: 2px; background: var(--hair); }
    .track .band.applied { background: var(--hair-strong); }
    .track .sh-slider { position: absolute; left: 0; top: 13px; margin: 0; }
    .mark { position: absolute; top: 0; height: 36px; transform: translateX(-1px); border-left: 1.5px solid var(--ink); padding-left: 4px; white-space: nowrap; touch-action: none; }
    .mark .sh-micro { position: absolute; left: 5px; bottom: -6px; color: var(--ink); cursor: pointer; }
    .mark.applied { border-left-color: var(--accent); }
    .mark.applied .sh-micro { color: var(--accent-ink); }
    .mark.draggable { cursor: ew-resize; }
    .mark.up .sh-micro { bottom: auto; top: -14px; }
    .mark.up .remove-mark { top: -28px; }
    .remove-mark { all: unset; position: absolute; left: -5px; top: -14px; font-size: 12px; line-height: 1; color: var(--ink-dim); cursor: pointer; opacity: 0; transition: opacity var(--dur-fast) var(--ease); }
    .mark:hover .remove-mark { opacity: 1; }
    .remove-mark:hover { color: var(--bad); }
    .end-mark { position: absolute; left: 100%; top: 14px; transform: translateX(-8px); display: flex; align-items: center; gap: 6px; cursor: ew-resize; touch-action: none; white-space: nowrap; }
    .end-mark i { width: 12px; height: 12px; border-radius: 50%; border: 1.5px solid var(--ink); background: var(--ground); box-sizing: border-box; box-shadow: inset 0 0 0 3px var(--ground), inset 0 0 0 6px var(--ink); }
    .timeline.phases { grid-template-columns: auto auto 1fr auto; }
    .timeline-actions { display: flex; justify-content: center; align-items: center; gap: 8px; margin-top: 4px; }
    .caution { text-align: center; color: var(--warn); }
    .remove-phase { all: unset; margin-left: 8px; cursor: pointer; color: var(--ink-dim); }
    .remove-phase:hover { color: var(--bad); }
    .wells .sh-cell { min-width: 34px; }
    .wells ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; stroke-linecap: round; stroke-linejoin: round; }
  `,
})
export class PhiPage {
  protected readonly jobs = inject(JobState);
  private readonly watch = inject(WatchState);
  private watched: string | null = null;
  private shownKey = "";
  private readonly router = inject(Router);
  readonly bodyParam = input<string>("", { alias: "body" });
  readonly layerParam = input<string>("tectonics", { alias: "layer" });
  protected readonly VIEWS = VIEWS;
  protected readonly PLANE = PLANE;
  protected readonly chosenIndex = computed(() => this.stackTopDown().findIndex((s) => s.layer.id === this.layer()));

  protected readonly project = signal<ProjectInfo | null>(null);
  protected readonly projects = inject(ProjectState);
  protected readonly missing = signal(false);
  protected readonly variants = signal<Variants | null>(null);
  protected readonly settings = signal<Settings | null>(null);
  protected readonly view = signal<ViewName>("equirectangular");
  private readonly globeCentre = signal<[number, number]>([0, 0]);
  protected readonly VIEW_ICONS = Object.fromEntries(
    Object.entries(VIEW_ICONS).map(([view, svg]) => [view, inject(DomSanitizer).bypassSecurityTrustHtml(svg)]),
  ) as Record<ViewName, SafeHtml>;
  protected readonly basemap = signal<string | null>(null);
  protected readonly shown = signal<ReadonlySet<string>>(new Set());
  protected readonly editing = signal<string | null>(null);
  protected readonly tool = signal<Tool>("select");
  protected readonly selected = signal<Feature | null>(null);
  protected readonly draft = signal<Record<string, string>>({});
  protected readonly message = signal<string | null>(null);
  protected readonly cursor = signal<[number, number] | null>(null);
  protected readonly frames = signal<Frames>({ phase: "", times: [], preview: false, phases: [] });
  protected readonly slots = computed(() =>
    this.frames()
      .phases.flatMap((p) => p.times.map((time) => ({ phase: p.phase, time, age: time + p.offset })))
      .sort((a, b) => b.age - a.age),
  );
  protected readonly slot = computed((): { phase: string; time: number; age: number } | undefined => this.slots()[this.frameSlot()]);
  protected readonly planned = signal<number[]>([]);
  protected readonly latestDraft = signal<number | null>(null);
  private applying: number[] = [];
  private markersOf = "";
  private grabbed: { index: number; x: number; duration: number; myrPerPx: number; moved: boolean } | null = null;
  protected readonly segments = computed(() => {
    const phases = this.frames().phases;
    const applied = phases.map((p, i) => {
      const latest = i === phases.length - 1;
      const draft = latest ? this.latestDraft() : null;
      return { phase: p.phase, duration: draft ?? p.duration ?? this.duration(), applied: p.duration !== null && draft === null, editable: latest, planned: false };
    });
    const last = Number((phases.at(-1)?.phase ?? "phase-0").replace("phase-", ""));
    const planned = this.planned().map((duration, j) => ({ phase: `phase-${last + j + 1}`, duration, applied: false, editable: true, planned: true }));
    const all = [...applied, ...planned];
    const total = all.reduce((sum, s) => sum + s.duration, 0) || 1;
    let at = 0;
    let previous: { start: number; up: boolean } | null = null;
    return all.map((s) => {
      const start = (100 * at) / total;
      at += s.duration;
      const up = previous !== null && start - previous.start < MARK_LABEL_ROOM_PERCENT && !previous.up;
      previous = { start, up };
      return { ...s, start, end: (100 * at) / total, up };
    });
  });
  protected readonly sliderWidth = computed(() => {
    const total = this.segments().reduce((sum, s) => sum + s.duration, 0) || 1;
    return (100 * this.frames().phases.reduce((sum, p) => sum + (p.duration ?? 0), 0)) / total;
  });
  protected readonly platesExist = computed(() => this.stateOf("tectonics")?.state !== "blocked");
  protected readonly pending = computed(
    () =>
      this.latestDraft() !== null ||
      this.planned().length > 0 ||
      (this.frames().phases.at(-1)?.duration ?? null) === null ||
      this.stateOf("tectonics")?.state === "stale",
  );
  protected readonly inLatest = computed(() => this.slot()?.phase === this.frames().phase);
  protected readonly laterPhases = computed(() => this.frames().phases.length > 1);
  protected readonly nextPhase = computed(() => `phase-${Number(this.frames().phase.replace("phase-", "") || 1) + this.planned().length + 1}`);
  protected readonly previousPhase = computed(() => this.frames().phases.at(-2)?.phase ?? "");
  protected readonly canStartPhase = computed(() => this.built() && !this.frames().preview && this.frames().times.length > 0);
  protected readonly removingPhase = signal(false);
  private readonly framesVersion = signal(0);
  protected readonly previewing = signal<{ body: string; step: string; error: string | null; running: boolean } | null>(null);
  private previewTimer = 0;
  private previewedKey = "";
  protected readonly frameSlot = signal(0);
  protected readonly playing = signal(false);
  protected readonly wells = signal<Well[]>([]);
  protected readonly wellsDirty = signal(false);
  protected readonly showWells = signal(true);
  protected readonly confirming = signal(false);
  protected readonly presentAsking = signal(false);
  protected readonly duration = computed(() => this.settings()?.["tectonics"]?.["duration"] ?? 0);
  protected readonly moment = computed(() => this.slot()?.age ?? 0);
  private player?: ReturnType<typeof setInterval>;
  private lastJob: "plates" | "next-phase" | "other" = "other";
  protected readonly assembling = signal<"qgis" | "blender" | "inkscape" | "photoshop" | null>(null);
  protected readonly PAINTERS = ["inkscape", "photoshop"];
  protected readonly PLACEHOLDER_PATTERNS = PLACEHOLDER_PATTERNS;
  protected readonly WELL_ICONS = Object.fromEntries(Object.entries(WELL_ICONS).map(([name, svg]) => [name, inject(DomSanitizer).bypassSecurityTrustHtml(svg)])) as Record<keyof typeof WELL_ICONS, SafeHtml>;
  protected readonly APPLY_HELP =
    "Computes how the plates move through each phase that is not applied yet: a phase starts from the present of the one before and runs for its duration. Applied phases stay as they are, except the latest when its duration changed.";
  protected readonly REGENERATE_CAUTION = "New plates replace phase-1's. A drawn plates.gpkg is kept as plates.gpkg.bak; then the phases are applied again.";

  protected placeholderPattern(index: number): string {
    return PLACEHOLDER_PATTERNS[index % PLACEHOLDER_PATTERNS.length].id;
  }
  protected readonly ASSEMBLE_TABS = [
    { kind: "qgis", name: "QGIS project" },
    { kind: "blender", name: "Blender scene" },
    { kind: "inkscape", name: "Inkscape" },
    { kind: "photoshop", name: "Photoshop" },
  ] as const;
  protected readonly opened = signal<string | null>(null);
  protected readonly sheets = inject(SheetState);
  protected readonly bridge = desktop;
  protected readonly chosenRows = computed(() =>
    Object.entries(this.variants()?.steps ?? {}).map(([step, v]) => ({ step, chosen: v.chosen, built: v.numbers.includes(v.chosen) })),
  );

  private readonly showKey = computed(() => {
    const [project, body] = [this.project(), this.body()];
    const centre = this.view() === "globe" ? `/${this.globeCentre().join(",")}` : "";
    return project && body ? `${project.name}/${body.id}/${this.view()}${centre}` : "";
  });
  protected readonly body = computed<BodyInfo | null>(() => {
    const project = this.project();
    return project?.bodies.find((b) => b.id === this.bodyParam()) ?? project?.bodies.find((b) => b.id === project.planet) ?? null;
  });
  protected readonly layer = computed(() => (STACK.some((s) => s.id === this.layerParam()) ? this.layerParam() : "tectonics"));
  protected readonly current = computed<StackLayer>(() => STACK.find((s) => s.id === this.layer())!);
  protected readonly lenses = computed(() => lensesOf(this.current(), this.body()?.layers ?? []));
  protected readonly drawings = computed(() => this.lenses().filter((l) => l.editable));
  protected readonly editLayer = computed(() => this.body()?.layers.find((l) => l.editable && l.name === this.editing()) ?? null);
  protected readonly numbers = computed(() => this.variants()?.steps[this.layer()]?.numbers ?? []);
  protected readonly chosen = computed(() => this.variants()?.steps[this.layer()]?.chosen ?? 1);
  protected readonly next = computed(() => Math.max(0, ...this.numbers()) + 1);
  protected readonly states = signal<StepState[]>([]);
  protected readonly layerState = computed(() => this.stateOf(this.layer()));
  protected readonly planeImages = signal<Record<string, string>>({});
  private readonly thumbnails = new Map<string, Promise<string>>();

  private loadPlaneImages(project: ProjectInfo, body: BodyInfo): void {
    for (const stack of STACK) {
      const rasters = lensesOf(stack, body.layers).filter((l) => l.kind === "raster");
      const raster = rasters.find((l) => BASEMAP_PREFERENCE.includes(l.name)) ?? rasters[0];
      if (!raster) {
        this.planeImages.update((images) => ({ ...images, [stack.id]: "" }));
        continue;
      }
      const url = layerUrl(project, body, "raster", raster.name);
      if (!this.thumbnails.has(url)) this.thumbnails.set(url, thumbnail(url));
      this.thumbnails
        .get(url)!
        .then((image) => this.planeImages.update((images) => ({ ...images, [stack.id]: image })))
        .catch((error: Error) => this.message.set(error.message));
    }
  }

  protected readonly stackTopDown = computed(() =>
    [...STACK].reverse().map((layer) => {
      const numbers = this.variants()?.steps[layer.id]?.numbers ?? [];
      const state = this.stateOf(layer.id);
      const built = layer.variants ? (numbers.length ? `${numbers.length} variant${numbers.length > 1 ? "s" : ""} built` : "Not built yet") : layer.name;
      const title = state ? `${built} · ${state.state}${state.reason ? ": " + state.reason : ""}` : built;
      return { layer, title, state: state?.state ?? "", dot: this.dotOf(layer.id, state, numbers.length > 0) };
    }),
  );

  private dotOf(layer: string, state: StepState | undefined, built: boolean): string {
    if (state?.state === "stale") return "stale";
    if (state?.state === "off" || state?.state === "blocked") return "off";
    if (state?.state === "built" || built) return "built";
    const previewed = layer === "tectonics" ? this.frames().preview : (this.body()?.layers ?? []).some((l) => l.step === layer && l.preview);
    return previewed ? "preview" : "ready";
  }

  protected jumpTo(phase: string): void {
    const slot = this.slots().findIndex((s) => s.phase === phase);
    if (slot >= 0) this.frameSlot.set(slot);
  }

  private stateOf(layer: string): StepState | undefined {
    const state = this.states().find((s) => s.step === (STATE_STEP[layer] ?? layer));
    return state && { ...state, reason: state.reason && state.reason.replace(COMMAND, (found, name: string) => COMMANDS[name] ?? found) };
  }
  protected readonly sectionValues = computed(() => {
    const section = this.settings()?.[this.layer()];
    return section ? Object.entries(section).filter(([key]) => !(this.layer() === "tectonics" && key === "duration")) : null;
  });
  protected readonly busy = computed(() => this.jobs.running());
  protected readonly layerHelp = computed(() =>
    [
      this.layer() === "painted" ? `Painted in ${this.body()?.painter === "photoshop" ? "Photoshop" : "Inkscape"} over the texture, exported by Build.` : "",
      this.showsPreview()
        ? `A preview at a coarse resolution, from the current settings. ${this.current().variants ? "+ under the map builds it at the settings' resolution." : "Regenerate plates builds them at full resolution."}`
        : "",
    ].filter(Boolean).join(" "),
  );
  protected readonly phasesHelp = computed(
    () =>
      `+ beside play sets a marker for ${this.nextPhase()} after ${this.segments().at(-1)?.phase ?? this.frames().phase}'s present. Drag a marker or the 0 Ma end to set the duration of the phase it ends; Apply Phases runs what is not applied yet. × above the latest mark, or in this card, removes the latest phase.`,
  );
  protected readonly wellsHelp = computed(() =>
    this.laterPhases()
      ? "Plates are generated for phase-1 only; a later phase exists."
      : this.built()
        ? "Drag a well on the map, save, then regenerate the plates to let them follow."
        : "The preview follows the wells by itself; Regenerate plates builds them at full resolution.",
  );
  protected readonly qgisHelp = computed(
    () => `Built from the chosen variant of each layer, as map.yml records them, into ${this.body()?.id}/qgis/${this.body()?.id}.qgz. shamash never talks to QGIS; it reads what you save.`,
  );
  protected readonly photoshopHelp = computed(
    () =>
      `Paint ${this.body()?.id}/photoshop/map.psd. shamash's layers end in "(shamash)" and are redrawn by Write: the DEM, water and night lights. A layer named height, water, night or clouds, or starting with one of them, is that channel, exported even when hidden; everything else visible is the map, except layers starting with "guide". Export reads the saved file into the PNGs the Painted layer, QGIS and Blender read.`,
  );
  protected readonly inkscapeHelp = computed(
    () => `Paint ${this.body()?.id}/inkscape/map.svg; Export writes its PNGs, which the Painted layer, QGIS and Blender read. Open uses the app your desktop gives .svg files, which may be a browser.`,
  );
  protected readonly progress = computed(() => {
    const step = this.jobs.step();
    return step ? ((step.number - 1) / step.total) * 100 : 5;
  });
  protected readonly built = computed(() =>
    this.layer() === "tectonics" ? this.frames().times.length > 0 && !this.frames().preview : this.numbers().length > 0,
  );
  protected readonly previewable = computed(() => PREVIEWED.includes(this.layer()));
  protected readonly showsPreview = computed(
    () =>
      !this.built() &&
      ((this.layer() === "tectonics" && this.frames().preview) || (this.body()?.layers ?? []).some((l) => l.step === this.layer() && l.preview)),
  );
  protected readonly badge = computed(() => {
    const preview = this.previewing();
    if (preview?.running && preview.step === this.layer()) return "previewing…";
    if (this.showsPreview()) return "preview · coarse";
    const state = this.layerState()?.state;
    if (state === "blocked" || state === "off") return state;
    if (!this.current().variants) return state === "stale" ? `${this.current().name} · stale` : this.current().name;
    return this.numbers().length ? `v${this.chosen()} · ${state === "stale" ? "stale" : "built"}` : this.previewable() ? "no preview yet" : "not built";
  });
  protected readonly jobLine = computed(() => {
    const job = this.jobs.job();
    if (!job) return "";
    const step = this.jobs.step();
    if (job.state === "running") return step ? `building ${step.number}/${step.total} · ${step.label}` : "building";
    const error = [...this.jobs.log()].reverse().find((l) => l.level === "ERROR");
    return job.state === "failed" && error ? `failed · ${error.message}` : `last job ${job.state}`;
  });
  protected readonly legend = computed(() =>
    this.lenses()
      .filter((l) => l.kind === "vector" && !l.editable && this.shown().has(l.name))
      .map((l) => ({ name: l.name, colour: `var(${COLOUR_TOKEN[GENERATED_COLOUR[l.name] ?? "ink"]})` })),
  );
  protected readonly cursorText = computed(() => {
    const at = this.cursor();
    return at ? `lon ${at[0].toFixed(3)} · lat ${at[1].toFixed(3)}` : "lon — · lat —";
  });

  private readonly target = viewChild.required<ElementRef<HTMLElement>>("map");
  private readonly ready = signal(false);
  private editor: MapEditor | null = null;
  private wasRunning = false;

  constructor() {
    this.load();
    const destroyRef = inject(DestroyRef);
    afterNextRender(() => {
      this.editor = new MapEditor(this.target().nativeElement, {
        selected: (feature) => this.select(feature),
        failed: (error) => this.message.set(error.message),
        cursor: (at) => this.cursor.set(at),
        recentred: (at) => this.globeCentre.set(at),
      });
      const theme = new MutationObserver(() => this.editor?.themeChanged());
      theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
      destroyRef.onDestroy(() => {
        theme.disconnect();
        this.editor?.dispose();
      });
      this.ready.set(true);
    });
    effect(() => {
      const [ready, key] = [this.ready(), this.showKey()];
      if (ready && key) untracked(() => this.show(this.project()!, this.body()!, this.view()));
    });
    effect(() => {
      const body = this.body();
      if (body && this.shownKey === untracked(this.showKey)) untracked(() => this.refreshed(body));
    });
    effect(() => {
      const [project, body, layer, built, running] = [this.project(), this.body(), this.layer(), this.built(), this.jobs.running()];
      const known = layer === "tectonics" ? this.frames().phase !== "" : this.variants() !== null;
      if (!project || !body || running || built || !known || !PREVIEWED.includes(layer)) return;
      const key = `${project.name}/${body.id}/${layer}`;
      if (key === this.previewedKey) return;
      this.previewedKey = key;
      untracked(() => this.requestPreview(body.id, layer));
    });
    effect(() => {
      const print = this.watch.fingerprint();
      const body = untracked(this.body);
      if (!print || !body || this.jobs.running()) return;
      const seen = JSON.stringify(print.bodies[body.id] ?? null);
      if (this.watched !== null && seen !== this.watched) untracked(() => this.load());
      this.watched = seen;
    });
    effect(() => {
      const body = this.body();
      const project = this.project();
      if (body && project && body.id !== this.bodyParam()) this.router.navigate(["/phi", body.id, this.layer()], { replaceUrl: true });
      if (body && project) untracked(() => this.loadBody(project.name, body.id));
    });
    effect(() => {
      const running = this.jobs.running();
      if (this.wasRunning && !running) untracked(() => this.afterJob());
      this.wasRunning = running;
    });
    effect(() => {
      const [ready, project, body, tectonic] = [this.ready(), this.project(), this.body(), this.layer() === "tectonics"];
      if (ready && project && body) untracked(() => (tectonic ? this.loadTectonics(project.name, body.id) : this.leaveTectonics()));
    });
    effect(() => {
      const [project, body, slot, tectonic, ready] = [this.project(), this.body(), this.slot(), this.layer() === "tectonics", this.ready()];
      if (!ready || !project || !body) return;
      untracked(() => this.editor?.setFrame(tectonic && slot ? this.frameOf(project.name, body.id, slot) : null));
    });
    destroyRef.onDestroy(() => clearInterval(this.player));
    effect(() => {
      this.layer();
      untracked(() => this.chooseEdit(null));
    });
  }

  protected pick(layer: string): void {
    const body = this.body();
    if (body) this.router.navigate(["/phi", body.id, layer]);
  }

  protected isShown(lens: LayerInfo): boolean {
    return lens.kind === "raster" ? this.basemap() === lens.name : this.shown().has(lens.name);
  }

  protected toggle(lens: LayerInfo): void {
    if (lens.kind === "raster") {
      this.basemap.set(this.basemap() === lens.name ? null : lens.name);
      this.editor?.setBasemap(this.basemap());
      return;
    }
    const visible = !this.shown().has(lens.name);
    this.shown.update((names) => {
      const next = new Set(names);
      if (visible) next.add(lens.name);
      else next.delete(lens.name);
      return next;
    });
    if (lens.editable) this.editor?.setEditableVisible(lens.name, visible);
    else this.editor?.setGenerated(lens.name, visible);
  }

  protected choose(number: number): void {
    const [project, body] = [this.project(), this.body()];
    if (!project || !body) return;
    this.run(chooseVariant(project.name, body.id, this.layer(), number).then(() => this.load()));
  }

  protected generate(newVariant: boolean): void {
    const refusal = this.jobs.refusal();
    if (refusal) {
      this.message.set(refusal);
      return;
    }
    this.message.set(null);
    this.jobs.start([this.layer()], newVariant);
  }

  protected togglePlay(): void {
    if (this.playing()) {
      clearInterval(this.player);
      this.playing.set(false);
      return;
    }
    this.playing.set(true);
    this.player = setInterval(() => this.frameSlot.update((slot) => (slot + 1) % Math.max(1, this.slots().length)), 400);
  }

  protected scrub(target: EventTarget | null): void {
    this.frameSlot.set((target as HTMLInputElement).valueAsNumber);
  }

  protected makePresent(): void {
    const [project, body, moment, built] = [this.project(), this.body(), this.slot()?.time ?? 0, this.built()];
    this.presentAsking.set(false);
    if (!project || !body) return;
    const refusal = built ? this.jobs.refusal() : null;
    if (refusal) return this.message.set(refusal);
    this.playing.set(false);
    this.run(
      changeSettings(project.name, body.id, "tectonics", { duration: this.duration() - moment }).then((settings) => {
        this.settings.set(settings);
        this.frameSlot.set(Math.max(0, this.slots().length - 1));
        if (!built) return this.requestPreview(body.id, "tectonics");
        this.lastJob = "other";
        void this.jobs.start(["tectonics", "terrain", "climate"]);
      }),
    );
  }

  protected addMarker(): void {
    this.planned.update((planned) => [...planned, this.duration()]);
  }

  protected grabMark(event: PointerEvent, mark: number): void {
    const segments = this.segments();
    const index = mark - 1;
    if (index < 0 || !segments[index]?.editable) return;
    const track = (event.currentTarget as HTMLElement).closest(".track")!.getBoundingClientRect();
    const total = segments.reduce((sum, s) => sum + s.duration, 0);
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    this.grabbed = { index, x: event.clientX, duration: segments[index].duration, myrPerPx: total / track.width, moved: false };
  }

  protected moveMark(event: PointerEvent): void {
    const grabbed = this.grabbed;
    if (!grabbed) return;
    const dx = event.clientX - grabbed.x;
    if (Math.abs(dx) > 2) grabbed.moved = true;
    const step = this.settings()?.["tectonics"]?.["step"] ?? 1;
    this.setDuration(grabbed.index, Math.max(step, Math.round((grabbed.duration + dx * grabbed.myrPerPx) / step) * step));
  }

  protected dropMark(phase: string | null): void {
    const moved = this.grabbed?.moved ?? false;
    this.grabbed = null;
    if (!moved && phase) this.jumpTo(phase);
  }

  private setDuration(index: number, duration: number): void {
    const phases = this.frames().phases;
    if (index < phases.length) {
      this.latestDraft.set(duration === phases[index].duration ? null : duration);
      return;
    }
    this.planned.update((planned) => planned.map((d, j) => (j === index - phases.length ? duration : d)));
  }

  protected applyPhases(): void {
    const [project, body] = [this.project(), this.body()];
    if (!project || !body) return;
    const draft = this.latestDraft();
    this.playing.set(false);
    if (!this.built()) {
      if (draft === null) return this.requestPreview(body.id, "tectonics");
      this.run(
        changeSettings(project.name, body.id, "tectonics", { duration: draft }).then((settings) => {
          this.settings.set(settings);
          this.latestDraft.set(null);
          this.requestPreview(body.id, "tectonics");
        }),
      );
      return;
    }
    const refusal = this.jobs.refusal();
    if (refusal) return this.message.set(refusal);
    this.applying = [...this.planned()];
    const latest = this.frames().phases.at(-1);
    if (draft === null && latest?.duration != null && this.stateOf("tectonics")?.state !== "stale") return this.nextPlanned();
    this.run(
      changeSettings(project.name, body.id, "tectonics", { duration: draft ?? this.duration() }).then((settings) => {
        this.settings.set(settings);
        this.latestDraft.set(null);
        this.lastJob = "other";
        this.jobs.start(["tectonics"]);
      }),
    );
  }

  private nextPlanned(): void {
    const [project, body] = [this.project(), this.body()];
    const duration = this.applying.shift();
    if (!project || !body || duration === undefined) return;
    this.run(
      changeSettings(project.name, body.id, "tectonics", { duration }).then((settings) => {
        this.settings.set(settings);
        this.planned.update((planned) => planned.slice(1));
        this.lastJob = "next-phase";
        this.jobs.start(null, false, false, true);
      }),
    );
  }

  protected toggleWells(): void {
    this.showWells.update((shown) => !shown);
    this.drawWells();
  }

  protected addWell(kind: "up" | "down"): void {
    const [lon, lat] = this.editor?.centre() ?? [0, 0];
    this.wells.update((wells) => [...wells, { lon: Number(lon.toFixed(2)), lat: Number(lat.toFixed(2)), kind }]);
    this.wellsEdited();
    this.showWells.set(true);
    this.drawWells();
  }

  protected removeWell(): void {
    this.wells.update((wells) => wells.slice(0, -1));
    this.wellsEdited();
    this.drawWells();
  }

  protected saveWells(): void {
    const [project, body] = [this.project(), this.body()];
    if (!project || !body) return;
    this.run(
      writeWells(project.name, body.id, this.wells()).then((wells) => {
        this.wells.set(wells);
        this.wellsDirty.set(false);
      }),
    );
  }

  protected regenerate(): void {
    this.confirming.set(false);
    const refusal = this.jobs.refusal();
    if (refusal) return this.message.set(refusal);
    this.lastJob = "plates";
    this.jobs.start(null, false, true);
  }


  protected dropPhase(): void {
    const [project, body] = [this.project(), this.body()];
    this.removingPhase.set(false);
    if (!project || !body) return;
    this.playing.set(false);
    clearInterval(this.player);
    this.run(
      removePhase(project.name, body.id, this.frames().phase).then((frames) => {
        this.showFrames(frames);
        this.load();
      }),
    );
  }

  private frameOf(project: string, body: string, slot: { phase: string; time: number }) {
    return {
      plates: frameUrl(project, body, slot.phase, slot.time, "plates", this.framesVersion()),
      continents: frameUrl(project, body, slot.phase, slot.time, "continents", this.framesVersion()),
    };
  }

  private showFrames(frames: Frames): void {
    const count = this.slots().length;
    this.frames.set(frames);
    this.framesVersion.set(Date.now());
    const slots = this.slots().length;
    this.frameSlot.set(slots !== count ? Math.max(0, slots - 1) : Math.min(this.frameSlot(), Math.max(0, slots - 1)));
  }

  private afterJob(): void {
    const succeeded = this.jobs.job()?.state === "succeeded";
    if ((this.lastJob === "plates" || this.lastJob === "next-phase") && succeeded) {
      this.lastJob = "other";
      this.jobs.start(["tectonics"]);
      return;
    }
    this.lastJob = "other";
    if (!succeeded) this.applying = [];
    if (succeeded && this.applying.length) this.nextPlanned();
    this.load();
  }

  private loadTectonics(project: string, body: string): void {
    if (this.markersOf !== `${project}/${body}`) {
      this.markersOf = `${project}/${body}`;
      this.planned.set([]);
      this.latestDraft.set(null);
      this.applying = [];
    }
    this.run(
      Promise.all([readFrames(project, body), readWells(project, body)]).then(([frames, wells]) => {
        this.showFrames(frames);
        this.wells.set(wells);
        this.wellsDirty.set(false);
        this.drawWells();
      }),
    );
  }

  private leaveTectonics(): void {
    clearInterval(this.player);
    this.playing.set(false);
    this.editor?.setWells(null, () => undefined);
  }

  private drawWells(): void {
    this.editor?.setWells(this.showWells() && this.layer() === "tectonics" ? this.wells() : null, (wells) => {
      this.wells.set(wells);
      this.wellsEdited();
    });
  }

  private wellsEdited(): void {
    this.wellsDirty.set(true);
    const [project, body] = [this.project(), this.body()];
    if (this.built() || !project || !body) return;
    clearTimeout(this.previewTimer);
    this.previewTimer = window.setTimeout(() => {
      this.previewing.set({ body: body.id, step: "tectonics", error: null, running: true });
      this.run(
        writeWells(project.name, body.id, this.wells())
          .then((wells) => {
            this.wells.set(wells);
            this.wellsDirty.set(false);
            return startPreview(body.id, "tectonics");
          })
          .then(() => this.followPreview(body.id, "tectonics")),
      );
    }, PREVIEW_DEBOUNCE_MS);
  }

  protected assemble(steps: string[]): void {
    this.opened.set(null);
    this.jobs.start(steps);
  }

  protected choosePainter(painter: string): void {
    const [project, body] = [this.project(), this.body()];
    if (!project || !body) return;
    this.run(writePainter(project.name, body.id, painter).then(() => this.load()));
  }

  protected openFile(relative: string): void {
    this.opened.set(null);
    desktop!.openInProject(relative).then((error) => this.opened.set(error || null));
  }

  protected setSetting(key: string, target: EventTarget | null): void {
    const [project, body] = [this.project(), this.body()];
    const value = (target as HTMLInputElement).valueAsNumber;
    if (!project || !body || Number.isNaN(value)) return;
    this.run(
      changeSettings(project.name, body.id, this.layer(), { [key]: value }).then((settings) => {
        this.settings.set(settings);
        if (this.previewable() && !this.built()) this.requestPreview(body.id, this.layer());
      }),
    );
  }

  private requestPreview(body: string, step: string): void {
    clearTimeout(this.previewTimer);
    this.previewTimer = window.setTimeout(() => {
      this.previewing.set({ body, step, error: null, running: true });
      this.run(startPreview(body, step).then(() => this.followPreview(body, step)));
    }, PREVIEW_DEBOUNCE_MS);
  }

  private async followPreview(body: string, step: string): Promise<void> {
    for (;;) {
      await new Promise((resolve) => setTimeout(resolve, 1000));
      const latest = (await readPreviews()).find((p) => p.body === body);
      if (!latest || latest.step !== step || latest.state === "replaced") return;
      if (latest.state === "running") continue;
      this.previewing.set({ body, step, error: latest.error, running: false });
      if (latest.state === "failed") this.message.set(`Preview of ${step} failed: ${latest.error ?? "see the server log"}`);
      this.load();
      return;
    }
  }

  protected chooseEdit(name: string | null, tool: Tool = "select"): void {
    if (name && !this.shown().has(name)) this.toggle(this.body()!.layers.find((l) => l.name === name)!);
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
    const [feature, layer] = [this.selected(), this.editLayer()];
    if (!feature || !layer) return;
    try {
      void this.editor?.saveProperties(feature, typed(layer, this.draft()));
    } catch (error) {
      this.message.set((error as Error).message);
    }
  }

  protected onKey(event: KeyboardEvent): void {
    if (event.target instanceof HTMLInputElement) return;
    if (event.key === "Delete") this.deleteSelected();
    if (event.key === "Escape" && this.assembling()) return this.assembling.set(null);
    if (event.key === "Escape" && this.tool() === "draw") this.chooseEdit(this.editing(), "draw");
  }

  protected load(): void {
    this.run(
      listProjects()
        .catch((error: unknown) => {
          if (error instanceof ApiError && error.code === "PROJECTS_DISABLED") return [];
          throw error;
        })
        .then(async (projects) => {
          this.missing.set(!projects.length);
          if (projects.length) this.project.set(await describeProject(projects[0].name));
        }),
    );
  }

  private loadBody(project: string, body: string): void {
    this.run(Promise.all([readVariants(project, body), readSettings(project, body), readStates(project, body)]).then(([variants, settings, states]) => {
      this.variants.set(variants);
      this.settings.set(settings);
      this.states.set(states);
    }));
  }

  private run(action: Promise<unknown>): void {
    action.catch((error: Error) => this.message.set(error.message));
  }

  private select(feature: Feature | null): void {
    this.selected.set(feature);
    const layer = this.editLayer();
    this.draft.set(Object.fromEntries((layer?.columns ?? []).map((c) => [c.name, String(feature?.get(c.name) ?? "")])));
  }

  private refreshed(body: BodyInfo): void {
    const editor = this.editor;
    if (!editor) return;
    editor.refresh(body);
    this.loadPlaneImages(this.project()!, body);
    const names = new Set(body.layers.map((l) => l.name));
    if (!this.basemap() || !names.has(this.basemap()!)) {
      this.basemap.set(BASEMAP_PREFERENCE.find((n) => names.has(n)) ?? null);
      editor.setBasemap(this.basemap());
    }
    for (const layer of body.layers) {
      if (!layer.editable && layer.kind === "vector" && this.shown().has(layer.name)) editor.setGenerated(layer.name, true);
    }
  }

  private show(project: ProjectInfo, body: BodyInfo, view: ViewName): void {
    const editor = this.editor!;
    this.shownKey = untracked(this.showKey);
    this.loadPlaneImages(project, body);
    const print = this.watch.fingerprint();
    this.watched = print ? JSON.stringify(print.bodies[body.id] ?? null) : null;
    const names = new Set(body.layers.map((l) => l.name));
    if (!this.basemap() || !names.has(this.basemap()!)) this.basemap.set(BASEMAP_PREFERENCE.find((n) => names.has(n)) ?? null);
    editor.show(project, body, view, this.globeCentre());
    editor.setBasemap(this.basemap());
    for (const layer of body.layers) {
      const visible = this.shown().has(layer.name);
      if (layer.editable) editor.setEditableVisible(layer.name, visible);
      else if (layer.kind === "vector" && visible) editor.setGenerated(layer.name, true);
    }
    editor.edit(this.editLayer(), this.tool());
    if (this.layer() === "tectonics") {
      this.drawWells();
      const slot = this.slot();
      if (slot) editor.setFrame(this.frameOf(project.name, body.id, slot));
    }
  }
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

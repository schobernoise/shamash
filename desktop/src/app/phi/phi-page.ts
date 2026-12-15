import { SaveGraphic } from "../shell/save-graphic";
import { LENS_HELP, LENS_ICONS } from "./lens-icons";
import { Tip } from "../shell/tooltip";
import { Component, DestroyRef, ElementRef, afterNextRender, afterRenderEffect, computed, effect, inject, input, linkedSignal, resource, signal, untracked, viewChild } from "@angular/core";
import { DomSanitizer, type SafeHtml } from "@angular/platform-browser";
import { Router } from "@angular/router";
import { ApiError } from "@src/api/client";
import { formatSnapshotId } from "@src/lib/format";
import {
  changeSettings,
  describeProject,
  listProjects,
  frameUrl,
  readFrames,
  readPreviews,
  readSettings,
  readSettingSpecs,
  readMapSources,
  readVector,
  bodyUrl,
  type SettingSpec,
  readSnapshots,
  removeSnapshot,
  type Snapshots,
  readStates,
  readKoppen,
  type KoppenClass,
  startPreview,
  type Preview,
  readWells,
  writeWells,
  layerUrl,
  writeView,
  type BodyInfo,
  type LayerInfo,
  type ProjectInfo,
  type Settings,
  type StepState,
  type Frames,
  type Well,
} from "../map/api";
import { MapEditor, VIEWS, type ViewName } from "../map/editor";
import { GENERATED_COLOUR } from "../map/styles";
import { Grid } from "../shell/grid";
import { MODE_GLYPH } from "../shell/glyphs";
import { MapWidth } from "../shell/new-world-sheet";
import { ProjectState } from "../state/project";
import { TimeState, fromYears, toYears } from "../state/time";
import { WorldState } from "../state/world";
import { starOf } from "../sigma/model";
import { Info } from "../shell/info";
import { JobState } from "../state/jobs";
import { LogState } from "../state/log";
import { desktop } from "../state/project";
import { SheetState } from "../state/sheets";
import { ViewportState } from "../state/viewport";
import { BASEMAP_PREFERENCE, MERGED_INTO, STACK, lensesOf, stackIdOf, worded, type StackLayer } from "./layers";
import { clamp } from "../sigma/drawing";
import { SettingControl, type Control } from "./setting-control";
import { CONTROLS, LABELS, TECHNICAL } from "./settings";

const PREVIEWED = ["tectonics", "terrain", "climate", "hydrology", "deserts", "networks", "texture"];
const PREVIEW_DEBOUNCE_MS = 800;
const CHOSEN_LENSES = "shamash-desktop.lenses";
const UNDERLAY = "dem";

interface Chosen {
  shown: string[];
  basemap: string | null;
}

const COLOUR_TOKEN: Record<string, string> = {
  tectonics: "--m-tectonics",
  atmosphere: "--m-atmosphere",
  hydrosphere: "--m-hydrosphere",
  hydrosphereLight: "--m-hydrosphere-light",
  accent: "--accent",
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
    nameAt: [side * 0.62 + skew, depth - 4],
  };
}

const PLANE = obliquePlane();
const RULER_FALLBACK_STEP = 10;
const ZOOM_OUT_MS = 80;
const ZOOM_OUT_FACTOR = 1.04;
const RULER_MAJOR_EVERY = 5;

function dotGrid(size: number, offsets: [number, number][]): [number, number][] {
  return offsets.map(([x, y]) => [x * size, y * size]);
}

const TEMP = "temp";
const BUILD_NEEDS: Record<string, string[]> = { erosion: ["terrain", "climate"] };
const BUILD_MARKS: Record<string, string> = { terrain: "DEM", erosion: "E" };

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

const OCEAN_ICON = '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M1.5 7c2-2 4 2 6 0s4-2 6 0 2 1 3 0M1.5 11.5c2-2 4 2 6 0s4-2 6 0 2 1 3 0" /></svg>';

const TIMELINE_ICONS = {
  merge: '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M3.5 9.5c-1.5-3 1-6.5 4.5-6 1.8.3 2.6 1.6 3.4 2.4 1 .9 3.4.6 4 2.6.8 2.6-1.4 5.7-4.4 5.9-2.4.2-3.3-1.2-4.6-1.7-1.5-.5-2.2-1-2.9-3.2z" /></svg>',
  apply: '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M1.5 14.5h15M3 12v5M9 12v5M15 12v5" /><path d="M2 6.5h13M12 3.5l3 3-3 3" /></svg>',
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
  imports: [SaveGraphic, Tip, Grid, Info, MapWidth, SettingControl],
  host: { "(document:keydown)": "onKey($event)" },
  template: `
    @if (missing()) {
      <div class="no-project">
        @if (projects.info()?.has_world) {
          <h2>no maps</h2>
          <p class="hint">{{ projects.info()?.name }} holds a world but no maps. Start them for its planet and moons.</p>
          <sh-map-width (done)="load()" />
        } @else {
          <h2><span class="phi">φ</span> needs a project</h2>
          <p class="hint">φ maps the bodies of a project folder, and this server has none open.
            {{ bridge ? "Save the world in a folder first: Save world as… in the logo menu, or open a world folder from there." : "Run the desktop app, or start shamash-server with SHAMASH_PROJECT set to a project folder." }}</p>
        }
      </div>
    }
    <div class="mapping" [style.display]="missing() ? 'none' : null">
      <div class="stack-wrap" [inert]="jobs.locked()">
        <svg class="defs" aria-hidden="true"><defs>
          <linearGradient id="half-accent"><stop offset="0.5" stop-color="var(--accent)" /><stop offset="0.5" stop-color="var(--ground)" /></linearGradient>
          @for (pattern of PLACEHOLDER_PATTERNS; track pattern.id) {
            <pattern [attr.id]="pattern.id" patternUnits="userSpaceOnUse" [attr.width]="pattern.size" [attr.height]="pattern.size">
              @for (d of pattern.dots; track $index) { <rect class="pattern-ink" [attr.x]="d[0]" [attr.y]="d[1]" width="1.2" height="1.2" /> }
              @if (pattern.path) { <path class="pattern-line" [attr.d]="pattern.path" /> }
            </pattern>
          }
        </defs></svg>
        @if (viewport.compact()) {
        <div class="sh-grid layer-strip" shGrid role="group" aria-label="Layers">
          @for (s of stackTopDown(); track s.layer.id) {
            <button class="sh-cell" [attr.aria-pressed]="s.layer.id === layer()" [attr.aria-label]="s.title" (click)="pick(s.layer.id)">
              <i [class]="'dot ' + s.dot"></i><span class="sh-micro">{{ s.layer.name }}</span>
            </button>
          }
        </div>
        } @else {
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
                <text class="plane-name" [attr.x]="PLANE.nameAt[0]" [attr.y]="PLANE.nameAt[1]">{{ s.layer.name }}</text>
                <g class="dot-hit">
                  <circle [class]="'dot ' + s.dot" [attr.cx]="PLANE.dot[0]" [attr.cy]="PLANE.dot[1]" r="3.5" />
                  @if (s.state) { <text class="state-word" [attr.x]="PLANE.dot[0] + 8" [attr.y]="PLANE.dot[1] + 3">{{ s.state }}</text> }
                </g>
              </svg>

            </button>
          }
          @if (chosenIndex() >= 0) {
            <svg class="selector" [attr.viewBox]="'0 0 ' + PLANE.w + ' ' + PLANE.h" aria-hidden="true" [style.z-index]="stackTopDown().length - chosenIndex()" [style.transform]="'translateY(' + chosenIndex() * PLANE.step + 'px)'">
              <path [attr.d]="PLANE.outline" />
            </svg>
          }
        </div>
        }
      </div>

      <div class="mapcol">
        <div class="mapframe">
          <div class="mapbox">
            <div #map class="olmap" [inert]="jobs.locked()"></div>
            <span class="mapbadge sh-micro" [class]="'mapbadge sh-micro ' + badgeTone()">{{ badge() }}</span>
            <sh-save-graphic [name]="(body()?.id ?? 'map') + '-' + layer() + (viewedSnapshot() ? '-' + viewedSnapshot() : '')" [canvas]="mapCanvas" />
            <span class="cursor sh-micro">{{ cursorText() }}</span>
            @if (jobs.locked()) {
              <div class="locked" role="status">
                <div class="locked-bar"><i [style.width.%]="progress()"></i></div>
                @if (jobs.status(); as status) { <span class="sh-micro">{{ status }}</span> }
                <button class="sh-button go" (click)="jobs.cancel()">Cancel</button>
              </div>
            } @else if (jobs.running()) {
              <div class="building"><i [style.width.%]="progress()"></i></div>
            }
          </div>
          <div class="bottombar" [inert]="jobs.locked()">
            @if (jobs.running()) {
              <div class="sh-grid build" role="group" aria-label="Build">
                @if (cancellable()) {
                  <button class="sh-cell running" aria-label="Cancel" shTip="Cancel" (click)="jobs.cancel()">
                    <span class="hammer" [innerHTML]="HAMMER"></span><i class="spin" aria-hidden="true"></i><i class="cancel" aria-hidden="true">✕</i>
                  </button>
                } @else {
                  <span class="sh-cell running" role="status" aria-label="a build is running" shTip="a build is running">
                    <span class="hammer" [innerHTML]="HAMMER"></span><i class="spin" aria-hidden="true"></i>
                  </span>
                }
              </div>
            } @else if (current().perSnapshot) {
              <div class="sh-grid build" role="group" aria-label="Build">
                @for (cell of buildCells(); track cell.step) {
                  <button class="sh-cell" [class.due]="cell.due" [shTip]="cell.label" [attr.aria-label]="cell.label" [disabled]="cell.blocked" (click)="buildLayer(cell.step)">
                    <span class="hammer" [innerHTML]="HAMMER"></span>@if (cell.mark) {<span class="build-mark">{{ cell.mark }}</span>}@if (cell.dot) {<i [class]="'dot ' + cell.dot"></i>}
                  </button>
                }
              </div>
            } @else if (layer() === "tectonics") {
              <div class="sh-grid build" role="group" aria-label="Build">
                <button class="sh-cell" [class.due]="!platesExist() && !regenerateBlocked()" [shTip]="platesExist() ? 'Regenerate plates. ' + (drawingUnused() ? DRAWING_UNUSED + ' ' : '') + REGENERATE_CAUTION : 'Generate plates'" [attr.aria-label]="platesExist() ? 'Regenerate plates' : 'Generate plates'"
                        [attr.aria-disabled]="regenerateBlocked()" (click)="regenerateBlocked() || (platesExist() ? confirming.set(true) : regenerate())"><span class="hammer" [innerHTML]="HAMMER"></span>@if (drawingUnused()) {<i class="dot warn"></i>}</button>
                <button class="sh-cell" [class.due]="!applyBlocked()" [shTip]="'Apply. ' + APPLY_HELP" aria-label="Apply" [attr.aria-disabled]="applyBlocked()" [innerHTML]="TIMELINE_ICONS.apply" (click)="applyBlocked() || applySnapshots()"></button>
              </div>
            }
            <div class="sh-grid multi" role="group" aria-label="Layer lenses">
              @for (lens of lenses(); track lens.name) {
                @if (LENS_ICONS[lens.name]; as icon) {
                  <button class="sh-cell lens" [attr.aria-pressed]="isShown(lens)" [attr.aria-label]="lens.name" [shTip]="LENS_HELP[lens.name] ?? lens.name" [innerHTML]="icon" (click)="toggle(lens)"></button>
                } @else {
                  <button class="sh-cell lens" [attr.aria-pressed]="isShown(lens)" (click)="toggle(lens)">{{ lens.name }}</button>
                }
              } @empty {
                <span class="sh-micro faint pad">0</span>
              }
            </div>
            <div class="sh-grid views" shGrid role="group" aria-label="View">
              @for (v of VIEWS; track v) {
                <button class="sh-cell" [attr.aria-pressed]="view() === v" [attr.aria-label]="v" [innerHTML]="VIEW_ICONS[v]" (click)="view.set(v)"></button>
              }
            </div>
            @if (body()?.ocean) {
              <div class="sh-grid multi views" role="group" aria-label="Ocean">
                <button class="sh-cell" [attr.aria-pressed]="ocean()" aria-label="Ocean" [shTip]="'Ocean'" [innerHTML]="VIEW_ICONS.ocean" (click)="toggleOcean()"></button>
              </div>
            } @else if (boiledTip(); as tip) {
              <div class="sh-grid multi views" role="group" aria-label="Ocean">
                <button class="sh-cell boiled" aria-disabled="true" aria-label="Ocean" [shTip]="tip" [innerHTML]="VIEW_ICONS.ocean"></button>
              </div>
            }
          </div>
        </div>
        @if (frames().snapshot) {
          <div class="timeline snapshots" [inert]="jobs.locked()">
            <button class="sh-button play" [disabled]="!slots().length" (click)="togglePlay()" [attr.aria-label]="playing() ? 'Pause' : 'Play'">{{ playing() ? "❚❚" : "▶" }}</button>
            <button class="sh-button marker" [shTip]="splitTip()" [attr.aria-label]="splitTip()" [attr.aria-disabled]="markerRefusal() !== null" (click)="markerRefusal() !== null || (splitAt() === null ? addMarker() : splitLatest())">+</button>
            <div class="sh-grid multi merge" role="group" aria-label="Merge continents">
              <button class="sh-cell" [attr.aria-pressed]="merged()" aria-label="Merge continents" [shTip]="'Merge continents'" [innerHTML]="TIMELINE_ICONS.merge" (click)="toggleMerged()"></button>
            </div>
            <div class="track">
              @for (seg of segments(); track seg.snapshot) {
                <span class="band" [class.applied]="seg.applied" [style.left.%]="seg.start" [style.width.%]="seg.end - seg.start"></span>
              }
              <div class="ruler" (pointerdown)="scrubAt($event)">
                @for (tick of rulerTicks(); track tick.at) {
                  <span class="tick" [class.major]="tick.label !== null" [style.left.%]="tick.at">@if (tick.label !== null) {<span class="tick-label">{{ tick.label }}</span>}</span>
                }
              </div>
              @if (slots().length) {
                <span class="playhead" role="slider" tabindex="0" aria-label="Moment" [attr.aria-valuenow]="moment()" [style.left.%]="playheadAt()"
                      (pointerdown)="grabPlayhead($event)" (pointermove)="movePlayhead($event)" (pointerup)="playheadGrabbed = false" (keydown)="stepPlayhead($event)"><i></i></span>
              }
              @for (seg of segments(); track seg.snapshot; let k = $index) {
                <span class="mark" [class.applied]="seg.applied" [shTip]="k > 0 && segments()[k - 1].planned ? 'Plan ' + id(segments()[k - 1].label) : null" [class.draggable]="k > 0 && segments()[k - 1].editable" [style.left.%]="seg.start"
                      (pointerdown)="grabMark($event, k)" (pointermove)="moveMark($event)" (pointerup)="dropMark(seg.snapshot)" (pointercancel)="dropMark(null)">
                  @if (seg.planned) {
                    <button class="remove-mark" [shTip]="'Remove ' + seg.label" [attr.aria-label]="'Remove ' + seg.label" [disabled]="busy()"
                            (pointerdown)="$event.stopPropagation()" (pointerup)="$event.stopPropagation()" (click)="removeMarker(k)">×</button>
                  }
                </span>
              }
              @for (point of snapshotPoints(); track point.snapshot) {
                <span class="snapshot" [class.viewed]="point.snapshot === viewedSnapshot()" [style.left.%]="point.at">
                  <span class="snap-group" [style.--n]="point.steps.length">
                    <span class="snap-tip">{{ hoveredStep() ? hoveredStep() + " · " : "" }}{{ id(point.snapshot) }}</span>
                    <span class="dots">
                      @for (step of point.steps; track step; let i = $index) {
                        <i [style.--i]="i" [attr.aria-label]="step" (mouseenter)="hoveredStep.set(step)" (mouseleave)="hoveredStep.set(null)"></i>
                      }
                      @if (point.steps.length) { <span class="count">{{ point.steps.length }}</span> }
                    </span>
                    @if (point.snapshot !== TEMP) { <button class="snap-s" [attr.aria-label]="point.snapshot" (click)="showSnapshot(point.snapshot)">S</button> }
                  </span>
                  @if (point.latest && !point.first) {
                    <button class="remove-snapshot" [shTip]="'Remove ' + id(point.snapshot)" [attr.aria-label]="'Remove ' + point.snapshot" [disabled]="busy()"
                            (click)="removingSnapshot.set('timeline')">×</button>
                  }
                </span>
              }
              @if (erosionBand(); as band) {
                <span class="erosion" [style.left.%]="band.start" [style.width.%]="band.end - band.start">
                  <i class="edge" role="slider" tabindex="-1" aria-label="erosion duration" (pointerdown)="grabErosion($event)" (pointermove)="moveErosion($event)" (pointerup)="dropErosion()"></i>
                  <span class="sh-micro">erosion {{ band.duration }} Myr</span>
                </span>
              }
              @if (segments().length) {
                <span class="end-mark" [class.draggable]="true" [shTip]="segments().at(-1)!.planned ? 'Plan ' + id(segments().at(-1)!.label) : null" [style.left.%]="segments().at(-1)!.end" (pointerdown)="grabMark($event, segments().length)" (pointermove)="moveMark($event)" (pointerup)="dropMark(null)" (pointercancel)="dropMark(null)">
                  <i class="bracket"></i><span class="sh-micro">0 Ma</span>
                </span>
              }
            </div>
            @if (layer() !== "tectonics" && !slots().length) {
              <span class="sh-micro faint">not reconstructed yet</span>
            }
          </div>
          @if (removingSnapshot() === "timeline" && frames().snapshots.length > 1) {
            <div class="timeline-actions" [inert]="jobs.locked()">
              <span class="hint">{{ REMOVE_SNAPSHOT_HINT(frames().snapshot) }}</span>
              <button class="sh-button danger" (click)="dropSnapshot()">Remove {{ id(frames().snapshot) }}</button>
              <button class="sh-button" (click)="removingSnapshot.set(null)">Keep</button>
            </div>
          }
        }
        @if (layer() === "tectonics") {
          @if (confirming()) {
            <div class="timeline-actions" [inert]="jobs.locked()">
              <button class="sh-button go" (click)="regenerate()">Replace the starting plates</button>
              <button class="sh-button" (click)="confirming.set(false)">Keep</button>
            </div>
            <p class="hint caution">{{ REGENERATE_CAUTION }}</p>
          }
        }
        @if (repainting(); as source) {
          <div class="timeline-actions" [inert]="jobs.locked()">
            <button class="sh-button go" (click)="repaint()">Paint over it</button>
            <button class="sh-button" (click)="repainting.set(null)">Keep</button>
          </div>
          <p class="hint caution">The texture was imported from {{ source }}. Painting replaces it; the imported one is kept as texture.png.bak.</p>
        }
      </div>

      <aside class="mpanel" [inert]="jobs.locked()">
        <div class="head">
          @if (statePill(); as pill) { <span class="state-pill" [class]="'state-pill ' + pill" [shTip]="layerState()?.reason">{{ pill }}</span> }
          <div class="sh-micro">{{ body()?.name ?? "—" }} · layer</div>
          <h1>{{ current().name }}@if (layerHelp()) { <sh-info [text]="layerHelp()" docs="concepts/previews" /> }</h1>
        </div>


        @if (layer() === "tectonics") {
          <section class="sh-card">
            <span class="title sh-micro">Snapshots · {{ frames().snapshots.length }}<sh-info [text]="snapshotsHelp()" docs="concepts/snapshots" /></span>
            <ul class="list">
              @for (p of frames().snapshots; track p.snapshot) {
                <li><span>{{ id(p.snapshot) }}{{ p.snapshot === frames().snapshot ? " · latest" : "" }}</span><span>{{ p.duration === null ? "not reconstructed" : p.duration + " Myr" }}@if (p.snapshot === frames().snapshot && frames().snapshots.length > 1) {<button class="remove-listed" [shTip]="'Remove ' + p.snapshot" [attr.aria-label]="'Remove ' + p.snapshot" [disabled]="busy()" (click)="removingSnapshot.set('card')">×</button>}</span></li>
              }
            </ul>
            @if (removingSnapshot() === "card" && frames().snapshots.length > 1) {
              <p class="hint">{{ REMOVE_SNAPSHOT_HINT(frames().snapshot) }}</p>
              <div class="row-buttons">
                <button class="sh-button danger" (click)="dropSnapshot()">Remove {{ id(frames().snapshot) }}</button>
                <button class="sh-button" (click)="removingSnapshot.set(null)">Keep</button>
              </div>
            }
          </section>
          <section class="sh-card">
            <span class="title sh-micro">Convection wells · {{ wells().length }}<sh-info [text]="wellsHelp()" docs="user-interface/wells" /></span>
            <div class="sh-grid wells" role="group" aria-label="Convection wells">
              <button class="sh-cell" [attr.aria-pressed]="showWells()" [attr.aria-label]="(showWells() ? 'hide' : 'show') + ' on the map'" [shTip]="(showWells() ? 'hide' : 'show') + ' on the map'" [innerHTML]="WELL_ICONS.eye" (click)="toggleWells()"></button>
              <button class="sh-cell" aria-label="+ upwelling" shTip="+ upwelling" [disabled]="laterSnapshots()" [innerHTML]="WELL_ICONS.up" (click)="addWell('up')"></button>
              <button class="sh-cell" aria-label="+ downwelling" shTip="+ downwelling" [disabled]="laterSnapshots()" [innerHTML]="WELL_ICONS.down" (click)="addWell('down')"></button>
              <button class="sh-cell" aria-label="remove the last" shTip="remove the last" [disabled]="!wells().length || laterSnapshots()" [innerHTML]="WELL_ICONS.bin" (click)="removeWell()"></button>
              <button class="sh-cell" aria-label="Save wells" shTip="Save wells" [disabled]="!wellsDirty()" [innerHTML]="WELL_ICONS.save" (click)="saveWells()"></button>
            </div>
          </section>
        }

        @for (card of settingCards(); track card.title) {
          <section class="sh-card">
            <span class="title sh-micro">{{ card.title }}</span>
            @for (entry of card.entries; track entry[0]) {
              <div class="setting"><span class="sh-micro">{{ LABELS[entry[0]] ?? entry[0] }}@if (settingHelp(entry[0], card.section); as help) {<sh-info [text]="help" [docs]="'development/definitions/layers/settings-' + card.section" />}</span>
                <sh-setting-control [name]="entry[0]" [value]="entry[1]" [spec]="settingSpec(entry[0], card.section)" [control]="controlOf(entry[0], card.section)" [areas]="areaIds()" (changed)="setSetting(entry[0], $event, card.section)" /></div>
            }
          </section>
        }

        @if (zonesShown() && koppen().length) {
          <section class="sh-card zones">
            <div class="zones-head">
              <span class="title sh-micro">Climate zones</span>
              <label class="all"><span class="sh-micro">Show all</span><input type="checkbox" class="switch" [checked]="allZones()" (change)="allZones.set($any($event.target).checked)" /></label>
            </div>
            <div class="zone-tiles">
              @for (zone of shownZones(); track zone.code) {
                <span class="zone" [class.absent]="!zone.present" tabindex="0" [shTip]="zone.description ? zone.name + ' · ' + zone.description : zone.name">
                  <i [style.background]="'rgb(' + zone.rgb.join(',') + ')'"></i><span class="sh-micro">{{ zone.name }}</span>
                </span>
              }
            </div>
          </section>
        }

        @if (layerSources().length) {
          <section class="sh-card sources">
            <span class="title sh-micro">Sources</span>
            @for (s of layerSources(); track s.link) { <a [href]="s.link" target="_blank" rel="noopener" [shTip]="s.title">{{ s.authors }} ({{ s.year }})</a> }
          </section>
        }

        @if (legend().length) {
          <section class="sh-card legend">
            <span class="title sh-micro">Legend</span>
            @for (item of legend(); track item.name) { <div><i [style.background]="item.colour"></i>{{ item.name }}</div> }
          </section>
        }


      </aside>
    </div>

  `,
  styles: `
    .sh-cell.boiled { cursor: default; opacity: 0.35; }
    .sh-cell.boiled:hover { background: transparent; }
    :host { display: block; height: 100%; }
    .no-project { max-width: 520px; margin: 18vh auto 0; }
    .no-project .phi { text-transform: none; }
    .no-project h2 { margin: 0 0 12px; font-size: 20px; font-weight: 400; letter-spacing: 0.1em; text-transform: uppercase; }
    .olmap { position: absolute; inset: 0; touch-action: none; }
    .mapbadge { left: auto; right: 56px; }
    .mapbadge.ok { background: var(--ok); color: var(--on-ink); }
    .mapbadge.warn { background: var(--warn); color: var(--on-ink); }
    .mapbadge.bad { background: var(--bad); color: var(--on-ink); }
    :host ::ng-deep .sh-scale { position: absolute; left: 16px; bottom: 62px; padding: 5px 12px 6px; border-radius: var(--radius-capsule); background: var(--ground); box-shadow: var(--shadow-card); }
    :host ::ng-deep .sh-scale-inner { border: var(--hairline) solid var(--ink-dim); border-top: none; color: var(--ink-dim); font-family: var(--font-micro); font-weight: 300; font-size: 10px; letter-spacing: 0.14em; text-align: center; }
    .mapbox { width: 100%; height: 100%; aspect-ratio: auto; }
    [inert] { opacity: 0.45; }
    .locked { position: absolute; inset: 0; z-index: 5; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; background: color-mix(in srgb, var(--ground) 60%, transparent); }
    .locked-bar { width: min(320px, 60%); height: 4px; border-radius: var(--radius-pill); background: var(--surface-inset); overflow: hidden; }
    .locked-bar i { display: block; height: 100%; width: 0; background: var(--accent); transition: width 1.3s linear; }
    .lens { padding: 0 10px; font-size: 10px; }
    .pad { padding: 8px 10px; }
    .faint { color: var(--ink-faint); }
    .warn { color: var(--warn); }
    .bad { color: var(--bad); }
    .bad { color: var(--bad); }
    .head { position: relative; }
    .state-pill { position: absolute; right: 0; top: 0; padding: 2px 9px; border-radius: var(--radius-pill); font-family: var(--font-micro); font-size: 9px; letter-spacing: 0.12em; text-transform: uppercase; border: 1px solid transparent; }
    .state-pill.ready { background: var(--star); color: var(--ink); }
    .state-pill.stale { background: var(--warn); color: #fff; }
    .state-pill.built { background: var(--ok); color: var(--on-ink); }
    .state-pill.blocked { background: var(--bad); color: var(--on-ink); }
    .state-pill.off { border-color: var(--ink-faint); color: var(--ink-faint); }
    .state-pill.preview { background: var(--warn); color: var(--on-ink); }
    .group { display: grid; gap: 8px; }
    .row-buttons { display: flex; flex-wrap: wrap; gap: 6px; }
    .setting { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
    .setting input { width: 11ch; font: inherit; font-size: 13px; text-align: right; color: var(--on-field); background: var(--field); border: none; border-radius: 3px; padding: 3px 10px; font-variant-numeric: tabular-nums; }
    .defs { position: absolute; width: 0; height: 0; }
    .bottombar { position: absolute; left: 12px; right: 12px; bottom: 12px; display: flex; justify-content: center; align-items: center; gap: 10px; pointer-events: none; }
    .bottombar > * { pointer-events: auto; }
    .bottombar > .sh-grid { background: var(--surface-raised); }
    .marker, .play, .merge { box-shadow: var(--shadow-raise); }
    .merge { align-self: center; background: var(--surface-raised); }
    .merge .sh-cell { min-width: 34px; }
    .merge ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; stroke-linejoin: round; }
    .build .sh-cell.due:not(:disabled) { background: var(--accent); color: var(--on-accent); }
    .bottombar .sh-cell { min-width: 40px; padding: 0 9px; font: 600 11px var(--font-ui); }
    .views .sh-cell, .lens { min-width: 34px; }
    .lens ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; stroke-linecap: round; stroke-linejoin: round; }
    .lens ::ng-deep .fill { fill: currentColor; stroke: none; }
    .views ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; }
    .cursor { position: absolute; right: 14px; bottom: 60px; color: var(--ink-dim); pointer-events: none; }
    .sh-pill.warn { color: var(--warn); }
    .sh-layer .label { align-items: baseline; }
    .track { position: relative; flex: 1; height: 44px; margin-right: 56px; }
    .track .band { position: absolute; top: 20px; height: 4px; border-radius: 2px; background: var(--hair); }
    .track .band.applied { background: var(--hair-strong); }
    .track .erosion { position: absolute; top: 30px; height: 4px; border-radius: 2px; background: var(--m-hydrosphere); }
    .track .erosion .edge { position: absolute; left: -5px; top: -6px; width: 10px; height: 16px; cursor: ew-resize; touch-action: none; }
    .track .erosion .edge::after { content: ""; position: absolute; left: 4px; top: 0; width: 2px; height: 16px; background: var(--m-hydrosphere); }
    .track .erosion .sh-micro { position: absolute; right: calc(100% + 10px); top: -4px; white-space: nowrap; color: var(--ink-dim); }
    .ruler { position: absolute; left: 0; right: 0; top: 4px; height: 16px; cursor: pointer; }
    .tick { position: absolute; bottom: 0; width: 1px; height: 4px; background: var(--hair-strong); }
    .tick.major { height: 8px; background: var(--ink-dim); }
    .tick-label { position: absolute; bottom: 9px; left: 3px; font-family: var(--font-micro); font-size: 8px; letter-spacing: 0.06em; color: var(--ink-faint); white-space: nowrap; }
    .playhead { position: absolute; top: 0; bottom: 4px; width: 0; z-index: 3; cursor: ew-resize; touch-action: none; outline: none; }
    .playhead::before { content: ""; position: absolute; left: -6px; top: 0; border-left: 6px solid transparent; border-right: 6px solid transparent; border-top: 8px solid var(--accent); }
    .playhead i { position: absolute; left: -0.75px; top: 6px; bottom: 0; width: 1.5px; background: var(--accent); }
    .playhead:focus-visible::before { border-top-color: var(--accent-ink); }
    .mark { position: absolute; top: 0; height: 36px; transform: translateX(-1px); border-left: 1.5px solid var(--ink); padding-left: 4px; white-space: nowrap; touch-action: none; }
    .mark.applied { border-left-color: var(--accent); }
    .mark.draggable { cursor: ew-resize; }
    .remove-mark { all: unset; position: absolute; left: -5px; top: -14px; font-size: 12px; line-height: 1; color: var(--ink-dim); cursor: pointer; opacity: 0; transition: opacity var(--dur-fast) var(--ease); }
    .mark:hover .remove-mark { opacity: 1; }
    .remove-mark:hover { color: var(--bad); }
    .end-mark { position: absolute; top: 14px; transform: translateX(-8px); display: flex; align-items: center; gap: 6px; cursor: ew-resize; touch-action: none; white-space: nowrap; }
    .end-mark .bracket { width: 6px; height: 22px; border: 1.5px solid var(--ink); border-left: none; box-sizing: border-box; }
    .timeline.snapshots { grid-template-columns: auto auto auto minmax(0, 1fr) 18ch; margin-top: 52px; }
    .snapshot { position: absolute; top: 0; bottom: 0; width: 0; z-index: 2; pointer-events: none; }
    .snap-group { --leave-delay: 400ms; position: absolute; bottom: calc(100% + 2px); left: 0; transform: translateX(-50%); display: flex; flex-direction: column; gap: 4px; align-items: center; pointer-events: auto; }
    .snap-group:hover { --leave-delay: 0ms; }
    .snap-group .dots { position: relative; width: 5px; height: 5px; }
    .snap-group .dots i { position: absolute; inset: 0; border-radius: 50%; background: var(--ink); cursor: default; transform: translateX(0); transition: transform 200ms ease-out var(--leave-delay); }
    .snap-group:hover .dots i { transform: translateX(calc((var(--i) - (var(--n) - 1) / 2) * 10px)); }
    .snap-group .dots i:hover { transform: translateX(calc((var(--i) - (var(--n) - 1) / 2) * 10px)) scale(1.5); }
    .snap-group .count { position: absolute; left: 8px; top: -3px; font-family: var(--font-micro); font-size: 9px; line-height: 1; color: var(--ink-dim); transition: opacity 200ms ease-out var(--leave-delay); }
    .snap-group:hover .count { opacity: 0; }
    .snap-tip { position: absolute; bottom: calc(100% + 6px); left: 50%; transform: translateX(-50%); padding: 6px 9px; border-radius: 3px; background: var(--ink); color: var(--on-ink); font: 400 11px/1.4 var(--font-ui); box-shadow: var(--shadow-float); white-space: nowrap; z-index: 4; opacity: 0; pointer-events: none; transition: opacity 200ms ease-out var(--leave-delay); }
    .snap-group:hover .snap-tip { opacity: 1; }
    .snapshot.viewed .snap-group .dots i { background: var(--accent); }
    .snap-s { all: unset; box-sizing: border-box; padding: 1px 3px; border: 1px solid var(--ink); border-radius: 2px; font-family: var(--font-micro); font-size: 10px; line-height: 1; color: var(--ink); cursor: pointer; }
    .snapshot.viewed .snap-s { border-color: var(--accent); color: var(--accent-ink); }
    .remove-snapshot { all: unset; position: absolute; top: calc(100% + 2px); left: 0; transform: translateX(-50%); font-size: 12px; line-height: 1; color: var(--ink-dim); cursor: pointer; pointer-events: auto; opacity: 0.35; }
    .remove-snapshot:hover { opacity: 1; color: var(--bad); }
    .build .sh-cell { min-width: 34px; }
    .build .sh-cell .hammer { display: inline-grid; }
    .build .dot { position: absolute; top: 4px; right: 4px; width: 5px; height: 5px; border-width: 1px; }
    .build-mark { align-self: end; margin-left: 1px; font: 600 8px var(--font-micro); letter-spacing: 0.04em; }
    .build .running { position: relative; display: flex; align-items: center; justify-content: center; gap: 6px; }
    .build span.running { cursor: default; }
    .build .running .hammer { display: flex; opacity: 0.35; }
    .build .spin { flex: none; width: 12px; height: 12px; border-radius: 50%; border: 1.5px solid transparent; border-top-color: var(--accent); border-right-color: var(--accent); animation: build-turn 1s linear infinite; }
    .build .cancel { position: absolute; top: 2px; right: 2px; width: 11px; height: 11px; display: grid; place-items: center; border-radius: 50%; box-shadow: inset 0 0 0 1px var(--ink-dim); font: 600 7px/1 var(--font-ui); font-style: normal; color: var(--ink-dim); }
    @keyframes build-turn { to { transform: rotate(360deg); } }
    @media (prefers-reduced-motion: reduce) { .build .spin { animation: none; } }
    .zones { display: grid; gap: 12px; }
    .zone-tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(40px, 1fr)); gap: 10px 8px; }
    .zone { display: grid; justify-items: center; gap: 4px; cursor: default; }
    .zone i { width: 100%; height: 22px; border-radius: 3px; box-shadow: inset 0 0 0 1px var(--hair); }
    .zone.absent { opacity: 0.3; }
    .zone .sh-micro { text-transform: none; }
    .zones-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
    .zones-head .all { display: flex; align-items: center; gap: 8px; cursor: pointer; }
    .sources { display: grid; gap: 6px; }
    .sources a { font-family: var(--font-micro); font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--accent-ink); }
    .build ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; stroke-linecap: round; stroke-linejoin: round; }
    .timeline-actions { display: flex; justify-content: center; align-items: center; gap: 8px; margin-top: 4px; }
    .build .sh-cell.go { color: var(--accent); }
    .build .sh-cell[aria-disabled="true"] { opacity: 0.4; cursor: default; }
    .marker[aria-disabled="true"] { opacity: 0.4; cursor: default; }
    .layer-strip { display: flex; max-width: 100%; overflow-x: auto; scrollbar-width: none; }
    .layer-strip .sh-cell { flex: none; display: flex; gap: 6px; padding: 0 10px; }
    .layer-strip .sh-cell[aria-pressed="true"] .sh-micro { color: var(--accent-ink); }
    :is(.layer-strip, .build) .dot { width: 7px; height: 7px; border-radius: 50%; box-sizing: border-box; border: 1.2px solid var(--ink); }
    :is(.layer-strip, .build) .dot.built { background: var(--accent); border-color: var(--accent); }
    :is(.layer-strip, .build) .dot.stale { background: var(--ink); }
    :is(.layer-strip, .build) .dot.ready { background: var(--ground); }
    :is(.layer-strip, .build) .dot.warn { background: var(--warn); border-color: var(--warn); }
    :is(.layer-strip, .build) .dot.off { background: var(--ground); border-color: var(--ink-faint); }
    :is(.layer-strip, .build) .dot.preview { background: linear-gradient(to right, var(--accent) 50%, transparent 50%); border-color: var(--accent); }
    @media (max-width: 1023px) {
      .mapbox { grid-column: 1 / -1; height: min(60vw, 55vh); }
        .bottombar { position: static; justify-content: flex-start; overflow-x: auto; scrollbar-width: none; padding: 4px 2px; }
      .bottombar > * { flex: none; }
      :host ::ng-deep .sh-scale { bottom: 12px; }
      .cursor { bottom: 12px; }
      .timeline.snapshots { grid-template-columns: auto auto auto minmax(0, 1fr); row-gap: 34px; margin-top: 40px; }
      .timeline.snapshots .track { grid-column: 1 / -1; grid-row: 1; margin-right: 56px; }
    }
    .build ::ng-deep svg { width: 20px; height: 20px; fill: none; stroke: currentColor; stroke-width: 1.3; stroke-linecap: round; stroke-linejoin: round; }
    .caution { text-align: center; color: var(--warn); }
    .remove-listed { all: unset; margin-left: 8px; cursor: pointer; color: var(--ink-dim); }
    .remove-listed:hover { color: var(--bad); }
    .sh-grid.wells { display: flex; }
    .wells .sh-cell { flex: 1; min-width: 34px; }
    .wells ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; stroke-linecap: round; stroke-linejoin: round; }
  `,
})
export class PhiPage {
  protected readonly jobs = inject(JobState);
  private readonly notes = inject(LogState);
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
  protected readonly snapshots = signal<Snapshots | null>(null);
  protected readonly settings = signal<Settings | null>(null);
  protected readonly view = signal<ViewName>("equirectangular");
  private readonly globeCentre = signal<[number, number]>([0, 0]);
  protected readonly VIEW_ICONS = Object.fromEntries(
    Object.entries({ ...VIEW_ICONS, ocean: OCEAN_ICON }).map(([view, svg]) => [view, inject(DomSanitizer).bypassSecurityTrustHtml(svg)]),
  ) as Record<ViewName | "ocean", SafeHtml>;
  private readonly chosen = signal<Record<string, Chosen>>(JSON.parse(sessionStorage.getItem(CHOSEN_LENSES) ?? "{}"));
  protected readonly basemap = computed(() => this.chosen()[this.layer()]?.basemap ?? null);
  protected readonly underlay = computed(() => {
    if (this.layer() === "tectonics") return null;
    const own = this.basemap();
    if (own && this.lenses().some((l) => l.name === own)) return own;
    return this.body()?.layers.some((l) => l.name === UNDERLAY) ? UNDERLAY : null;
  });
  private shownUnderlay: string | null | undefined;
  protected readonly hoveredStep = signal<string | null>(null);
  protected readonly id = formatSnapshotId;
  protected readonly shown = computed<ReadonlySet<string>>(() => new Set(this.chosen()[this.layer()]?.shown ?? []));
  protected readonly cursor = signal<[number, number] | null>(null);
  protected readonly frames = signal<Frames>({ snapshot: "", times: [], preview: false, snapshots: [], start: 0 });
  protected readonly slots = computed(() =>
    this.frames()
      .snapshots.flatMap((p) => p.times.map((time) => ({ snapshot: p.snapshot, time, age: time + p.offset })))
      .sort((a, b) => b.age - a.age),
  );
  protected readonly slot = computed((): { snapshot: string; time: number; age: number } | undefined => this.slots()[this.frameSlot()]);
  protected readonly planned = signal<number[]>([]);
  protected readonly latestDraft = signal<number | null>(null);
  private applying: number[] = [];
  private markersOf = "";
  private viewedBefore: string | null = null;
  private grabbed: { index: number; x: number; pointer: number; start: number; track: DOMRect; moved: boolean } | null = null;
  private zoomingOut = 0;
  private readonly heldSpan = signal<number | null>(null);
  protected readonly segments = computed(() => {
    const listed = this.frames().snapshots;
    let end = this.frames().start;
    const applied = listed.map((p, i) => {
      const latest = i === listed.length - 1;
      const draft = latest ? this.latestDraft() : null;
      const duration = draft ?? p.duration ?? this.duration();
      const label = latest ? this.snapshotId((end += duration * 1e6)) : p.snapshot;
      return { snapshot: p.snapshot, label, duration, applied: p.duration !== null && draft === null, editable: latest, planned: false };
    });
    const planned = this.planned().map((duration, j) => ({ snapshot: `planned-${j}`, label: this.snapshotId((end += duration * 1e6)), duration, applied: false, editable: true, planned: true }));
    const all = [...applied, ...planned];
    const total = Math.max(this.heldSpan() ?? 0, all.reduce((sum, s) => sum + s.duration, 0)) || 1;
    let at = 0;
    return all.map((s) => {
      const start = (100 * at) / total;
      at += s.duration;
      return { ...s, start, end: (100 * at) / total };
    });
  });
  protected readonly applyBlocked = computed(() => this.busy() || !this.pending());
  protected readonly regenerateBlocked = computed(() => this.busy() || this.wellsDirty() || this.laterSnapshots() || this.confirming());
  protected readonly timelineSpan = computed(() => Math.max(this.heldSpan() ?? 0, this.segments().reduce((sum, s) => sum + s.duration, 0)) || 1);
  protected readonly appliedSpan = computed(() => this.frames().snapshots.reduce((sum, p) => sum + (p.duration ?? 0), 0));
  protected readonly playheadAt = computed(() => (100 * (this.appliedSpan() - (this.slot()?.age ?? 0))) / this.timelineSpan());
  protected readonly rulerTicks = computed(() => {
    const step = this.settings()?.["tectonics"]?.["step"] || RULER_FALLBACK_STEP;
    const [applied, total] = [this.appliedSpan(), this.timelineSpan()];
    const ticks: { at: number; label: string | null }[] = [];
    for (let age = applied; age >= 0; age -= step) {
      const major = Math.round(applied - age) % (step * RULER_MAJOR_EVERY) === 0;
      ticks.push({ at: (100 * (applied - age)) / total, label: major ? String(Math.round(age)) : null });
    }
    return ticks;
  });
  protected readonly platesExist = computed(() => this.stateOf("tectonics")?.state !== "blocked");
  protected readonly boiledTip = computed(() => {
    const boiled = this.body()?.boiled;
    if (!boiled) return null;
    const surface = `The oceans have boiled off: ${Math.round(boiled.surface_c)} °C on average`;
    return boiled.critical
      ? `${surface}, above water's critical point (${Math.round(boiled.critical_c)} °C).`
      : `${surface}, water boils at ${Math.round(boiled.boiling_c)} °C under ${Number(boiled.pressure_bar.toPrecision(3))} bar.`;
  });
  protected readonly drawingUnused = computed(() => this.platesExist() && !!this.body()?.drawn_land && this.settings()?.["terrain"]?.["continents"] === 0);
  protected readonly pending = computed(
    () =>
      this.latestDraft() !== null ||
      this.planned().length > 0 ||
      (this.frames().snapshots.at(-1)?.duration ?? null) === null ||
      this.stateOf("tectonics")?.state === "stale",
  );
  protected readonly laterSnapshots = computed(() => this.frames().snapshots.length > 1);
  protected snapshotId(years: number): string {
    return `${this.body()?.id}-${Math.round(years)}`;
  }
  protected readonly nextSnapshot = computed(() => {
    const last = this.segments().at(-1);
    return last ? this.snapshotId(Number(last.label.slice(last.label.lastIndexOf("-") + 1)) + this.duration() * 1e6) : "";
  });
  protected readonly splitAt = computed(() => {
    const slot = this.slot();
    const latest = this.frames().snapshots.find((p) => p.snapshot === this.frames().snapshot);
    if (!slot || !latest?.duration || slot.snapshot !== latest.snapshot || this.planned().length) return null;
    return slot.time > 0 && slot.time < latest.duration ? slot.time : null;
  });
  protected readonly markerRefusal = computed(() => (this.busy() ? "A build is running" : this.canStartSnapshot() ? null : "Reconstruct Tectonics first"));
  protected readonly splitTip = computed(() => {
    const refusal = this.markerRefusal();
    if (refusal) return refusal;
    const at = this.splitAt();
    const latest = this.frames().snapshot;
    if (at === null) return "Plan " + this.id(this.nextSnapshot());
    return "Split at " + this.id(this.snapshotId(Number(latest.slice(latest.lastIndexOf("-") + 1)) - at * 1e6));
  });
  protected readonly canStartSnapshot = computed(() => !this.frames().preview && this.frames().times.length > 0);
  protected readonly removingSnapshot = signal<"timeline" | "card" | null>(null);
  private readonly framesVersion = signal(0);
  protected readonly previewing = signal<{ body: string; step: string; error: string | null; running: boolean } | null>(null);
  private previewTimer = 0;
  private previewedKey = "";
  protected readonly frameSlot = signal(0);
  private readonly time = inject(TimeState);
  private readonly world = inject(WorldState);
  private framesOf = "";
  protected readonly starId = computed(() => {
    const body = this.body();
    return (body && starOf(this.world.entities(), this.world.byId().get(body.id))?.id) || null;
  });
  protected readonly slotYears = computed(() => {
    const frames = this.frames();
    const end = frames.start + (frames.snapshots.at(-1)?.duration ?? 0) * 1e6;
    return this.slots().map((slot) => Math.round(end - slot.age * 1e6));
  });
  protected readonly playing = signal(false);
  protected readonly wells = signal<Well[]>([]);
  protected readonly wellsDirty = signal(false);
  protected readonly showWells = signal(true);
  protected readonly confirming = signal(false);
  protected readonly repainting = signal<string | null>(null);
  protected readonly duration = computed(() => this.settings()?.["tectonics"]?.["duration"] ?? 0);
  protected readonly moment = computed(() => this.slot()?.age ?? 0);
  private player?: ReturnType<typeof setInterval>;
  private lastJob: "plates" | "next-snapshot" | "other" = "other";
  protected readonly PLACEHOLDER_PATTERNS = PLACEHOLDER_PATTERNS;
  protected readonly HAMMER = inject(DomSanitizer).bypassSecurityTrustHtml(MODE_GLYPH.build);
  protected readonly REMOVE_SNAPSHOT_HINT = (snapshot: string) =>
    `Removes ${formatSnapshotId(snapshot)}, the plate motion leading to it and every layer built for it; Settings decides whether they are deleted or kept as .removed.`;
  protected readonly TEMP = TEMP;
  protected readonly LENS_HELP = LENS_HELP;
  protected readonly LENS_ICONS = Object.fromEntries(Object.entries(LENS_ICONS).map(([name, svg]) => [name, inject(DomSanitizer).bypassSecurityTrustHtml(svg)])) as Record<string, SafeHtml>;
  protected readonly TIMELINE_ICONS = Object.fromEntries(Object.entries(TIMELINE_ICONS).map(([name, svg]) => [name, inject(DomSanitizer).bypassSecurityTrustHtml(svg)])) as Record<keyof typeof TIMELINE_ICONS, SafeHtml>;
  protected readonly WELL_ICONS = Object.fromEntries(Object.entries(WELL_ICONS).map(([name, svg]) => [name, inject(DomSanitizer).bypassSecurityTrustHtml(svg)])) as Record<keyof typeof WELL_ICONS, SafeHtml>;
  protected readonly APPLY_HELP =
    "Computes how the plates move up to each snapshot that is not applied yet: the motion starts at the snapshot before and runs for the time between them. Applied snapshots stay as they are, except the latest when its time changed.";
  protected readonly DRAWING_UNUSED = "The land drawn in continents.gpkg is left out: terrain.continents is 0 since the plates were fitted to it. Set it to 1 to fit the plates to it again.";
  protected readonly REGENERATE_CAUTION = "New plates replace the starting plates, the ones before the first snapshot. A drawn plates.gpkg is kept as plates.gpkg.bak; then the snapshots are applied again.";

  protected placeholderPattern(index: number): string {
    return PLACEHOLDER_PATTERNS[index % PLACEHOLDER_PATTERNS.length].id;
  }
  protected readonly LABELS = LABELS;
  protected readonly sheets = inject(SheetState);
  protected readonly viewport = inject(ViewportState);
  protected readonly bridge = desktop;

  private readonly showKey = computed(() => {
    const [project, body] = [this.project(), this.body()];
    const centre = this.view() === "globe" ? `/${this.globeCentre().join(",")}` : "";
    return project && body ? `${project.name}/${body.id}/${this.view()}${centre}` : "";
  });
  protected readonly body = computed<BodyInfo | null>(() => {
    const project = this.project();
    return project?.bodies.find((b) => b.id === this.bodyParam()) ?? project?.bodies.find((b) => b.id === project.planet) ?? null;
  });
  protected readonly ocean = linkedSignal(() => this.body()?.view.ocean ?? true);
  protected readonly merged = linkedSignal(() => this.body()?.view.merged ?? false);
  protected readonly layer = computed(() => {
    const id = stackIdOf(this.layerParam());
    return STACK.some((s) => s.id === id) ? id : "tectonics";
  });
  protected readonly current = computed<StackLayer>(() => STACK.find((s) => s.id === this.layer())!);
  protected readonly lenses = computed(() => lensesOf(this.current(), this.body()?.layers ?? []));
  protected readonly viewedSnapshot = computed(() => {
    const slot = this.slot();
    if (!slot) return this.snapshots()?.latest ?? null;
    const listed = this.frames().snapshots;
    const index = listed.findIndex((p) => p.snapshot === slot.snapshot);
    if (slot.time === 0) return slot.snapshot === TEMP ? null : slot.snapshot;
    return index > 0 && slot.time === listed[index].duration ? listed[index - 1].snapshot : null;
  });
  protected readonly builtHere = computed(() => this.builtAt(this.layer(), this.viewedSnapshot()));
  protected readonly buildCells = computed(() => {
    const snapshot = this.viewedSnapshot();
    const built = this.stepsOf(snapshot);
    return [this.layer(), ...this.mergedSteps()].map((step) => {
      const state = this.readable(this.states().find((s) => s.step === step));
      const missing = (BUILD_NEEDS[step] ?? []).filter((need) => !built.includes(need));
      const label =
        snapshot === null ? "Move the playhead onto a snapshot to build"
        : missing.length ? `Build ${missing.join(" and ")} for ${formatSnapshotId(snapshot)} first`
        : state?.state === "off" ? (state.reason ?? `${step} is off`)
        : `Build ${step} for ${formatSnapshotId(snapshot)}`;
      const blocked = snapshot === null || missing.length > 0 || state?.state === "off";
      const due = !this.busy() && !blocked && state?.state !== "blocked" && (!built.includes(step) || state?.state === "stale");
      const dot = step === this.layer() ? null : this.dotOf(step, state, built.includes(step));
      return { step, label, blocked, due, mark: BUILD_MARKS[step] ?? null, dot };
    });
  });
  protected readonly snapshotPoints = computed(() => {
    const applied = this.segments().filter((s) => !s.planned);
    return applied.map((seg, i) => ({ snapshot: seg.snapshot, at: seg.end, steps: this.stepsOf(seg.snapshot), latest: i === applied.length - 1, first: i === 0 }));
  });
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
        .catch((error: Error) => this.notes.fail(error.message));
    }
  }

  protected readonly stackTopDown = computed(() =>
    [...STACK].reverse().map((layer) => {
      const state = this.stateOf(layer.id);
      const here = this.builtAt(layer.id, this.viewedSnapshot());
      const title = state ? `${layer.name} · ${state.state}${state.reason ? ": " + state.reason : ""}` : layer.name;
      return { layer, title, state: state?.state ?? "", dot: this.dotOf(layer.id, state, here) };
    }),
  );

  protected readonly statePill = computed(() => {
    const state = this.layerState()?.state;
    if (state === "blocked" || state === "off") return state;
    return this.stackTopDown().find((s) => s.layer.id === this.layer())?.dot ?? state ?? "";
  });

  private dotOf(layer: string, state: StepState | undefined, built: boolean): string {
    if (state?.state === "stale") return "stale";
    if (state?.state === "off" || state?.state === "blocked") return "off";
    if (state?.state === "built" || built) return "built";
    const previewed = layer === "tectonics" ? this.frames().preview : (this.body()?.layers ?? []).some((l) => l.step === layer && l.preview);
    return previewed ? "preview" : "ready";
  }

  protected showSnapshot(snapshot: string): void {
    const slot = this.slots().findIndex((s) => s.snapshot === snapshot && s.time === 0);
    if (slot >= 0) this.goSlot(slot);
  }

  protected jumpTo(snapshot: string): void {
    const slot = this.slots().findIndex((s) => s.snapshot === snapshot);
    if (slot >= 0) this.goSlot(slot);
  }

  private stateOf(layer: string): StepState | undefined {
    return this.readable(this.states().find((s) => s.step === layer));
  }
  private readable(state: StepState | undefined): StepState | undefined {
    return state && { ...state, reason: state.reason && worded(state.reason) };
  }
  private readonly settingSpecs = resource({ loader: readSettingSpecs });
  private readonly mapSources = resource({ loader: readMapSources });
  protected readonly layerSources = computed(() =>
    this.mapSources.hasValue() ? [this.layer(), ...this.mergedSteps()].flatMap((step) => this.mapSources.value()?.[step] ?? []) : [],
  );
  protected settingHelp(key: string, section = this.layer()): string {
    const spec = this.settingSpecs.hasValue() ? this.settingSpecs.value()[section]?.[key] : undefined;
    if (!spec) return "";
    const range = spec.span && `${spec.span.low} – ${spec.span.high}${spec.unit ? " " + spec.unit : ""}`;
    const choices = spec.choices && spec.choices.map(([value, label]) => `${value} ${label}`).join(", ");
    return [spec.description, choices ?? range ?? (spec.unit ? `in ${spec.unit}` : null)].filter(Boolean).join(" · ");
  }
  protected readonly settingCards = computed(() => {
    const layer = this.layer();
    const section = this.settings()?.[layer];
    const entries = section ? Object.entries(section).filter(([key]) => !(layer === "tectonics" && key === "duration")) : [];
    const merged = this.mergedSteps().map((step) => ({ title: step, section: step, entries: Object.entries(this.settings()?.[step] ?? {}) }));
    return [
      { title: "technical", section: layer, entries: entries.filter(([key]) => TECHNICAL.includes(key)) },
      { title: "algorithmic", section: layer, entries: entries.filter(([key]) => !TECHNICAL.includes(key)) },
      ...merged,
    ].filter((card) => card.entries.length);
  });
  protected readonly mergedSteps = computed(() => Object.keys(MERGED_INTO).filter((step) => MERGED_INTO[step] === this.layer()));
  protected readonly areaIds = signal<number[]>([]);
  protected settingSpec(key: string, section = this.layer()): SettingSpec | null {
    return this.settingSpecs.hasValue() ? (this.settingSpecs.value()[section]?.[key] ?? null) : null;
  }
  protected controlOf(key: string, section = this.layer()): Control {
    return CONTROLS[section]?.[key] ?? "stepper";
  }
  protected readonly busy = computed(() => this.jobs.running());
  protected readonly layerHelp = computed(() =>
    [
      this.showsPreview()
        ? `A preview at a coarse resolution, from the current settings. ${this.current().perSnapshot ? "The hammer under the map builds it at the settings' resolution." : "Regenerate plates builds them at full resolution."}`
        : "",
    ].filter(Boolean).join(" "),
  );
  protected readonly snapshotsHelp = computed(
    () =>
      `A snapshot is the planet at one moment, named by its star's age in years: the plates have moved from the snapshot before it. + beside play plans ${formatSnapshotId(this.nextSnapshot())} after ${formatSnapshotId(this.segments().at(-1)?.label ?? this.frames().snapshot)}. Drag a mark or the 0 Ma end to set how long the plates move before that snapshot; Apply, beside the hammer, runs what is not applied yet. × above the latest mark, or in this card, removes the latest snapshot.`,
  );
  protected readonly wellsHelp = computed(() =>
    this.laterSnapshots()
      ? "Plates are generated before the first snapshot only; a later snapshot exists."
      : this.built()
        ? "Drag a well on the map, save, then regenerate the plates to let them follow."
        : "The preview follows the wells by itself; Regenerate plates builds them at full resolution.",
  );
  protected readonly progress = computed(() => {
    const fraction = this.jobs.fraction();
    return fraction === null ? 5 : fraction * 100;
  });
  protected readonly built = computed(() =>
    this.layer() === "tectonics" ? this.frames().times.length > 0 && !this.frames().preview : this.builtHere(),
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
    if (!this.current().perSnapshot) return state === "stale" ? `${this.current().name} · stale` : this.current().name;
    if (this.viewedSnapshot() === null) return "between snapshots";
    return this.builtHere() ? `${formatSnapshotId(this.viewedSnapshot()!)} · ${state === "stale" ? "stale" : "built"}` : this.previewable() ? "no preview yet" : "not built";
  });
  protected readonly badgeTone = computed(() => {
    const preview = this.previewing();
    if ((preview?.running && preview.step === this.layer()) || this.showsPreview()) return "warn";
    const state = this.layerState()?.state;
    if (state === "blocked") return "bad";
    if (state !== "built") return "";
    return !this.current().perSnapshot || (this.viewedSnapshot() !== null && this.builtHere()) ? "ok" : "";
  });
  protected readonly legend = computed(() =>
    this.lenses()
      .filter((l) => l.kind === "vector" && !l.editable && this.shown().has(l.name))
      .map((l) => ({ name: l.name, colour: `var(${COLOUR_TOKEN[GENERATED_COLOUR[l.name] ?? "ink"]})` })),
  );
  protected readonly koppen = signal<KoppenClass[]>([]);
  protected readonly allZones = signal(false);
  protected readonly zonesShown = computed(() => this.layer() === "climate" && this.basemap() === "koppen");
  protected readonly shownZones = computed(() => (this.allZones() ? this.koppen() : this.koppen().filter((zone) => zone.present)));
  protected readonly cursorText = computed(() => {
    const at = this.cursor();
    return at ? `lon ${at[0].toFixed(3)} · lat ${at[1].toFixed(3)}` : "lon — · lat —";
  });

  private readonly target = viewChild.required<ElementRef<HTMLElement>>("map");
  private readonly ready = signal(false);
  private editor: MapEditor | null = null;
  protected readonly mapCanvas = () => this.editor?.composite(2) ?? null;
  private wasRunning = false;

  constructor() {
    effect(() => {
      const [years, star] = [this.slotYears(), this.starId()];
      if (!star || !years.length) return;
      const moment = toYears(this.time.momentOf(star));
      let best = -1;
      years.forEach((y, i) => {
        if (y <= moment + 1e-6 && (best < 0 || y >= years[best])) best = i;
      });
      if (best < 0) best = years.indexOf(Math.min(...years));
      untracked(() => this.frameSlot.set(best));
    });
    this.load();
    const destroyRef = inject(DestroyRef);
    const host: HTMLElement = inject(ElementRef).nativeElement;
    afterRenderEffect(() => {
      this.layer();
      if (this.viewport.compact()) host.querySelector(".layer-strip [aria-pressed=true]")?.scrollIntoView({ block: "nearest", inline: "nearest" });
    });
    afterNextRender(() => {
      this.editor = new MapEditor(this.target().nativeElement, {
        failed: (error) => this.notes.fail(error.message),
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
      const known = layer === "tectonics" ? this.frames().snapshot !== "" : this.snapshots() !== null;
      const onLatest = layer === "tectonics" || this.viewedSnapshot() === this.snapshots()?.latest;
      if (!project || !body || running || built || !known || !onLatest || !PREVIEWED.includes(layer)) return;
      const key = `${project.name}/${body.id}/${layer}`;
      if (key === this.previewedKey) return;
      this.previewedKey = key;
      untracked(() => this.requestPreview(body.id, layer));
    });
    effect(() => {
      const body = this.body();
      const project = this.project();
      if (body && project && body.id !== this.bodyParam()) this.router.navigate(["/phi", body.id, this.layer()], { replaceUrl: true });
      if (body && project) untracked(() => this.loadBody(project.name, body.id));
    });
    effect(() => {
      const [project, body, snapshot, shown, running] = [this.project(), this.body(), this.viewedSnapshot(), this.zonesShown(), this.jobs.running()];
      if (!project || !body || !shown || running) return;
      readKoppen(project.name, body.id, snapshot)
        .then((classes) => this.koppen.set(classes))
        .catch((error: Error) => this.notes.fail(error.message));
    });
    effect(() => {
      const running = this.jobs.running();
      if (this.wasRunning && !running) untracked(() => this.afterJob());
      this.wasRunning = running;
    });
    effect(() => {
      const [ready, project, body, tectonic] = [this.ready(), this.project(), this.body(), this.layer() === "tectonics"];
      if (!ready || !project || !body) return;
      untracked(() => {
        this.loadTectonics(project.name, body.id);
        if (!tectonic) this.leaveTectonics();
      });
    });
    effect(() => {
      const [lenses, layer, chosen] = [this.lenses(), this.layer(), this.chosen()];
      if (lenses.length && !(layer in chosen)) untracked(() => this.toggle(lenses[0]));
    });
    effect(() => {
      const [ready, body, shown, underlay] = [this.ready(), this.body(), this.shown(), this.underlay()];
      if (ready && body) untracked(() => this.applyLenses(body, shown, underlay));
    });
    effect(() => {
      const viewed = String(this.viewedSnapshot());
      if (this.viewedBefore !== null && viewed !== this.viewedBefore) untracked(() => this.load());
      this.viewedBefore = viewed;
    });
    effect(() => {
      const [project, body, slot, tectonic, ready] = [this.project(), this.body(), this.slot(), this.layer() === "tectonics", this.ready()];
      this.merged();
      if (!ready || !project || !body) return;
      untracked(() => this.editor?.setFrame(tectonic && slot ? this.frameOf(project.name, body.id, slot) : null));
    });
    effect(() => {
      const [body, id] = [this.body(), this.viewedSnapshot()];
      const found = this.snapshots()?.snapshots.find((s) => s.snapshot === id);
      this.sheets.selectedSnapshot.set(body && found ? { body: body.id, id: found.snapshot, folder: found.folder } : null);
    });
    effect(() => {
      const [ready, shown] = [this.ready(), Boolean(this.body()?.ocean) && this.ocean()];
      if (ready) untracked(() => this.editor?.setOcean(shown));
    });
    destroyRef.onDestroy(() => {
      clearInterval(this.player);
      this.sheets.selectedSnapshot.set(null);
    });
  }

  protected pick(layer: string): void {
    const body = this.body();
    if (body) this.router.navigate(["/phi", body.id, layer]);
  }

  protected cancellable(): boolean {
    const steps = this.jobs.job()?.steps;
    if (steps?.length === 1 && steps[0] === this.layer()) return true;
    return this.layer() === "tectonics" && (this.lastJob === "plates" || this.lastJob === "next-snapshot");
  }

  protected isShown(lens: LayerInfo): boolean {
    return lens.kind === "raster" ? this.basemap() === lens.name : this.shown().has(lens.name);
  }

  protected toggleOcean(): void {
    const [project, body] = [this.project(), this.body()];
    if (!project || !body) return;
    this.ocean.set(!this.ocean());
    this.run(writeView(project.name, body.id, { ocean: this.ocean() }));
  }

  protected toggleMerged(): void {
    const [project, body] = [this.project(), this.body()];
    if (!project || !body) return;
    this.merged.set(!this.merged());
    this.run(writeView(project.name, body.id, { merged: this.merged() }));
  }

  protected toggle(lens: LayerInfo): void {
    const layer = this.layer();
    this.chosen.update((all) => {
      const { shown, basemap } = all[layer] ?? { shown: [], basemap: null };
      const next =
        lens.kind === "raster" ? { shown, basemap: basemap === lens.name ? null : lens.name }
        : { shown: shown.includes(lens.name) ? shown.filter((n) => n !== lens.name) : [...shown, lens.name], basemap };
      const chosen = { ...all, [layer]: next };
      sessionStorage.setItem(CHOSEN_LENSES, JSON.stringify(chosen));
      return chosen;
    });
  }

  private applyLenses(body: BodyInfo, shown: ReadonlySet<string>, underlay: string | null): void {
    const editor = this.editor;
    if (!editor) return;
    for (const layer of body.layers) {
      if (layer.editable) editor.setDrawingVisible(layer.name, shown.has(layer.name));
      else if (layer.kind === "vector") editor.setGenerated(layer.name, shown.has(layer.name));
    }
    if (underlay === this.shownUnderlay) return;
    editor.setBasemap(underlay);
    this.shownUnderlay = underlay;
  }

  private stepsOf(snapshot: string | null): string[] {
    return this.snapshots()?.snapshots.find((s) => s.snapshot === snapshot)?.steps ?? [];
  }

  protected buildLayer(step: string): void {
    const refusal = this.jobs.refusal();
    if (refusal) {
      this.notes.fail(refusal);
      return;
    }
    const imported = this.states().find((s) => s.step === step)?.imported;
    if (imported) {
      this.repainting.set(imported);
      return;
    }
    this.jobs.start([step], this.viewedSnapshot());
  }

  protected repaint(): void {
    this.repainting.set(null);
    this.jobs.start(null, this.viewedSnapshot(), false, false, null, null, true);
  }

  private builtAt(layer: string, snapshot: string | null): boolean {
    return this.stepsOf(snapshot).includes(layer);
  }

  protected togglePlay(): void {
    if (this.playing()) {
      clearInterval(this.player);
      this.playing.set(false);
      return;
    }
    this.playing.set(true);
    this.player = setInterval(() => this.goSlot(this.nextSlot(1, true)), 400);
  }

  protected playheadGrabbed = false;

  protected scrubAt(event: PointerEvent): void {
    const track = (event.currentTarget as HTMLElement).closest(".track")!.getBoundingClientRect();
    this.goSlot(this.slotAt((event.clientX - track.left) / track.width));
  }

  protected grabPlayhead(event: PointerEvent): void {
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    this.playheadGrabbed = true;
    this.playing.set(false);
  }

  protected movePlayhead(event: PointerEvent): void {
    if (!this.playheadGrabbed) return;
    const track = (event.currentTarget as HTMLElement).closest(".track")!.getBoundingClientRect();
    this.goSlot(this.slotAt((event.clientX - track.left) / track.width));
  }

  protected stepPlayhead(event: KeyboardEvent): void {
    const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    this.goSlot(this.nextSlot(step, false));
  }

  private nextSlot(step: number, wrap: boolean): number {
    const [years, count] = [this.slotYears(), this.slots().length];
    let at = this.frameSlot();
    for (let i = 0; i < count; i++) {
      const next = at + step;
      if (next < 0 || next >= count) {
        if (!wrap) return at;
        return next < 0 ? count - 1 : 0;
      }
      at = next;
      if (years[at] !== years[this.frameSlot()]) return at;
    }
    return at;
  }

  private goSlot(index: number): void {
    const [star, years] = [this.starId(), this.slotYears()[index]];
    this.frameSlot.set(index);
    if (star && years !== undefined) this.time.setMoment(star, fromYears(years));
  }

  private slotAt(fraction: number): number {
    const age = this.appliedSpan() - fraction * this.timelineSpan();
    const slots = this.slots();
    let best = 0;
    slots.forEach((slot, i) => {
      if (Math.abs(slot.age - age) < Math.abs(slots[best].age - age)) best = i;
    });
    return best;
  }

  protected removeMarker(segment: number): void {
    const planned = segment - this.frames().snapshots.length;
    this.planned.update((markers) => markers.filter((_, j) => j !== planned));
  }

  protected splitLatest(): void {
    this.jobs.start(null, null, false, false, null, this.body()!.id, false, null, null, this.splitAt());
  }

  protected addMarker(): void {
    this.planned.update((planned) => [...planned, this.duration()]);
  }

  protected readonly erosionDraft = signal<number | null>(null);
  protected readonly erosionBand = computed(() => {
    if (this.layer() !== "terrain" || !this.segments().length) return null;
    const duration = this.erosionDraft() ?? this.settings()?.["erosion"]?.["duration"] ?? 0;
    const end = this.segments().at(-1)!.end;
    return { duration, end, start: Math.max(0, end - (100 * duration) / this.timelineSpan()) };
  });
  private erosionGrab: { x: number; duration: number; myrPerPx: number } | null = null;

  protected grabErosion(event: PointerEvent): void {
    const track = (event.currentTarget as HTMLElement).closest(".track")!.getBoundingClientRect();
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    this.erosionGrab = { x: event.clientX, duration: this.erosionBand()?.duration ?? 0, myrPerPx: this.timelineSpan() / track.width };
  }

  protected moveErosion(event: PointerEvent): void {
    const grab = this.erosionGrab;
    const span = this.settingSpec("duration", "erosion")?.span;
    if (!grab || !span) return;
    const duration = grab.duration - (event.clientX - grab.x) * grab.myrPerPx;
    this.erosionDraft.set(Math.round(Math.min(span.high, Math.max(span.low, duration)) * 10) / 10);
  }

  protected dropErosion(): void {
    const duration = this.erosionDraft();
    this.erosionGrab = null;
    this.erosionDraft.set(null);
    if (duration !== null && duration !== this.settings()?.["erosion"]?.["duration"]) this.setSetting("duration", duration, "erosion");
  }

  protected grabMark(event: PointerEvent, mark: number): void {
    const segments = this.segments();
    const index = mark - 1;
    if (index < 0 || !segments[index]?.editable) return;
    const track = (event.currentTarget as HTMLElement).closest(".track")!.getBoundingClientRect();
    const total = segments.reduce((sum, s) => sum + s.duration, 0);
    const start = segments.slice(0, index).reduce((sum, s) => sum + s.duration, 0);
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    this.grabbed = { index, x: event.clientX, pointer: event.clientX, start, track, moved: false };
    this.heldSpan.set(total);
  }

  protected moveMark(event: PointerEvent): void {
    const grabbed = this.grabbed;
    if (!grabbed) return;
    grabbed.pointer = event.clientX;
    if (Math.abs(event.clientX - grabbed.x) > 2) grabbed.moved = true;
    const past = event.clientX > grabbed.track.right;
    if (past && !this.zoomingOut) this.zoomingOut = window.setInterval(() => this.zoomOut(), ZOOM_OUT_MS);
    if (!past) this.stopZoomingOut();
    this.dragMark();
  }

  private zoomOut(): void {
    this.heldSpan.update((span) => (span ?? 0) * ZOOM_OUT_FACTOR);
    this.dragMark();
  }

  private stopZoomingOut(): void {
    clearInterval(this.zoomingOut);
    this.zoomingOut = 0;
  }

  private dragMark(): void {
    const grabbed = this.grabbed;
    if (!grabbed) return;
    const step = this.settings()?.["tectonics"]?.["step"] ?? 1;
    const share = clamp((grabbed.pointer - grabbed.track.left) / grabbed.track.width, 0, 1);
    this.setDuration(grabbed.index, Math.max(step, Math.round((share * (this.heldSpan() ?? 0) - grabbed.start) / step) * step));
  }

  protected dropMark(snapshot: string | null): void {
    const moved = this.grabbed?.moved ?? false;
    this.stopZoomingOut();
    this.grabbed = null;
    this.heldSpan.set(null);
    if (!moved && snapshot) this.jumpTo(snapshot);
  }

  private setDuration(index: number, duration: number): void {
    const listed = this.frames().snapshots;
    if (index < listed.length) {
      this.latestDraft.set(duration === listed[index].duration ? null : duration);
      return;
    }
    this.planned.update((planned) => planned.map((d, j) => (j === index - listed.length ? duration : d)));
  }

  protected applySnapshots(): void {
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
    if (refusal) return this.notes.fail(refusal);
    this.applying = [...this.planned()];
    const latest = this.frames().snapshots.at(-1);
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
        this.lastJob = "next-snapshot";
        this.jobs.start(null, null, false, true);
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
    if (refusal) return this.notes.fail(refusal);
    this.lastJob = "plates";
    this.jobs.start(null, null, true);
  }


  protected dropSnapshot(): void {
    const [project, body] = [this.project(), this.body()];
    this.removingSnapshot.set(null);
    if (!project || !body) return;
    this.playing.set(false);
    clearInterval(this.player);
    this.run(
      removeSnapshot(project.name, body.id, this.frames().snapshot).then((frames) => {
        this.showFrames(frames);
        this.load();
      }),
    );
  }

  private frameOf(project: string, body: string, slot: { snapshot: string; time: number }) {
    return {
      plates: frameUrl(project, body, slot.snapshot, slot.time, "plates", this.framesVersion()),
      continents: frameUrl(project, body, slot.snapshot, slot.time, "continents", this.framesVersion(), this.merged()),
      merged: this.merged(),
    };
  }

  private showFrames(frames: Frames): void {
    const [count, body] = [this.slots().length, this.body()?.id ?? ""];
    const same = this.framesOf === body;
    this.framesOf = body;
    this.frames.set(frames);
    this.framesVersion.set(Date.now());
    const slots = this.slots().length;
    if (same && count && slots !== count) this.goSlot(slots - 1);
    else this.frameSlot.set(Math.min(this.frameSlot(), Math.max(0, slots - 1)));
  }

  private afterJob(): void {
    const succeeded = this.jobs.job()?.state === "succeeded";
    if ((this.lastJob === "plates" || this.lastJob === "next-snapshot") && succeeded) {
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
          .then((started) => this.followPreview(started)),
      );
    }, PREVIEW_DEBOUNCE_MS);
  }

  protected setSetting(key: string, value: number, section = this.layer()): void {
    const [project, body] = [this.project(), this.body()];
    if (!project || !body) return;
    this.run(
      changeSettings(project.name, body.id, section, { [key]: value }).then((settings) => {
        this.settings.set(settings);
        if (this.previewable() && !this.built()) this.requestPreview(body.id, this.layer());
      }),
    );
  }

  private requestPreview(body: string, step: string): void {
    clearTimeout(this.previewTimer);
    this.previewTimer = window.setTimeout(() => {
      this.previewing.set({ body, step, error: null, running: true });
      this.run(startPreview(body, step).then((started) => this.followPreview(started)));
    }, PREVIEW_DEBOUNCE_MS);
  }

  private async followPreview({ body, step, started }: Preview): Promise<void> {
    const name = `Preview of ${step} for ${body}`;
    this.notes.build("INFO", name);
    for (;;) {
      await new Promise((resolve) => setTimeout(resolve, 1000));
      const latest = (await readPreviews()).find((p) => p.body === body);
      const own = latest?.started === started;
      if (own && latest.state === "running") continue;
      if (!own || latest.state === "replaced") {
        this.notes.build("INFO", `${name} replaced`);
        if (!(latest?.state === "running" && latest.step === step)) this.previewing.update((p) => (p?.body === body && p.step === step ? null : p));
        return;
      }
      this.previewing.set({ body, step, error: latest.error, running: false });
      if (latest.state === "failed") this.notes.fail(`Preview of ${step} failed: ${latest.error ?? "see the server log"}`);
      else this.notes.build("INFO", `${name} done`);
      this.load();
      return;
    }
  }

  protected onKey(event: KeyboardEvent): void {
    if (event.target instanceof HTMLInputElement) return;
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
          if (projects.length) this.project.set(this.betweenSnapshots(await describeProject(projects[0].name, this.viewedSnapshot())));
        }),
    );
  }

  private betweenSnapshots(project: ProjectInfo): ProjectInfo {
    if (!this.frames().snapshot || this.viewedSnapshot() !== null) return project;
    const kept = (layer: LayerInfo) => layer.editable || layer.step === "tectonics" || layer.preview;
    return { ...project, bodies: project.bodies.map((b) => ({ ...b, layers: b.layers.filter(kept) })) };
  }

  private loadBody(project: string, body: string): void {
    this.run(Promise.all([readSnapshots(project, body), readSettings(project, body), readStates(project, body, this.viewedSnapshot())]).then(([snapshots, settings, states]) => {
      this.snapshots.set(snapshots);
      this.settings.set(settings);
      this.states.set(states);
    }));
    this.areaIds.set([]);
    if (this.body()?.layers.some((l) => l.name === "areas")) {
      this.run(readVector(`${bodyUrl(project, body)}/vector/areas`).then(({ collection }) =>
        this.areaIds.set(((collection as { features: { id: number }[] }).features ?? []).map((f) => Number(f.id)).sort((a, b) => a - b)),
      ));
    }
  }

  private run(action: Promise<unknown>): void {
    action.catch((error: Error) => this.notes.fail(error.message));
  }

  private refreshed(body: BodyInfo): void {
    const editor = this.editor;
    if (!editor) return;
    editor.refresh(this.project()!, body);
    this.loadPlaneImages(this.project()!, body);
    this.applyLenses(body, this.shown(), this.underlay());
  }

  private show(project: ProjectInfo, body: BodyInfo, view: ViewName): void {
    const editor = this.editor!;
    this.shownKey = untracked(this.showKey);
    this.loadPlaneImages(project, body);
    editor.show(project, body, view, this.globeCentre());
    this.shownUnderlay = undefined;
    this.applyLenses(body, this.shown(), this.underlay());
    if (this.layer() === "tectonics") {
      this.drawWells();
      const slot = this.slot();
      if (slot) editor.setFrame(this.frameOf(project.name, body.id, slot));
    }
  }
}

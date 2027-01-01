import { SaveGraphic } from "../shell/save-graphic";
import { LENS_HELP, LENS_ICONS } from "./lens-icons";
import { Tip } from "../shell/tooltip";
import { Component, DestroyRef, ElementRef, afterNextRender, afterRenderEffect, computed, effect, inject, input, linkedSignal, resource, signal, untracked, viewChild } from "@angular/core";
import { DomSanitizer, type SafeHtml } from "@angular/platform-browser";
import { Router } from "@angular/router";
import { ApiError, fetchSettings, saveSettings } from "@src/api/client";
import { formatSnapshotId, grouped, parseNumber } from "@src/lib/format";
import { NgTemplateOutlet } from "@angular/common";
import { ClimateDiagram } from "./climate-diagram";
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
  readMapRamps,
  readVector,
  bodyUrl,
  type SettingSpec,
  readSnapshots,
  type Snapshots,
  readStates,
  readKoppen,
  type KoppenClass,
  startPreview,
  startRender,
  readRender,
  stopRender,
  readRendered,
  type Render,
  type Preview,
  readWells,
  readPoint,
  type PointValues,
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
import { cityName, GENERATED_COLOUR, KINDS, PX_PER_MM, type Kind } from "../map/styles";
import { Grid } from "../shell/grid";
import { MODE_GLYPH } from "../shell/glyphs";
import { MapWidth } from "../shell/new-world-sheet";
import { ProjectState } from "../state/project";
import { TimeState, fromYears, toYears } from "../state/time";
import { WorldState } from "../state/world";
import { starOf } from "../sigma/model";
import { Info } from "../shell/info";
import { JobState } from "../state/jobs";
import { WatchState } from "../state/watch";
import { LogState } from "../state/log";
import { desktop } from "../state/project";
import { SheetState } from "../state/sheets";
import { ViewportState } from "../state/viewport";
import { BASEMAP_PREFERENCE, MERGED_INTO, NOT_ON_PLANES, STACK, lensesOf, stackIdOf, worded, type StackLayer } from "./layers";
import { clamp } from "../sigma/drawing";
import { LONG_DAY, hasLongDay } from "../sigma/notices";
import { SettingControl, type Control } from "./setting-control";
import { CONTROLS, LABELS, TECHNICAL } from "./settings";
import { LightDisc, type Light } from "./light-disc";

const PREVIEWED = ["tectonics", "terrain", "climate", "hydrology", "deserts", "networks", "texture"];
const PREVIEW_DEBOUNCE_MS = 800;
const DEFAULT_MYR_PER_FRAME = 5;
const NEUTRAL_VEGETATION = "#5e723a";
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
};
const RAMP_NUMBERS = 6;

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
  live: '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M1.5 9c2-3.6 4.6-5.2 7.5-5.2S14.5 5.4 16.5 9c-2 3.6-4.6 5.2-7.5 5.2S3.5 12.6 1.5 9z" /><path d="M7.8 7v4l3.2-2z" /></svg>',
  apply: '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M1.5 14.5h15M3 12v5M9 12v5M15 12v5" /><path d="M2 6.5h13M12 3.5l3 3-3 3" /></svg>',
  start: '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M10.5 3H6.5v12h4" /></svg>',
  end: '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M7.5 3h4v12h-4" /></svg>',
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
  imports: [NgTemplateOutlet, ClimateDiagram, SaveGraphic, Tip, Grid, Info, LightDisc, MapWidth, SettingControl],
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
        @if (viewport.compact()) { <ng-container [ngTemplateOutlet]="pointCard" /> }
        @if (frames().phase) {
          <div class="timeline snapshots" tabindex="-1" [inert]="jobs.locked()" (keydown)="stepPlayhead($event)">
            <button class="sh-button play" [disabled]="!slots().length" (click)="togglePlay()" [attr.aria-label]="playing() ? 'Pause' : 'Play'">{{ playing() ? "❚❚" : "▶" }}</button>
            <div class="sh-grid multi merge" role="group" aria-label="Merge continents">
              <button class="sh-cell" [attr.aria-pressed]="merged()" aria-label="Merge continents" [shTip]="'Merge continents'" [innerHTML]="TIMELINE_ICONS.merge" (click)="toggleMerged()"></button>
            </div>
            <div class="sh-grid multi merge" role="group" aria-label="Live preview">
              <button class="sh-cell" [attr.aria-pressed]="live()" aria-label="Live preview" [shTip]="'Live preview'" [innerHTML]="TIMELINE_ICONS.live" (click)="toggleLive()"></button>
            </div>
            <div class="track">
              @for (band of phaseBands(); track band.phase) {
                <span class="band" [class.alt]="band.alt" [class.added]="band.added" [style.left.%]="band.start" [style.width.%]="band.end - band.start"></span>
              }
              <div class="ruler" (pointerdown)="scrubAt($event)">
                @for (tick of rulerTicks(); track tick.at) {
                  <span class="tick" [class.major]="tick.label !== null" [style.left.%]="tick.at">@if (tick.label !== null) {<span class="tick-label">{{ tick.label }}</span>}</span>
                }
              </div>
              @if (slots().length) {
                <span class="playhead" role="slider" tabindex="0" aria-label="Moment" [attr.aria-valuenow]="age()" [style.left.%]="playheadAt()"
                      (pointerdown)="grabPlayhead($event)" (pointermove)="movePlayhead($event)" (pointerup)="releasePlayhead()" (pointercancel)="releasePlayhead()"><i></i>
                  <button class="marker" [shTip]="snapshotTip()" [attr.aria-label]="snapshotTip()" [attr.aria-disabled]="snapshotRefusal() !== null"
                          (pointerdown)="$event.stopPropagation()" (click)="snapshotRefusal() !== null || addSnapshot()">+</button>
                </span>
              }
              @if (renderShown()) {
                @for (marker of renderMarkers(); track marker.which) {
                  <span class="render-mark" [class]="'render-mark ' + marker.which" role="slider" tabindex="0" [attr.aria-label]="marker.which + ' marker'" [attr.aria-valuenow]="marker.age" [shTip]="marker.which + ' marker · ' + marker.age + ' Ma'" [style.left.%]="marker.at"
                        (pointerdown)="grabMarker($event)" (pointermove)="moveMarker($event, marker.which)" (pointerup)="dropMarker()" (pointercancel)="dropMarker()"></span>
                }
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
                    <span class="s-row">
                      <button class="snap-s" [attr.aria-label]="point.snapshot" (click)="showSnapshot(point.snapshot)">S</button>
                      @if (!point.present) {
                        <button class="remove-snapshot" [shTip]="'Remove ' + id(point.snapshot)" [attr.aria-label]="'Remove ' + point.snapshot" [disabled]="busy()"
                                (click)="removing.set({ snapshot: point.snapshot, where: 'timeline' })">×</button>
                      }
                    </span>
                  </span>
                </span>
              }
              @if (erosionBand(); as band) {
                <span class="erosion" [style.left.%]="band.start" [style.width.%]="band.end - band.start">
                  <i class="edge" role="slider" tabindex="-1" aria-label="erosion duration" (pointerdown)="grabErosion($event)" (pointermove)="moveErosion($event)" (pointerup)="dropErosion()"></i>
                  <span class="sh-micro">erosion {{ band.duration }} Myr</span>
                </span>
              }
              @if (appliedSpan()) {
                <span class="end-mark" [class.draggable]="canMovePresent()" [style.left.%]="endAt()" (pointerdown)="grabEnd($event)" (pointermove)="moveEnd($event)" (pointerup)="dropEnd()" (pointercancel)="cancelEnd()">
                  <i class="bracket"></i><span class="sh-micro">0 Ma</span>
                </span>
              }
            </div>
            @if (layer() !== "tectonics" && !slots().length) {
              <span class="sh-micro faint">not reconstructed yet</span>
            }
          </div>
          @if (removing(); as gone) {
            @if (gone.where === "timeline") {
              <div class="timeline-actions" [inert]="jobs.locked()">
                <span class="hint">{{ REMOVE_SNAPSHOT_HINT(gone.snapshot) }}</span>
                <button class="sh-button danger" (click)="dropSnapshot()">Remove {{ id(gone.snapshot) }}</button>
                <button class="sh-button" (click)="removing.set(null)">Keep</button>
              </div>
            }
          }
          @if (shortening(); as cut) {
            <div class="timeline-actions" [inert]="jobs.locked()">
              <span class="hint">Shortening by {{ -cut.by }} Myr removes {{ cut.ids }} and every layer built for them.</span>
              <button class="sh-button danger" (click)="shorten()">Shorten</button>
              <button class="sh-button" (click)="keepLength()">Keep</button>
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
          @if (longDay()) { <p class="hint">{{ LONG_DAY.join(" ") }}</p> }
        </div>

        @if (!viewport.compact()) { <ng-container [ngTemplateOutlet]="pointCard" /> }
        @if (results().length) {
          <section class="sh-card">
            <span class="title sh-micro">Build</span>
            @for (row of results(); track row.label) { <div class="setting"><span class="sh-micro">{{ row.label }}</span><output class="sh-pill" [class.warn]="row.warn">{{ row.value }}</output></div> }
          </section>
        }

        @if (layer() === "tectonics") {
          <section class="sh-card">
            <span class="title sh-micro">Snapshots · {{ listedSnapshots().length }}<sh-info [text]="snapshotsHelp()" docs="concepts/snapshots" /></span>
            <ul class="list">
              @for (s of listedSnapshots(); track s.snapshot) {
                <li><span>{{ id(s.snapshot) }} · {{ s.present ? "present" : s.ma + " Ma" }}</span><span>@if (!s.present) {<button class="remove-listed" [shTip]="'Remove ' + id(s.snapshot)" [attr.aria-label]="'Remove ' + s.snapshot" [disabled]="busy()" (click)="removing.set({ snapshot: s.snapshot, where: 'card' })">×</button>}</span></li>
              }
            </ul>
            @if (removing(); as gone) {
              @if (gone.where === "card") {
                <p class="hint">{{ REMOVE_SNAPSHOT_HINT(gone.snapshot) }}</p>
                <div class="row-buttons">
                  <button class="sh-button danger" (click)="dropSnapshot()">Remove {{ id(gone.snapshot) }}</button>
                  <button class="sh-button" (click)="removing.set(null)">Keep</button>
                </div>
              }
            }
          </section>
          <section class="sh-card">
            <span class="title sh-micro">Convection wells · {{ wells().length }}<sh-info [text]="wellsHelp()" docs="concepts/mantle-convections" /></span>
            <div class="sh-grid wells" role="group" aria-label="Convection wells">
              <button class="sh-cell" [attr.aria-pressed]="showWells()" [attr.aria-label]="(showWells() ? 'hide' : 'show') + ' on the map'" [shTip]="(showWells() ? 'hide' : 'show') + ' on the map'" [innerHTML]="WELL_ICONS.eye" (click)="toggleWells()"></button>
              <button class="sh-cell" aria-label="+ upwelling" shTip="+ upwelling" [disabled]="laterSnapshots()" [innerHTML]="WELL_ICONS.up" (click)="addWell('up')"></button>
              <button class="sh-cell" aria-label="+ downwelling" shTip="+ downwelling" [disabled]="laterSnapshots()" [innerHTML]="WELL_ICONS.down" (click)="addWell('down')"></button>
              <button class="sh-cell" aria-label="remove the last" shTip="remove the last" [disabled]="!wells().length || laterSnapshots()" [innerHTML]="WELL_ICONS.bin" (click)="removeWell()"></button>
              <button class="sh-cell" aria-label="Save wells" shTip="Save wells" [disabled]="!wellsDirty()" [innerHTML]="WELL_ICONS.save" (click)="saveWells()"></button>
            </div>
          </section>
        }

        @if (renderShown()) {
          <section class="sh-card render">
            <span class="title sh-micro">Render timeline preview span<sh-info [text]="RENDER_HELP" docs="concepts/previews" /></span>
            <div class="setting"><span class="sh-micro">Range</span><output class="sh-pill">{{ renderRange().from }} → {{ renderRange().to }} Ma</output></div>
            <div class="setting"><span class="sh-micro">Markers</span>
              <div class="marker-cells">
                <div class="sh-grid markers" role="group" aria-label="Render markers">
                  <button class="sh-cell" aria-label="Set start marker" shTip="Set start marker" [disabled]="!!rendering()" [innerHTML]="TIMELINE_ICONS.start" (click)="setMarker('start')"></button>
                  <button class="sh-cell" aria-label="Set end marker" shTip="Set end marker" [disabled]="!!rendering()" [innerHTML]="TIMELINE_ICONS.end" (click)="setMarker('end')"></button>
                </div>
                <div class="sh-grid markers"><button class="sh-cell" aria-label="Clear markers" shTip="Clear markers" [disabled]="!!rendering() || !markersSet()" [innerHTML]="WELL_ICONS.bin" (click)="clearMarkers()"></button></div>
              </div>
            </div>
            <div class="setting"><span class="sh-micro">Frames</span><input class="sh-pill number" type="text" inputmode="numeric" [value]="frameCount()" (change)="setFrames($event.target)" /></div>
            <div class="setting"><span class="sh-micro">Resolution · °<sh-info text="The preview resolution, the same as in Settings: changing it here changes it there." /></span><input class="sh-pill number" type="text" inputmode="decimal" [value]="previewResolution() ?? ''" (change)="setResolution($event.target)" /></div>
            @if (rendering(); as r) {
              <div class="render-progress"><span class="sh-micro">frame {{ r.done }} / {{ r.total ?? frameCount() }}</span><button class="sh-button" (click)="cancelRender()">Cancel</button></div>
            } @else {
              <button class="sh-button go" [disabled]="busy() || !appliedSpan()" (click)="render()">Render preview</button>
            }
            @if (renderError()) { <p class="hint">{{ renderError() }}</p> }
          </section>
        }

        @for (card of settingCards(); track card.title) {
          <section class="sh-card">
            <span class="title sh-micro">{{ card.title }}</span>
            @if (card.section === "texture" && card.title === "algorithmic" && light(); as l) { <sh-light-disc [azimuth]="l.azimuth" [shading]="l.shading" (turned)="turning.set($event)" (released)="saveLight()" /> }
            @for (entry of card.entries; track entry[0]) {
              <div class="setting"><span class="sh-micro">{{ LABELS[entry[0]] ?? entry[0] }}@if (settingHelp(entry[0], card.section); as help) {<sh-info [text]="help" [docs]="'development/definitions/layers/settings-' + card.section" />}</span>
                <sh-setting-control [name]="entry[0]" [value]="lit(entry[0], card.section) ?? entry[1]" [spec]="settingSpec(entry[0], card.section)" [control]="controlOf(entry[0], card.section)" [areas]="areas()" (changed)="setSetting(entry[0], $event, card.section)" /></div>
            }
          </section>
        }

        @if (vegetation(); as v) {
          <section class="sh-card">
            <span class="title sh-micro">vegetation@if (settingHelp("vegetation", "texture"); as help) {<sh-info [text]="help" [docs]="'development/definitions/layers/settings-texture'" />}</span>
            <div class="swatches" role="group" aria-label="Vegetation">
              <button class="swatch" [attr.aria-pressed]="!v.chosen" (click)="setSetting('vegetation', 0, 'texture')"><i [style.background]="NEUTRAL_VEGETATION"></i><span class="sh-micro">neutral</span><small>green as on Earth</small></button>
              <button class="swatch" [attr.aria-pressed]="v.chosen" [attr.aria-disabled]="!v.plant" [shTip]="v.plant ? '' : 'No Biosphere on this body: the vegetation stays neutral'" (click)="v.plant && setSetting('vegetation', 1, 'texture')"><i [style.background]="v.plant ?? 'transparent'"></i><span class="sh-micro">plant color</span><small>as on the planet</small></button>
            </div>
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

        @if (legend().length || ramp()) {
          <section class="sh-card legend">
            <span class="title sh-micro">Legend</span>
            @if (ramp(); as r) {
              <span>{{ r.name }}, {{ r.unit }}</span>
              <i class="ramp" [style.background]="r.gradient"></i>
              <div class="ticks sh-micro">@for (tick of r.ticks; track tick.at) {<span [style.left.%]="tick.at">{{ tick.value }}</span>}</div>
            }
            @for (item of legend(); track item.name) {
              <div>
                @if (item.mm) { <i class="line" [style.border-top]="lineOf(item)"></i> } @else { <i [style.background]="item.colour"></i> }
                {{ item.name }}
              </div>
            }
          </section>
        }


      </aside>
    </div>
    <ng-template #pointCard>
      @if (pointRows().length) {
        <section class="sh-card point">
          <span class="title sh-micro">lon {{ point()!.lon.toFixed(2) }} · lat {{ point()!.lat.toFixed(2) }}<button class="remove-listed" aria-label="Close" (click)="picked.set(null)">×</button></span>
          <div class="values">@for (row of pointRows(); track row.label) { <div class="setting"><span class="sh-micro">{{ row.label }}</span><output class="sh-pill" [shTip]="row.help">{{ row.value }}</output></div> }</div>
          @if (point()!.climate; as climate) { <sh-climate-diagram [climate]="climate" /> }
          @else if (climateWithoutMonths()) { <p class="hint">Build Climate again for its values here.</p> }
        </section>
      }
    </ng-template>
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
    .swatches { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    .swatch { all: unset; box-sizing: border-box; display: grid; justify-items: center; gap: 4px; padding: 10px 6px 8px; border-radius: var(--radius-cell); cursor: pointer; text-align: center; box-shadow: var(--shadow-raise); }
    .swatch:hover { background: var(--hover-wash); }
    .swatch[aria-pressed="true"] { box-shadow: var(--shadow-press), inset 0 0 0 1.5px var(--accent); }
    .swatch[aria-disabled="true"] { cursor: default; opacity: 0.4; }
    .swatch i { width: 100%; height: 28px; border-radius: 3px; box-shadow: inset 0 0 0 1px var(--hair); }
    .swatch small { font-size: 11px; color: var(--ink-dim); }
    .mpanel .sh-card { grid-template-columns: minmax(0, 1fr); min-width: 0; }
    .setting { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
    .setting input { width: 11ch; font: inherit; font-size: 13px; text-align: right; color: var(--on-field); background: var(--field); border: none; border-radius: 3px; padding: 3px 10px; font-variant-numeric: tabular-nums; }
    .defs { position: absolute; width: 0; height: 0; }
    .bottombar { position: absolute; left: 12px; right: 12px; bottom: 12px; display: flex; justify-content: center; align-items: center; gap: 10px; pointer-events: none; }
    .bottombar > * { pointer-events: auto; }
    .bottombar > .sh-grid { background: var(--surface-raised); }
    .play, .merge { box-shadow: var(--shadow-raise); }
    .merge { align-self: center; background: var(--surface-raised); }
    .merge .sh-cell { min-width: 34px; }
    .merge ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; stroke-linejoin: round; }
    .build .sh-cell.due:not(:disabled) { background: var(--accent); color: var(--on-accent); }
    .bottombar .sh-cell { min-width: 40px; padding: 0 9px; font: 600 11px var(--font-ui); }
    .views .sh-cell, .lens { min-width: 34px; }
    @container (max-width: 910px) { .bottombar .sh-cell { padding: 0; } }
    @container (max-width: 660px) { .bottombar .sh-cell { min-width: 27px; } }
    .lens ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; stroke-linecap: round; stroke-linejoin: round; }
    .lens ::ng-deep .fill { fill: currentColor; stroke: none; }
    .views ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; }
    .cursor { position: absolute; right: 14px; bottom: 60px; color: var(--ink-dim); pointer-events: none; }
    .sh-pill.warn { color: var(--warn); }
    .sh-layer .label { align-items: baseline; }
    .track { position: relative; flex: 1; height: 44px; margin-right: 56px; }
    .track .band { position: absolute; top: 20px; height: 4px; border-radius: 2px; background: var(--hair); }
    .track .band { background: var(--hair-strong); border-radius: 0; }
    .track .band.alt { background: var(--ink-faint); }
    .track .band.added { background: var(--accent); }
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
    .render-mark { position: absolute; top: 12px; width: 7px; height: 20px; border: 2px solid var(--accent); box-sizing: border-box; cursor: ew-resize; touch-action: none; z-index: 2; outline: none; }
    .render-mark.start { border-right: none; }
    .render-mark.end { border-left: none; transform: translateX(-100%); }
    .render-mark:focus-visible { border-color: var(--accent-ink); }
    .render .number { width: 7ch; }
    .marker-cells { display: flex; gap: 8px; }
    .sh-grid.markers { display: flex; }
    .markers .sh-cell { min-width: 34px; }
    .markers ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; stroke-linecap: round; stroke-linejoin: round; }
    .render-progress { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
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
    .s-row { position: relative; display: flex; }
    .playhead .marker { all: unset; position: absolute; bottom: calc(100% + 30px); left: 0; transform: translateX(-50%); font-size: 12px; line-height: 1; color: var(--ink-dim); cursor: pointer; opacity: 0.35; }
    .playhead .marker:hover { opacity: 1; }
    .remove-snapshot { all: unset; position: absolute; left: calc(100% + 3px); top: 50%; transform: translateY(-50%); font-size: 12px; line-height: 1; color: var(--ink-dim); cursor: pointer; pointer-events: auto; opacity: 0.35; }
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
    .playhead .marker[aria-disabled="true"] { opacity: 0.15; cursor: default; }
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
    .point .title { display: flex; justify-content: space-between; }
    .point .values { display: grid; gap: 8px; }
    @media (max-width: 1023px) {
      .point { padding: 12px 14px; }
      .point .values { grid-template-columns: 1fr 1fr; gap: 6px 12px; }
      .point .setting { display: grid; justify-content: start; justify-items: start; gap: 2px; }
      .point sh-climate-diagram { max-width: 420px; }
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
  private readonly watch = inject(WatchState);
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
  private readonly between = computed(() => this.viewedSnapshot() === null && this.age() !== 0 && this.liveAt() !== Math.round(this.age()));
  protected readonly underlay = computed(() => {
    const [own, tectonics] = [this.basemap(), this.layer() === "tectonics"];
    if (own && !(tectonics && this.between()) && this.lenses().some((l) => l.name === own)) return own;
    if (tectonics) return null;
    return this.body()?.layers.some((l) => l.name === UNDERLAY) ? UNDERLAY : null;
  });
  private shownUnderlay: string | null | undefined;
  protected readonly hoveredStep = signal<string | null>(null);
  protected readonly id = formatSnapshotId;
  protected readonly shown = computed<ReadonlySet<string>>(() => new Set(this.chosen()[this.layer()]?.shown ?? []));
  protected readonly cursor = signal<[number, number] | null>(null);
  protected readonly frames = signal<Frames>({ phase: "", times: [], preview: false, phases: [], start: 0 });
  protected readonly slots = computed(() =>
    this.frames()
      .phases.flatMap((p) => p.times.map((time) => ({ phase: p.phase, time, age: time + p.offset })))
      .sort((a, b) => b.age - a.age),
  );
  protected readonly age = signal(0);
  private readonly exact = signal(true);
  protected readonly shownFrame = computed((): { phase: string; time: number } | undefined => {
    const [age, slots] = [this.age(), this.slots()];
    const holding = this.frames().phases.find((p) => p.times.length && p.offset <= age && age - p.offset <= Math.max(...p.times));
    if (this.exact() && holding) return { phase: holding.phase, time: age - holding.offset };
    if (!slots.length) return undefined;
    const nearest = slots.reduce((best, slot) => (Math.abs(slot.age - age) < Math.abs(best.age - age) ? slot : best));
    return { phase: nearest.phase, time: nearest.time };
  });
  protected readonly picked = linkedSignal<string, [number, number] | null>({ source: () => this.bodyParam(), computation: () => null });
  protected readonly point = signal<PointValues | null>(null);
  protected readonly pointRows = computed(() => {
    const p = this.point();
    if (!p) return [];
    const whole = (value: number) => grouped(String(Math.round(value)));
    const sum = (values: number[]) => values.reduce((a, b) => a + b);
    const rows: { label: string; value: string; help?: string }[] = [];
    if (p.height_m !== null) rows.push({ label: "Height", value: `${whole(p.height_m)} m` });
    if (p.climate?.koppen) rows.push({ label: "Climate", value: p.climate.koppen.name, help: p.climate.koppen.description });
    if (p.climate) rows.push({ label: "Temperature", value: `${(sum(p.climate.temperature_c) / 12).toFixed(1)} °C` }, { label: "Rain", value: `${whole(sum(p.climate.precipitation_mm))} mm a year` });
    if (p.plate) rows.push({ label: "Plate", value: p.plate.name ?? String(p.plate.id) });
    if (p.crust && p.crust.thickness_km !== null) rows.push({ label: "Crust", value: `continental · ${whole(p.crust.thickness_km)} km` });
    else if (p.crust && p.crust.age_myr !== null) rows.push({ label: "Crust", value: `oceanic · ${whole(p.crust.age_myr)} Myr` });
    if (p.river) rows.push({ label: "River", value: `${whole(p.river.discharge)} m³/s · ${whole(p.river.km)} km` });
    if (p.city) rows.push({ label: "City", value: `${cityName(p.city)} · ${whole(p.city.km)} km` });
    return rows;
  });
  protected readonly climateWithoutMonths = computed(() => !!this.body()?.layers.some((l) => l.name === "koppen" && !l.preview) && !this.point()?.climate);
  private readonly ringed = computed(() => (this.between() || (this.point() && !this.pointRows().length) ? null : this.picked()));
  protected readonly results = computed(() => {
    if (this.viewedSnapshot() === null) return [];
    const of = (step: string) => ([this.layer(), ...this.mergedSteps()].includes(step) ? this.states().find((s) => s.step === step)?.results : null);
    const [climate, networks, erosion] = [of("climate"), of("networks"), of("erosion")];
    const volume = (km3: number | boolean) => `${grouped(String(Math.round(Number(km3))))} km³`;
    return [
      ...(climate && "change_k" in climate ? [{ label: "Remaining", value: `${Number(climate["change_k"]).toFixed(3)} K`, warn: !climate["converged"] }] : []),
      ...(networks ? [{ label: "Unplaced cities", value: String(networks["unplaced"]), warn: Number(networks["unplaced"]) > 0 }] : []),
      ...(erosion ? [{ label: "Eroded", value: volume(erosion["eroded_km3"]), warn: false }, { label: "Deposited", value: volume(erosion["deposited_km3"]), warn: false }] : []),
    ];
  });
  private viewedBefore: string | null = null;
  private framesHeld = false;
  private grabbed: { pointer: number; track: DOMRect } | null = null;
  private zoomingOut = 0;
  private readonly heldSpan = signal<number | null>(null);
  protected readonly extendDraft = signal<number | null>(null);
  protected readonly shortening = signal<{ by: number; ids: string } | null>(null);
  protected readonly removing = signal<{ snapshot: string; where: "timeline" | "card" } | null>(null);
  protected readonly presentYears = computed(() => this.frames().start + (this.frames().phases.at(-1)?.duration ?? 0) * 1e6);
  protected readonly momentId = computed(() => this.snapshotId(this.yearsAt(this.age())));
  protected readonly phaseBands = computed(() => {
    const span = this.timelineSpan();
    let at = 0;
    const bands = this.frames()
      .phases.filter((p) => p.duration !== null)
      .map((p, k) => ({ phase: p.phase, alt: k % 2 === 1, added: false, start: (100 * at) / span, end: (100 * (at += p.duration!)) / span }));
    const added = this.extendDraft() ?? 0;
    return added > 0 ? [...bands, { phase: "added", alt: false, added: true, start: (100 * at) / span, end: (100 * (at + added)) / span }] : bands;
  });
  protected readonly snapshotPoints = computed(() =>
    (this.snapshots()?.snapshots ?? [])
      .map((s) => ({ snapshot: s.snapshot, age: (this.presentYears() - s.years) / 1e6, steps: s.steps, present: s.present }))
      .filter((s) => s.age >= 0 && s.age <= this.appliedSpan())
      .map((s) => ({ ...s, at: (100 * (this.appliedSpan() - s.age)) / this.timelineSpan() })),
  );
  protected readonly listedSnapshots = computed(() =>
    [...(this.snapshots()?.snapshots ?? [])]
      .sort((a, b) => b.years - a.years)
      .map((s) => ({ ...s, ma: Math.round((this.presentYears() - s.years) / 1e6) })),
  );
  protected readonly applyBlocked = computed(() => this.busy() || !this.pending());
  protected readonly regenerateBlocked = computed(() => this.busy() || this.wellsDirty() || this.laterSnapshots() || this.confirming());
  protected readonly appliedSpan = computed(() => this.frames().phases.reduce((sum, p) => sum + (p.duration ?? 0), 0));
  protected readonly timelineSpan = computed(() => Math.max(this.heldSpan() ?? 0, this.appliedSpan() + Math.max(0, this.extendDraft() ?? 0)) || 1);
  protected readonly endAt = computed(() => (100 * (this.appliedSpan() + (this.extendDraft() ?? 0))) / this.timelineSpan());
  protected readonly playheadAt = computed(() => (100 * (this.appliedSpan() - this.age())) / this.timelineSpan());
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
  protected readonly pending = computed(() => (this.frames().phases.at(-1)?.duration ?? null) === null || this.stateOf("tectonics")?.state === "stale");
  protected readonly laterSnapshots = computed(() => this.frames().phases.length > 1);
  protected snapshotId(years: number): string {
    return `${this.body()?.id}-${Math.round(years)}`;
  }
  private yearsAt(age: number): number {
    return Math.round(this.presentYears() - age * 1e6);
  }
  protected readonly canStartSnapshot = computed(() => !this.frames().preview && this.frames().times.length > 0);
  protected readonly canMovePresent = computed(() => this.canStartSnapshot() && this.frames().phase !== TEMP && !this.busy());
  protected readonly snapshotRefusal = computed(() => {
    if (this.busy()) return "A build is running";
    if (!this.canStartSnapshot()) return "Reconstruct Tectonics first";
    const id = this.momentId();
    return this.snapshots()?.snapshots.some((s) => s.snapshot === id) ? `${this.id(id)} is a snapshot already` : null;
  });
  protected readonly snapshotTip = computed(() => this.snapshotRefusal() ?? `Snapshot ${this.id(this.momentId())}`);
  private readonly framesVersion = signal(0);
  protected readonly previewing = signal<{ body: string; step: string; error: string | null; running: boolean } | null>(null);
  private previewTimer = 0;
  private previewedKey = "";
  private livePreviewedKey = "";
  private readonly time = inject(TimeState);
  private readonly world = inject(WorldState);
  private framesOf = "";
  protected readonly starId = computed(() => {
    const body = this.body();
    return (body && starOf(this.world.entities(), this.world.byId().get(body.id))?.id) || null;
  });
  protected readonly playing = signal(false);
  protected readonly wells = signal<Well[]>([]);
  protected readonly wellsDirty = signal(false);
  protected readonly showWells = signal(true);
  protected readonly confirming = signal(false);
  protected readonly repainting = signal<string | null>(null);
  private player?: ReturnType<typeof setInterval>;
  private lastJob: "plates" | "moment" | "other" = "other";
  protected readonly PLACEHOLDER_PATTERNS = PLACEHOLDER_PATTERNS;
  protected readonly HAMMER = inject(DomSanitizer).bypassSecurityTrustHtml(MODE_GLYPH.build);
  protected readonly REMOVE_SNAPSHOT_HINT = (snapshot: string) =>
    `Removes ${formatSnapshotId(snapshot)} and every layer built for it; Settings decides whether they are deleted or kept as .removed.`;
  protected readonly LENS_HELP = LENS_HELP;
  protected readonly LENS_ICONS = Object.fromEntries(Object.entries(LENS_ICONS).map(([name, svg]) => [name, inject(DomSanitizer).bypassSecurityTrustHtml(svg)])) as Record<string, SafeHtml>;
  protected readonly TIMELINE_ICONS = Object.fromEntries(Object.entries(TIMELINE_ICONS).map(([name, svg]) => [name, inject(DomSanitizer).bypassSecurityTrustHtml(svg)])) as Record<keyof typeof TIMELINE_ICONS, SafeHtml>;
  protected readonly WELL_ICONS = Object.fromEntries(Object.entries(WELL_ICONS).map(([name, svg]) => [name, inject(DomSanitizer).bypassSecurityTrustHtml(svg)])) as Record<keyof typeof WELL_ICONS, SafeHtml>;
  protected readonly APPLY_HELP =
    "Computes the plate motion up to the present again, after the plates or Tectonics' settings changed.";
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
  protected readonly live = linkedSignal(() => this.body()?.view.live ?? false);
  protected readonly liveAt = signal<number | null>(null);
  protected readonly RENDER_HELP =
    "Renders a preview of the shown layer at whole Myr between the markers, the whole timeline without them, with every step it needs. Rendered frames show at the playhead, and ▶ plays them.";
  protected readonly renderStart = linkedSignal(() => this.body()?.view.render?.start ?? null);
  protected readonly renderEnd = linkedSignal(() => this.body()?.view.render?.end ?? null);
  private readonly renderFrames = linkedSignal(() => this.body()?.view.render?.frames ?? null);
  protected readonly markersSet = computed(() => this.renderStart() !== null || this.renderEnd() !== null);
  protected readonly renderRange = computed(() => {
    const [a, b] = [this.renderStart() ?? this.appliedSpan(), this.renderEnd() ?? 0];
    return { from: Math.max(a, b), to: Math.min(a, b) };
  });
  protected readonly frameCount = computed(() => {
    const { from, to } = this.renderRange();
    return clamp(this.renderFrames() ?? Math.round((from - to) / DEFAULT_MYR_PER_FRAME), 1, from - to + 1);
  });
  protected readonly renderShown = computed(() => this.previewable() && this.appliedSpan() > 0);
  protected readonly renderMarkers = computed(() => {
    const at = (age: number) => (100 * (this.appliedSpan() - age)) / this.timelineSpan();
    return [
      { which: "start" as const, age: this.renderStart() },
      { which: "end" as const, age: this.renderEnd() },
    ].flatMap((marker) => (marker.age === null ? [] : [{ ...marker, age: marker.age, at: at(marker.age) }]));
  });
  protected readonly rendering = signal<Render | null>(null);
  protected readonly renderError = signal<string | null>(null);
  protected readonly rendered = signal<number[]>([]);
  protected readonly renderedBetween = computed(() => {
    const { from, to } = this.renderRange();
    return this.rendered().filter((at) => at <= from && at >= to).sort((a, b) => b - a);
  });
  protected readonly previewResolution = signal<number | null>(null);
  protected readonly layer = computed(() => {
    const id = stackIdOf(this.layerParam());
    return STACK.some((s) => s.id === id) ? id : "tectonics";
  });
  protected readonly current = computed<StackLayer>(() => STACK.find((s) => s.id === this.layer())!);
  protected readonly lenses = computed(() => lensesOf(this.current(), this.body()?.layers ?? []));
  protected readonly viewedSnapshot = computed(() => {
    if (!this.slots().length) return this.snapshots()?.latest ?? null;
    const years = this.yearsAt(this.age());
    return this.snapshots()?.snapshots.find((s) => s.years === years)?.snapshot ?? null;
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
  protected readonly states = signal<StepState[]>([]);
  protected readonly layerState = computed(() => this.stateOf(this.layer()));
  protected readonly planeImages = signal<Record<string, string>>({});
  private readonly thumbnails = new Map<string, Promise<string>>();

  private loadPlaneImages(project: ProjectInfo, body: BodyInfo): void {
    for (const stack of STACK) {
      const rasters = lensesOf(stack, body.layers).filter((l) => l.kind === "raster" && !NOT_ON_PLANES.includes(l.name));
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
    const found = this.snapshots()?.snapshots.find((s) => s.snapshot === snapshot);
    if (found) this.goAge(Math.round((this.presentYears() - found.years) / 1e6), true);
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
    const entries = section ? Object.entries(section).filter(([key]) => !(layer === "tectonics" && key === "duration") && !(layer === "texture" && key === "vegetation")) : [];
    const merged = this.mergedSteps().map((step) => ({ title: step, section: step, entries: Object.entries(this.settings()?.[step] ?? {}) }));
    return [
      { title: "technical", section: layer, entries: entries.filter(([key]) => TECHNICAL.includes(key)) },
      { title: "algorithmic", section: layer, entries: entries.filter(([key]) => !TECHNICAL.includes(key)) },
      ...merged,
    ].filter((card) => card.entries.length);
  });
  protected readonly turning = linkedSignal<string, Light | null>({ source: () => `${this.body()?.id}/${this.layer()}`, computation: () => null });
  protected readonly light = computed((): Light | null => {
    const texture = this.settings()?.["texture"];
    return this.turning() ?? (texture ? { azimuth: Number(texture["azimuth"]), shading: Number(texture["shading"]) } : null);
  });
  protected readonly NEUTRAL_VEGETATION = NEUTRAL_VEGETATION;
  protected readonly vegetation = computed(() => {
    const [layer, body] = [this.layer(), this.body()];
    if (layer !== "texture" || !body) return null;
    const biosphere = this.world.entities().find((e) => e.type === "Biosphere" && e["parent_moon_or_planet"] === body.id);
    const colour = biosphere?.["plant_color"];
    return { chosen: Number(this.settings()?.["texture"]?.["vegetation"] ?? 0) === 1, plant: Array.isArray(colour) ? String(colour[1]) : null };
  });
  protected readonly mergedSteps = computed(() => Object.keys(MERGED_INTO).filter((step) => MERGED_INTO[step] === this.layer()));
  protected readonly areas = signal<[number, string][]>([]);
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
      `A snapshot is the planet at one moment, named by its star's age in years; the layers are built for snapshots. + above the playhead makes one at its moment, × beside an S or in this card removes one; the present is always a snapshot. Drag the 0 Ma end right to extend the timeline, left to shorten it.`,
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
    if (this.showsPreview()) return this.viewedSnapshot() === null && this.liveAt() !== null ? "between snapshots · preview" : "preview · coarse";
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
      .flatMap((l): Kind[] => KINDS[l.name] ?? [{ name: l.name, colour: `var(${COLOUR_TOKEN[GENERATED_COLOUR[l.name]]})` }]),
  );
  protected readonly lineOf = (kind: Kind) => `${Math.max(1, kind.mm! * PX_PER_MM)}px ${kind.dashed ? "dashed" : "solid"} ${kind.colour}`;
  private readonly mapRamps = resource({ loader: readMapRamps });
  protected readonly ramp = computed(() => {
    const own = this.lenses().find((l) => l.name === this.underlay());
    const found = own && this.mapRamps.hasValue() ? this.mapRamps.value()[own.name] : undefined;
    if (!own || !found) return null;
    const last = found.stops.length - 1;
    const every = last > RAMP_NUMBERS ? Math.ceil(last / RAMP_NUMBERS) : 1;
    const at = (i: number) => (100 * i) / last;
    return {
      name: LENS_HELP[own.name].split(" · ")[0],
      unit: found.unit,
      gradient: `linear-gradient(to right, ${found.stops.map(([, colour], i) => `${colour} ${at(i)}%`).join(", ")})`,
      ticks: found.stops.map(([value], i) => ({ value, at: at(i) })).filter(({ at: x }, i) => every === 1 || i === 0 || i === last || (i % every === 0 && x > 25 && x < 80)),
    };
  });
  protected readonly koppen = signal<KoppenClass[]>([]);
  protected readonly allZones = signal(false);
  protected readonly LONG_DAY = LONG_DAY;
  protected readonly longDay = computed(() => this.layer() === "climate" && this.layerState()?.state !== "blocked" && hasLongDay(this.world.byId().get(this.body()?.id ?? "")));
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
      const [star, span, present, slots] = [this.starId(), this.appliedSpan(), this.presentYears(), this.slots().length];
      if (!star || !slots) return;
      const age = clamp(Math.round((present - toYears(this.time.momentOf(star))) / 1e6), 0, span);
      if (age !== untracked(this.age)) untracked(() => (this.age.set(age), this.exact.set(true)));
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
        picked: (at) => this.picked.set(at),
      });
      const theme = new MutationObserver(() => this.editor?.themeChanged());
      theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
      this.sheets.mapArea.set(() => this.editor?.area() ?? null);
      destroyRef.onDestroy(() => {
        theme.disconnect();
        this.sheets.mapArea.set(null);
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
    let mapEtag: string | undefined;
    effect(() => {
      const [id, etag] = [this.body()?.id, this.body() && this.watch.fingerprint()?.bodies[this.body()!.id]?.map];
      if (!id || !etag) return;
      const known = mapEtag;
      mapEtag = `${id}:${etag}`;
      if (known && known.startsWith(`${id}:`) && known !== mapEtag && !untracked(this.jobs.running)) untracked(() => this.load());
    });
    effect(() => {
      const [project, body, layer, built, running] = [this.project(), this.body(), this.layer(), this.built(), this.jobs.running()];
      const known = layer === "tectonics" ? this.frames().phase !== "" : this.snapshots() !== null;
      const onLatest = layer === "tectonics" || this.viewedSnapshot() === this.snapshots()?.latest;
      if (!project || !body || running || built || !known || !onLatest || !PREVIEWED.includes(layer)) return;
      const key = `${project.name}/${body.id}/${layer}`;
      if (key === this.previewedKey) return;
      this.previewedKey = key;
      untracked(() => this.requestPreview(body.id, layer));
    });
    effect(() => {
      const [live, viewed, exact, playing, age] = [this.live(), this.viewedSnapshot(), this.exact(), this.playing(), this.age()];
      const rendered = this.rendered().includes(Math.round(age));
      if (viewed !== null || age < 1 || !(live || rendered)) this.liveAt.set(null);
      else if (rendered || (exact && !playing)) this.liveAt.set(Math.round(age));
    });
    effect(() => {
      const [project, body, layer, at, running] = [this.project(), this.body(), this.layer(), this.liveAt(), this.jobs.running()];
      if (!project || !body || running || at === null || layer === "tectonics" || !PREVIEWED.includes(layer)) return;
      if (!untracked(this.live) || untracked(this.rendered).includes(at)) return;
      const key = `${project.name}/${body.id}/${layer}@${at}`;
      if (key === this.livePreviewedKey) return;
      this.livePreviewedKey = key;
      untracked(() => this.requestPreview(body.id, layer, at));
    });
    effect(() => {
      const [project, body, layer] = [this.project()?.name, this.body()?.id, this.layer()];
      if (!project || !body) return;
      untracked(() => this.loadRendered());
    });
    afterNextRender(() => {
      this.run(fetchSettings().then((config) => this.previewResolution.set(config["preview_resolution"])));
      this.run(readRender().then((render) => (render?.state === "running" ? this.followRender(render) : undefined)));
    });
    effect(() => {
      const body = this.body();
      const project = this.project();
      if (body && project && body.id !== this.bodyParam()) this.router.navigate(["/phi", body.id, this.layer()], { replaceUrl: true });
      if (body && project) untracked(() => this.loadBody(project.name, body.id));
    });
    effect(() => {
      const [project, body, snapshot, shown, running, at] = [this.project(), this.body(), this.viewedSnapshot(), this.zonesShown(), this.jobs.running(), this.liveAt()];
      if (!project || !body || !shown || running) return;
      readKoppen(project.name, body.id, snapshot, at)
        .then((classes) => this.koppen.set(classes))
        .catch((error: Error) => this.notes.fail(error.message));
    });
    effect(() => {
      const running = this.jobs.running();
      if (this.jobs.movesPlates()) this.framesHeld = true;
      if (this.wasRunning && !running) untracked(() => this.afterJob());
      this.wasRunning = running;
    });
    effect(() => {
      const [ready, project, body] = [this.ready(), this.project(), this.body()];
      this.layer();
      if (ready && project && body) untracked(() => this.loadTectonics(project.name, body.id));
    });
    effect(() => {
      if (this.ready() && this.layer() !== "tectonics") untracked(() => this.leaveTectonics());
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
      const [ready, ringed] = [this.ready(), this.ringed()];
      if (ready) untracked(() => this.editor?.setPoint(ringed));
    });
    effect((onCleanup) => {
      const [project, body, picked, snapshot, at, between, locked] = [this.project(), this.body(), this.picked(), this.viewedSnapshot(), this.liveAt(), this.between(), this.jobs.locked()];
      if (!picked || between) return this.point.set(null);
      if (!project || !body || locked) return;
      let current = true;
      onCleanup(() => (current = false));
      readPoint(project.name, body.id, picked, snapshot, at)
        .then((values) => current && this.point.set(values))
        .catch((error: Error) => current && this.notes.fail(error.message));
    });
    effect(() => {
      const viewed = `${this.viewedSnapshot()}@${this.liveAt()}`;
      if (this.viewedBefore !== null && viewed !== this.viewedBefore) untracked(() => this.load());
      this.viewedBefore = viewed;
    });
    effect(() => {
      const [project, body, frame, tectonic, ready] = [this.project(), this.body(), this.shownFrame(), this.layer() === "tectonics", this.ready()];
      this.merged();
      this.underlay();
      if (!ready || !project || !body) return;
      if (tectonic && this.framesHeld) return;
      untracked(() => this.editor?.setFrame(tectonic && frame ? this.frameOf(project.name, body.id, frame) : null));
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
    return this.layer() === "tectonics" && (this.lastJob === "plates" || this.lastJob === "moment");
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

  protected toggleLive(): void {
    const [project, body] = [this.project(), this.body()];
    if (!project || !body) return;
    this.live.set(!this.live());
    this.run(writeView(project.name, body.id, { live: this.live() }));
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
      this.exact.set(true);
      return;
    }
    this.playing.set(true);
    this.player = setInterval(() => {
      const frames = this.renderedBetween();
      if (frames.length) {
        this.goAge(frames.find((at) => at < this.age()) ?? frames[0], false);
        return;
      }
      const slots = this.slots();
      const next = slots.find((slot) => slot.age < this.age()) ?? slots[0];
      if (next) this.goAge(next.age, false);
    }, 400);
  }

  protected playheadGrabbed = false;

  protected scrubAt(event: PointerEvent): void {
    const track = (event.currentTarget as HTMLElement).closest(".track")!.getBoundingClientRect();
    this.goAge(this.ageAt((event.clientX - track.left) / track.width), true);
  }

  protected grabPlayhead(event: PointerEvent): void {
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    this.playheadGrabbed = true;
    clearInterval(this.player);
    this.playing.set(false);
  }

  protected movePlayhead(event: PointerEvent): void {
    if (!this.playheadGrabbed) return;
    const track = (event.currentTarget as HTMLElement).closest(".track")!.getBoundingClientRect();
    this.goAge(this.ageAt((event.clientX - track.left) / track.width), false);
  }

  protected releasePlayhead(): void {
    this.playheadGrabbed = false;
    this.exact.set(true);
  }

  protected stepPlayhead(event: KeyboardEvent): void {
    const step = event.key === "ArrowRight" ? -1 : event.key === "ArrowLeft" ? 1 : 0;
    if (!step || !this.slots().length || event.target instanceof HTMLInputElement) return;
    event.preventDefault();
    this.goAge(clamp(this.age() + step, 0, this.appliedSpan()), true);
  }

  private goAge(age: number, exact: boolean): void {
    const star = this.starId();
    this.age.set(age);
    this.exact.set(exact);
    if (star) this.time.setMoment(star, fromYears(this.yearsAt(age)));
  }

  private ageAt(fraction: number): number {
    return clamp(Math.round(this.appliedSpan() - fraction * this.timelineSpan()), 0, this.appliedSpan());
  }

  protected setMarker(which: "start" | "end"): void {
    (which === "start" ? this.renderStart : this.renderEnd).set(Math.round(this.age()));
    this.saveMarkers();
  }

  protected clearMarkers(): void {
    this.renderStart.set(null);
    this.renderEnd.set(null);
    this.saveMarkers();
  }

  protected setFrames(target: EventTarget | null): void {
    const value = Number((target as HTMLInputElement).value);
    if (!Number.isInteger(value) || value < 1) return this.notes.fail("Frames takes a whole number, 1 or more");
    this.renderFrames.set(value);
    this.saveMarkers();
  }

  protected setResolution(target: EventTarget | null): void {
    const value = parseNumber((target as HTMLInputElement).value);
    this.run(saveSettings({ preview_resolution: value }).then((config) => this.previewResolution.set(config["preview_resolution"])));
  }

  private markerGrab: DOMRect | null = null;

  protected grabMarker(event: PointerEvent): void {
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    event.stopPropagation();
    this.markerGrab = (event.currentTarget as HTMLElement).closest(".track")!.getBoundingClientRect();
  }

  protected moveMarker(event: PointerEvent, which: "start" | "end"): void {
    if (!this.markerGrab) return;
    const age = this.ageAt((event.clientX - this.markerGrab.left) / this.markerGrab.width);
    (which === "start" ? this.renderStart : this.renderEnd).set(age);
  }

  protected dropMarker(): void {
    if (!this.markerGrab) return;
    this.markerGrab = null;
    this.saveMarkers();
  }

  private saveMarkers(): void {
    const [project, body] = [this.project(), this.body()];
    if (!project || !body) return;
    this.run(writeView(project.name, body.id, { render: { start: this.renderStart(), end: this.renderEnd(), frames: this.renderFrames() } }));
  }

  protected render(): void {
    const body = this.body();
    if (!body) return;
    const { from, to } = this.renderRange();
    this.renderError.set(null);
    this.run(startRender(body.id, this.layer(), from, to, this.frameCount()).then((started) => this.followRender(started)));
  }

  protected cancelRender(): void {
    this.run(stopRender());
  }

  private async followRender(started: Render): Promise<void> {
    const name = `Render of ${started.step} for ${started.body}, ${started.start} to ${started.end} Ma`;
    this.notes.build("INFO", name);
    this.rendering.set(started);
    for (;;) {
      await new Promise((resolve) => setTimeout(resolve, 1000));
      const latest = await readRender();
      if (latest?.started !== started.started) break;
      this.rendering.set(latest);
      if (latest.done) this.loadRendered();
      if (latest.state === "running") continue;
      if (latest.state === "failed") {
        this.renderError.set(latest.error ?? "see the server log");
        this.notes.fail(`${name} failed: ${latest.error ?? "see the server log"}`);
      } else this.notes.build("INFO", `${name} ${latest.state === "replaced" ? "cancelled" : "done"}`);
      break;
    }
    this.rendering.set(null);
    this.loadRendered();
  }

  private loadRendered(): void {
    const body = this.body();
    if (!body || !PREVIEWED.includes(this.layer())) return this.rendered.set([]);
    readRendered(body.id, this.layer())
      .then((ats) => this.rendered.set(ats))
      .catch((error: Error) => this.notes.fail(error.message));
  }

  protected addSnapshot(): void {
    this.lastJob = "moment";
    this.jobs.start(null, null, false, false, null, this.body()!.id, false, null, null, { snapshot_at: Math.round(this.age()) });
  }


  protected readonly erosionDraft = signal<number | null>(null);
  protected readonly erosionBand = computed(() => {
    if (this.layer() !== "terrain" || !this.appliedSpan()) return null;
    const duration = this.erosionDraft() ?? this.settings()?.["erosion"]?.["duration"] ?? 0;
    const end = (100 * this.appliedSpan()) / this.timelineSpan();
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

  protected grabEnd(event: PointerEvent): void {
    if (!this.canMovePresent()) return;
    const track = (event.currentTarget as HTMLElement).closest(".track")!.getBoundingClientRect();
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    this.grabbed = { pointer: event.clientX, track };
    this.removing.set(null);
    this.shortening.set(null);
    this.heldSpan.set(this.timelineSpan());
  }

  protected moveEnd(event: PointerEvent): void {
    const grabbed = this.grabbed;
    if (!grabbed) return;
    grabbed.pointer = event.clientX;
    const past = event.clientX > grabbed.track.right;
    if (past && !this.zoomingOut) this.zoomingOut = window.setInterval(() => this.zoomOut(), ZOOM_OUT_MS);
    if (!past) this.stopZoomingOut();
    this.dragEnd();
  }

  private zoomOut(): void {
    this.heldSpan.update((span) => (span ?? 0) * ZOOM_OUT_FACTOR);
    this.dragEnd();
  }

  private stopZoomingOut(): void {
    clearInterval(this.zoomingOut);
    this.zoomingOut = 0;
  }

  private dragEnd(): void {
    const grabbed = this.grabbed;
    if (!grabbed) return;
    const step = this.settings()?.["tectonics"]?.["step"] || 1;
    const share = clamp((grabbed.pointer - grabbed.track.left) / grabbed.track.width, 0, 1);
    const latest = this.frames().phases.at(-1)?.duration ?? 0;
    const by = Math.max(step - latest, Math.round((share * (this.heldSpan() ?? 0) - this.appliedSpan()) / step) * step);
    this.extendDraft.set(by || null);
  }

  protected cancelEnd(): void {
    this.stopZoomingOut();
    this.grabbed = null;
    this.heldSpan.set(null);
    this.extendDraft.set(null);
  }

  protected dropEnd(): void {
    const by = this.extendDraft();
    this.stopZoomingOut();
    this.grabbed = null;
    this.heldSpan.set(null);
    if (by === null) return;
    if (by > 0) return this.moveThePresent(by);
    const years = this.presentYears() + by * 1e6;
    const beyond = (this.snapshots()?.snapshots ?? []).filter((s) => s.years > years && !(s.present && !s.steps.length));
    if (!beyond.length) return this.moveThePresent(by);
    this.shortening.set({ by, ids: beyond.map((s) => this.id(s.snapshot)).join(", ") });
  }

  protected shorten(): void {
    const cut = this.shortening();
    this.shortening.set(null);
    if (cut) this.moveThePresent(cut.by);
  }

  protected keepLength(): void {
    this.shortening.set(null);
    this.extendDraft.set(null);
  }

  private moveThePresent(by: number): void {
    this.extendDraft.set(null);
    this.playing.set(false);
    clearInterval(this.player);
    this.lastJob = "moment";
    this.jobs.start(null, null, false, false, null, this.body()!.id, false, null, null, by > 0 ? { extend: by } : { extend: by, remove_snapshots: true });
  }

  protected applySnapshots(): void {
    const body = this.body();
    if (!body) return;
    this.playing.set(false);
    if (!this.built()) return this.requestPreview(body.id, "tectonics");
    const refusal = this.jobs.refusal();
    if (refusal) return this.notes.fail(refusal);
    this.lastJob = "other";
    this.jobs.start(["tectonics"]);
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
    this.jobs.start(null, null, true, false, null, null, false, () => this.jobs.start(["tectonics"]));
  }


  protected dropSnapshot(): void {
    const gone = this.removing();
    this.removing.set(null);
    if (!gone) return;
    this.lastJob = "moment";
    this.jobs.start(null, null, false, false, null, this.body()!.id, false, null, null, { remove_snapshot: gone.snapshot });
  }

  private frameOf(project: string, body: string, frame: { phase: string; time: number }) {
    return {
      plates: frameUrl(project, body, frame.phase, frame.time, "plates", this.framesVersion()),
      continents: frameUrl(project, body, frame.phase, frame.time, "continents", this.framesVersion(), this.merged()),
      merged: this.merged(),
      outlines: this.underlay() !== null,
    };
  }

  private showFrames(frames: Frames): void {
    const [span, body] = [this.appliedSpan(), this.body()?.id ?? ""];
    const same = this.framesOf === body;
    this.framesOf = body;
    this.framesHeld = this.jobs.movesPlates();
    this.frames.set(frames);
    this.framesVersion.set(Date.now());
    if (same && span && this.appliedSpan() !== span) this.goAge(0, true);
    else this.age.set(Math.min(this.age(), this.appliedSpan()));
  }

  private afterJob(): void {
    this.lastJob = "other";
    this.load();
  }

  private loadTectonics(project: string, body: string): void {
    if (this.framesOf !== body) {
      this.removing.set(null);
      this.shortening.set(null);
      this.extendDraft.set(null);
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

  protected lit(key: string, section: string): number | null {
    const turning = this.turning();
    return section === "texture" && turning && key in turning ? turning[key as keyof Light] : null;
  }

  protected saveLight(): void {
    const turned = this.turning();
    if (turned) this.setSettings({ ...turned }, "texture", () => this.turning.update((now) => (now === turned ? null : now)));
  }

  protected setSetting(key: string, value: number, section = this.layer()): void {
    this.setSettings({ [key]: value }, section);
  }

  private setSettings(values: Record<string, number>, section: string, settled = () => {}): void {
    const [project, body] = [this.project(), this.body()];
    if (!project || !body) return;
    this.run(
      changeSettings(project.name, body.id, section, values).finally(settled).then((settings) => {
        this.settings.set(settings);
        const at = this.liveAt();
        if (at !== null && this.layer() !== "tectonics" && this.previewable()) this.requestPreview(body.id, this.layer(), at);
        else if (this.previewable() && !this.built()) this.requestPreview(body.id, this.layer());
      }),
    );
  }

  private requestPreview(body: string, step: string, at: number | null = null): void {
    clearTimeout(this.previewTimer);
    this.previewTimer = window.setTimeout(() => {
      this.previewing.set({ body, step, error: null, running: true });
      this.run(startPreview(body, step, at).then((started) => this.followPreview(started)));
    }, PREVIEW_DEBOUNCE_MS);
  }

  private async followPreview({ body, step, at, started }: Preview): Promise<void> {
    const name = `Preview of ${step} for ${body}${at ? ` at ${at} Ma` : ""}`;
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
    if (event.key === "Escape" && !this.sheets.open()) this.picked.set(null);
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
          if (projects.length) this.project.set(this.betweenSnapshots(await describeProject(projects[0].name, this.viewedSnapshot(), this.liveAt())));
        }),
    );
  }

  private betweenSnapshots(project: ProjectInfo): ProjectInfo {
    if (!this.frames().phase || this.viewedSnapshot() !== null) return project;
    const kept = (layer: LayerInfo) => layer.editable || layer.step === "tectonics" || layer.preview;
    return { ...project, bodies: project.bodies.map((b) => ({ ...b, layers: b.layers.filter(kept) })) };
  }

  private loadBody(project: string, body: string): void {
    this.run(Promise.all([readSnapshots(project, body), readSettings(project, body), readStates(project, body, this.viewedSnapshot())]).then(([snapshots, settings, states]) => {
      this.snapshots.set(snapshots);
      this.settings.set(settings);
      this.states.set(states);
    }));
    this.areas.set([]);
    if (this.body()?.layers.some((l) => l.name === "areas")) {
      this.run(readVector(`${bodyUrl(project, body)}/vector/areas`).then(({ collection }) =>
        this.areas.set(((collection as { features: { id: number; properties: { name?: string } | null }[] }).features ?? []).map((f): [number, string] => [Number(f.id), `${f.id} ${f.properties?.name ?? ""}`.trim()]).sort(([a], [b]) => a - b)),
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
    editor.setPoint(this.ringed());
    this.applyLenses(body, this.shown(), this.underlay());
    if (this.layer() === "tectonics") {
      this.drawWells();
      const frame = this.shownFrame();
      if (frame && !this.framesHeld) editor.setFrame(this.frameOf(project.name, body.id, frame));
    }
  }
}

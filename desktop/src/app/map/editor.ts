import Feature, { type FeatureLike } from "ol/Feature";
import OlMap from "ol/Map";
import View from "ol/View";
import { ScaleLine } from "ol/control";
import { Style } from "ol/style";
import GeoJSON from "ol/format/GeoJSON";
import { Point, type Geometry } from "ol/geom";
import { DragPan, Modify } from "ol/interaction";
import { defaults as defaultInteractions } from "ol/interaction/defaults";
import { Graticule, Image as ImageLayer, Vector as VectorLayer } from "ol/layer";
import { containsCoordinate } from "ol/extent";
import { addProjection, get as getProjection, transform } from "ol/proj";
import Projection from "ol/proj/Projection";
import { register } from "ol/proj/proj4";
import { ImageStatic, Vector as VectorSource, type Image as ImageSource } from "ol/source";
import proj4 from "proj4";
import { bodyUrl, layerUrl, readVector, type BodyInfo, type GeoFeature, type LayerInfo, type ProjectInfo, type Well } from "./api";
import { globeGraticule, globeRaster } from "./globe";
import { oceanSource } from "./ocean";
import { unwrapped } from "./geometry";
import { drawingStyle, frameStyle, pointStyle, generatedStyle, graticuleLabel, graticuleStroke, readTokens, wellStyle, type Tokens } from "./styles";

export const VIEWS = ["equirectangular", "north-polar", "south-polar", "globe"] as const;
export type ViewName = (typeof VIEWS)[number];

export const WHOLE_GLOBE = [-180, -90, 180, 90];

export interface EditorEvents {
  failed(error: Error): void;
  cursor(lonLat: [number, number] | null): void;
  recentred(lonLat: [number, number]): void;
  picked(lonLat: [number, number]): void;
}

const PREVIEW_OPACITY = 0.6;
const OVERLAY_OPACITY = 0.65;

export interface MapArea {
  view: ViewName;
  centre: [number, number];
  extent: number[];
  aspect: number;
}

function codesFor(body: BodyInfo, centre: [number, number] = [0, 0]): Record<ViewName | "geographic" | "raster", string> {
  const base = `shamash:${body.id}`;
  return {
    geographic: `${base}:geographic`,
    raster: `${base}:raster`,
    equirectangular: `${base}:geographic`,
    "north-polar": `${base}:north-polar`,
    "south-polar": `${base}:south-polar`,
    globe: `${base}:globe:${centre[0].toFixed(2)}:${centre[1].toFixed(2)}`,
  };
}

function registerGlobe(body: BodyInfo, centre: [number, number]): void {
  const code = codesFor(body, centre).globe;
  if (getProjection(code)) return;
  const radius = body.radius_m;
  proj4.defs(code, `+proj=ortho +lat_0=${centre[1]} +lon_0=${centre[0]} +x_0=0 +y_0=0 +R=${radius} +units=m +no_defs`);
  addProjection(new Projection({ code, units: "m", extent: [-radius, -radius, radius, radius], worldExtent: WHOLE_GLOBE }));
  register(proj4);
}

function degrees(value: number, positive: string, negative: string): string {
  return `${Math.abs(value)}° ${value > 0 ? positive : value < 0 ? negative : ""}`.trim();
}

function registerBody(body: BodyInfo): void {
  const codes = codesFor(body);
  if (getProjection(codes.geographic)) return;
  const radius = body.radius_m;
  proj4.defs(codes.geographic, `+proj=longlat +R=${radius} +no_defs`);
  addProjection(
    new Projection({
      code: codes.geographic,
      units: "degrees",
      extent: WHOLE_GLOBE,
      worldExtent: WHOLE_GLOBE,
      global: true,
      metersPerUnit: (2 * Math.PI * radius) / 360,
    }),
  );
  proj4.defs(codes.raster, `+proj=longlat +R=${radius} +no_defs`);
  addProjection(new Projection({ code: codes.raster, units: "degrees", extent: WHOLE_GLOBE, worldExtent: WHOLE_GLOBE }));
  for (const [view, pole] of [["north-polar", 90], ["south-polar", -90]] as const) {
    proj4.defs(codes[view], `+proj=stere +lat_0=${pole} +k_0=1 +x_0=0 +y_0=0 +R=${radius} +units=m +no_defs`);
    addProjection(
      new Projection({
        code: codes[view],
        units: "m",
        extent: [-2 * radius, -2 * radius, 2 * radius, 2 * radius],
        worldExtent: pole > 0 ? [-180, 0, 180, 90] : [-180, -90, 180, 0],
      }),
    );
  }
  register(proj4);
}

export class MapEditor {
  private readonly map: OlMap;
  private readonly format = new GeoJSON();
  private readonly etags = new Map<string, string>();
  private readonly drawings = new Map<string, VectorLayer<VectorSource>>();
  private readonly generated = new Map<string, VectorLayer<VectorSource<FeatureLike>, FeatureLike>>();
  private readonly resize: ResizeObserver;
  private keepFitted = true;
  private tokens: Tokens = readTokens();
  private project: ProjectInfo | null = null;
  private body: BodyInfo | null = null;
  private view: ViewName = "equirectangular";
  private globeCentre: [number, number] = [0, 0];
  private turning: { last: number[]; centre: [number, number]; frame: number } | null = null;
  private readonly pointers = new Set<number>();
  private basemap: ImageLayer<ImageSource> | null = null;
  private basemapName: string | null = null;
  private overlay: ImageLayer<ImageSource> | null = null;
  private ocean: ImageLayer<ImageSource> | null = null;
  private oceanShown = false;
  private graticule: Graticule | VectorLayer<VectorSource> | null = null;
  private frame: VectorLayer<VectorSource<FeatureLike>, FeatureLike>[] = [];
  private frameKey = "";
  private point: VectorLayer<VectorSource> | null = null;
  private wells: { layer: VectorLayer<VectorSource>; modify: Modify } | null = null;

  constructor(target: HTMLElement, private readonly events: EditorEvents) {
    this.map = new OlMap({ target, controls: [new ScaleLine({ units: "metric", className: "sh-scale" })], interactions: defaultInteractions({ pinchRotate: false }) });
    this.resize = new ResizeObserver(() => {
      this.map.updateSize();
      if (this.keepFitted) this.fitAll();
    });
    this.resize.observe(target);
    this.map.on("pointerdrag", () => {
      this.keepFitted = false;
    });
    target.addEventListener("wheel", () => (this.keepFitted = false), { passive: true });
    this.map.on("pointermove", (event) => {
      const [lon, lat] = transform(event.coordinate, this.viewCode(), this.geographic());
      this.events.cursor([((((lon + 180) % 360) + 360) % 360) - 180, lat]);
    });
    this.map.on("singleclick", (event) => {
      if (!this.body || !this.onMap(event.coordinate)) return;
      if (this.wells && this.map.hasFeatureAtPixel(event.pixel, { layerFilter: (layer) => layer === this.wells!.layer })) return;
      const [lon, lat] = transform(event.coordinate, this.viewCode(), this.geographic());
      if (Math.abs(lon) <= 180 && Math.abs(lat) <= 90) this.events.picked([lon, lat]);
    });
    target.addEventListener("pointerleave", () => this.events.cursor(null));
    this.map.on("moveend", () => this.reportCentre());
    this.map.on("pointerdrag", (event) => {
      if (this.turning) this.turn(event.pixel);
    });
    target.addEventListener("pointerdown", (event) => this.press(event), true);
    for (const type of ["pointerup", "pointercancel"]) target.addEventListener(type, (event) => this.release(event as PointerEvent));
  }

  private press(event: PointerEvent): void {
    this.pointers.add(event.pointerId);
    if (this.pointers.size > 1) this.endTurn();
    else this.startTurn(event);
  }

  private release(event: PointerEvent): void {
    this.pointers.delete(event.pointerId);
    this.endTurn();
  }

  private startTurn(event: PointerEvent): void {
    if (this.view !== "globe" || !this.body) return;
    const rect = (event.currentTarget as HTMLElement).getBoundingClientRect();
    this.turning = { last: [event.clientX - rect.left, event.clientY - rect.top], centre: this.globeCentre, frame: 0 };
    this.map.getInteractions().forEach((i) => i instanceof DragPan && i.setActive(false));
  }

  private turn(pixel: number[]): void {
    const turning = this.turning!;
    const degreesPerPixel = ((this.map.getView().getResolution() ?? 1) / this.body!.radius_m) * (180 / Math.PI);
    const [lon, lat] = turning.centre;
    turning.centre = [((((lon - (pixel[0] - turning.last[0]) * degreesPerPixel + 180) % 360) + 360) % 360) - 180, Math.max(-89, Math.min(89, lat + (pixel[1] - turning.last[1]) * degreesPerPixel))];
    turning.last = pixel;
    if (turning.frame) return;
    turning.frame = requestAnimationFrame(() => {
      turning.frame = 0;
      for (const layer of [...this.drawings.values(), ...this.generated.values()]) layer.setVisible(false);
      this.point?.setVisible(false);
      this.basemap?.getSource()?.changed();
      this.addGraticule(turning.centre);
    });
  }

  private endTurn(): void {
    const turning = this.turning;
    this.turning = null;
    this.map.getInteractions().forEach((i) => i instanceof DragPan && i.setActive(true));
    if (!turning) return;
    cancelAnimationFrame(turning.frame);
    const [lon, lat] = turning.centre;
    if (lon !== this.globeCentre[0] || lat !== this.globeCentre[1]) this.events.recentred([Number(lon.toFixed(2)), Number(lat.toFixed(2))]);
  }

  composite(scale: number): HTMLCanvasElement | null {
    const size = this.map.getSize();
    if (!size) return null;
    this.map.renderSync();
    const out = document.createElement("canvas");
    out.width = Math.round(size[0] * scale);
    out.height = Math.round(size[1] * scale);
    const context = out.getContext("2d")!;
    context.imageSmoothingQuality = "high";
    for (const canvas of Array.from(this.map.getTargetElement()?.querySelectorAll<HTMLCanvasElement>(".ol-layer canvas, canvas.ol-layer") ?? [])) {
      if (!canvas.width) continue;
      const opacity = (canvas.parentElement as HTMLElement).style.opacity || canvas.style.opacity;
      context.globalAlpha = opacity === "" ? 1 : Number(opacity);
      const matrix = /^matrix\(([^(]*)\)$/.exec(canvas.style.transform)?.[1].split(",").map(Number) ?? [1, 0, 0, 1, 0, 0];
      context.setTransform(...(matrix.map((value) => value * scale) as [number, number, number, number, number, number]));
      context.drawImage(canvas, 0, 0);
    }
    context.setTransform(1, 0, 0, 1, 0, 0);
    context.globalAlpha = 1;
    return out;
  }

  show(project: ProjectInfo, body: BodyInfo, view: ViewName, centre: [number, number] = [0, 0]): void {
    const turnedResolution = this.view === "globe" && view === "globe" && this.body?.id === body.id && !this.keepFitted ? this.map.getView().getResolution() : undefined;
    registerBody(body);
    this.project = project;
    this.body = body;
    this.view = view;
    this.globeCentre = centre;
    if (view === "globe") registerGlobe(body, centre);
    this.map.getLayers().clear();
    this.drawings.clear();
    this.generated.clear();
    this.frame = [];
    this.frameKey = "";
    this.basemap = null;
    const code = this.viewCode();
    const extent = getProjection(code)!.getExtent();
    this.map.setView(new View({ projection: code, extent, showFullExtent: true, constrainOnlyCenter: view === "globe", center: view === "globe" ? [0, 0] : undefined }));
    this.keepFitted = turnedResolution === undefined;
    this.map.updateSize();
    this.fitAll();
    if (turnedResolution !== undefined) this.map.getView().setResolution(turnedResolution);
    this.addGraticule();
    this.addOcean();
    for (const layer of body.layers.filter((l) => l.editable)) {
      this.etags.set(layer.file, layer.etag ?? '"none"');
      this.drawings.set(layer.name, this.drawingLayer(layer));
    }
  }

  setBasemap(name: string | null, opacity?: number): void {
    if (this.basemap) this.map.removeLayer(this.basemap);
    this.basemap = null;
    this.basemapName = name;
    if (!name || !this.project || !this.body) return;
    this.basemap = this.rasterLayer(name, 0, opacity ?? (this.isPreview(name) ? PREVIEW_OPACITY : 1));
    this.map.addLayer(this.basemap);
  }

  setOverlay(name: string | null): void {
    if (this.overlay) this.map.removeLayer(this.overlay);
    this.overlay = name && this.project && this.body ? this.rasterLayer(name, 1, OVERLAY_OPACITY) : null;
    if (this.overlay) this.map.addLayer(this.overlay);
  }

  frameTo(extent: number[]): void {
    this.keepFitted = false;
    this.map.getView().fit(extent, { padding: [0, 0, 0, 0] });
  }

  area(): MapArea | null {
    const size = this.map.getSize();
    return size ? { view: this.view, centre: this.globeCentre, extent: this.map.getView().calculateExtent(size), aspect: size[0] / size[1] } : null;
  }

  settled(): Promise<void> {
    return new Promise((resolve) => {
      this.map.once("rendercomplete", () => resolve());
      this.map.render();
    });
  }

  private rasterLayer(name: string, zIndex: number, opacity: number): ImageLayer<ImageSource> {
    const [url, body] = [this.layerUrl("raster", name), this.body!];
    const failed = () => this.events.failed(new Error(`the picture of ${name} could not be loaded`));
    if (this.view === "globe") {
      return new ImageLayer({ source: globeRaster(url, body.radius_m, () => this.turning?.centre ?? this.globeCentre, this.viewCode(), failed), zIndex, opacity });
    }
    const source = new ImageStatic({
      url,
      projection: this.view === "equirectangular" ? this.geographic() : codesFor(body).raster,
      imageExtent: WHOLE_GLOBE,
      interpolate: true,
    });
    source.on("imageloaderror", failed);
    return new ImageLayer({ source, zIndex, opacity });
  }

  private layerUrl(kind: "raster" | "vector", name: string): string {
    return layerUrl(this.project!, this.body!, kind, name);
  }

  private isPreview(name: string): boolean {
    return this.body?.layers.find((l) => l.name === name)?.preview ?? false;
  }

  refresh(project: ProjectInfo, body: BodyInfo): void {
    if (!this.body || body.id !== this.body.id) return;
    const before = new Map(this.body.layers.map((l) => [l.name, l]));
    this.project = project;
    this.body = body;
    const changed = (name: string) => {
      const [was, now] = [before.get(name), body.layers.find((l) => l.name === name)];
      return was?.etag !== now?.etag || was?.file !== now?.file;
    };
    if (this.basemapName && changed(this.basemapName)) this.setBasemap(this.basemapName);
    for (const name of [...this.generated.keys()].filter(changed)) {
      this.setGenerated(name, false);
      this.setGenerated(name, true);
    }
    for (const layer of body.layers.filter((l) => l.editable && l.etag !== this.etags.get(l.file))) {
      void this.load(layer).catch((error: Error) => this.events.failed(error));
    }
  }

  setGenerated(name: string, visible: boolean): void {
    if (!visible) {
      const layer = this.generated.get(name);
      if (layer) this.map.removeLayer(layer);
      this.generated.delete(name);
      return;
    }
    if (this.generated.has(name) || !this.project || !this.body) return;
    const source = this.vectorSource(this.layerUrl("vector", name), name);
    let largest = 1;
    if (name === "cities") source.on("featuresloadend", () => (largest = Math.max(...source.getFeatures().map((city) => city.get("population")))));
    const layer = new VectorLayer({
      source,
      declutter: name === "cities",
      style: generatedStyle(() => this.tokens, name, () => largest),
      zIndex: 2,
      opacity: this.isPreview(name) ? PREVIEW_OPACITY : 1,
    });
    this.generated.set(name, layer);
    this.map.addLayer(layer);
  }

  private vectorSource(url: string, name: string) {
    const source = new VectorSource({ url, format: new GeoJSON({ dataProjection: this.geographic() }), wrapX: this.view === "equirectangular" });
    source.on("featuresloaderror", () => this.events.failed(new Error(`${name} could not be loaded`)));
    return source;
  }

  setFrame(urls: { plates: string | null; continents: string | null; merged: boolean; outlines?: boolean } | null): void {
    const key = JSON.stringify(urls);
    if (key === this.frameKey) return;
    this.frameKey = key;
    this.frame.forEach((layer) => this.map.removeLayer(layer));
    this.frame = [];
    if (!urls) return;
    for (const [url, colour] of [[urls.continents, "foundation"], [urls.plates, "tectonics"]] as const) {
      if (!url) continue;
      const layer = new VectorLayer({
        source: this.vectorSource(url, colour === "foundation" ? "continents" : "plates"),
        style: frameStyle(() => this.tokens, colour, !urls.outlines && (urls.merged || colour === "tectonics")),
        zIndex: 2,
      });
      this.frame.push(layer);
      this.map.addLayer(layer);
    }
  }

  setWells(wells: Well[] | null, changed: (wells: Well[]) => void): void {
    if (this.wells) {
      this.map.removeLayer(this.wells.layer);
      this.map.removeInteraction(this.wells.modify);
      this.wells = null;
    }
    if (!wells) return;
    const source = new VectorSource({
      features: wells.map((w) => new Feature({ geometry: new Point(transform([w.lon, w.lat], this.geographic(), this.viewCode())), kind: w.kind })),
    });
    const layer = new VectorLayer({ source, style: wellStyle(() => this.tokens), zIndex: 4 });
    const modify = new Modify({ source, hitDetection: layer });
    modify.on("modifyend", () => changed(this.wellsOf(source)));
    this.map.addLayer(layer);
    this.map.addInteraction(modify);
    this.wells = { layer, modify };
  }

  setPoint(lonLat: [number, number] | null): void {
    if (this.point) this.map.removeLayer(this.point);
    this.point = null;
    if (!lonLat) return;
    const geometry = new Point(transform(lonLat, this.geographic(), this.viewCode()));
    if (!this.onMap(geometry.getCoordinates())) return;
    this.point = new VectorLayer({ source: new VectorSource({ features: [new Feature({ geometry })] }), style: pointStyle(this.tokens), zIndex: 5 });
    this.map.addLayer(this.point);
  }

  centre(): [number, number] {
    const [lon, lat] = transform(this.map.getView().getCenter() ?? [0, 0], this.viewCode(), this.geographic());
    return [((((lon + 180) % 360) + 360) % 360) - 180, lat];
  }

  private wellsOf(source: VectorSource): Well[] {
    return source.getFeatures().map((feature) => {
      const [lon, lat] = transform((feature.getGeometry() as Point).getCoordinates(), this.viewCode(), this.geographic());
      return { lon: Number((((((lon + 180) % 360) + 360) % 360) - 180).toFixed(2)), lat: Number(lat.toFixed(2)), kind: feature.get("kind") };
    });
  }

  setDrawingVisible(name: string, visible: boolean): void {
    this.drawings.get(name)?.setVisible(visible);
  }

  setOcean(shown: boolean): void {
    this.oceanShown = shown;
    this.addOcean();
  }

  themeChanged(): void {
    this.tokens = readTokens();
    this.addGraticule();
    this.addOcean();
    this.redraw();
  }

  dispose(): void {
    this.resize.disconnect();
    this.map.setTarget(undefined);
  }

  private drawingLayer(info: LayerInfo): VectorLayer<VectorSource> {
    const layer = new VectorLayer({
      source: new VectorSource({ wrapX: this.view === "equirectangular" }),
      style: drawingStyle(() => this.tokens, info.name),
      zIndex: 3,
    });
    this.map.addLayer(layer);
    void this.load(info, layer).catch((error: Error) => this.events.failed(error));
    return layer;
  }

  private async load(info: LayerInfo, layer = this.drawings.get(info.name)): Promise<void> {
    if (!this.project || !this.body || !layer) return;
    const { collection, etag } = await readVector(`${bodyUrl(this.project.name, this.body.id)}/vector/${encodeURIComponent(info.name)}`);
    const features = (collection as { features: GeoFeature[] }).features.map((f) => ({
      ...f,
      geometry: { ...f.geometry, coordinates: unwrapped(f.geometry.type, f.geometry.coordinates) },
    }));
    const source = layer.getSource()!;
    source.clear();
    source.addFeatures(
      this.format.readFeatures(
        { type: "FeatureCollection", features },
        { dataProjection: this.geographic(), featureProjection: this.viewCode() },
      ) as Feature<Geometry>[],
    );
    if (etag) this.etags.set(info.file, etag);
  }

  private fitAll(): void {
    const extent = this.view === "equirectangular" ? WHOLE_GLOBE : getProjection(this.viewCode())!.getExtent();
    if (this.map.getSize()) this.map.getView().fit(extent, { padding: [16, 16, 16, 16] });
  }

  private addGraticule(centre = this.globeCentre): void {
    if (this.graticule) this.map.removeLayer(this.graticule);
    const grid = this.body?.grid ?? { major: 30, minor: 10 };
    if (this.view === "globe") {
      const features = globeGraticule(this.body!.radius_m, centre, grid.major);
      this.graticule = new VectorLayer({ source: new VectorSource({ features }), style: new Style({ stroke: graticuleStroke(this.tokens) }), zIndex: 1 });
      this.map.addLayer(this.graticule);
      return;
    }
    this.graticule = new Graticule({
      strokeStyle: graticuleStroke(this.tokens),
      showLabels: true,
      lonLabelStyle: graticuleLabel(this.tokens),
      latLabelStyle: graticuleLabel(this.tokens),
      intervals: [grid.major, grid.minor],
      lonLabelFormatter: (lon) => (Math.abs(lon) >= 180 ? "" : degrees(lon, "E", "W")),
      latLabelFormatter: (lat) => (Math.abs(lat) >= 90 ? "" : degrees(lat, "N", "S")),
      wrapX: this.view === "equirectangular",
      zIndex: 1,
    });
    this.map.addLayer(this.graticule);
  }

  private addOcean(): void {
    if (this.ocean) this.map.removeLayer(this.ocean);
    this.ocean = null;
    if (!this.oceanShown || !this.body) return;
    this.ocean = new ImageLayer({ source: oceanSource(this.viewCode(), this.disc(), this.tokens.hydrosphere), zIndex: -1 });
    this.map.addLayer(this.ocean);
  }

  private onMap(coordinate: number[]): boolean {
    return containsCoordinate(getProjection(this.viewCode())!.getExtent(), coordinate) && (this.view !== "globe" || Math.hypot(...coordinate) <= this.body!.radius_m);
  }

  private disc(): number | null {
    return this.view === "equirectangular" ? null : this.view === "globe" ? this.body!.radius_m : 2 * this.body!.radius_m;
  }

  private redraw(): void {
    for (const layer of [...this.drawings.values(), ...this.generated.values()]) layer.changed();
  }

  private geographic(): string {
    return codesFor(this.body!).geographic;
  }

  private viewCode(): string {
    return codesFor(this.body!, this.globeCentre)[this.view];
  }

  private reportCentre(): void {
    if (this.view !== "globe" || !this.body || this.keepFitted) return;
    const [x, y] = this.map.getView().getCenter() ?? [0, 0];
    const distance = Math.hypot(x, y);
    if (distance < this.body.radius_m * 0.02) return;
    const inside = Math.min(1, (this.body.radius_m * 0.98) / distance);
    const [lon, lat] = transform([x * inside, y * inside], this.viewCode(), this.geographic());
    if (Number.isFinite(lon) && Number.isFinite(lat)) this.events.recentred([Number(lon.toFixed(2)), Number(lat.toFixed(2))]);
  }
}

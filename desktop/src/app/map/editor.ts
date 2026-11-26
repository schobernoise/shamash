import { ApiError } from "@src/api/client";
import Feature, { type FeatureLike } from "ol/Feature";
import OlMap from "ol/Map";
import View from "ol/View";
import { ScaleLine } from "ol/control";
import { Style } from "ol/style";
import GeoJSON from "ol/format/GeoJSON";
import { Point, type Geometry } from "ol/geom";
import { DragPan, Draw, Modify, Select, Snap } from "ol/interaction";
import { Graticule, Image as ImageLayer, Vector as VectorLayer } from "ol/layer";
import { addProjection, get as getProjection, transform } from "ol/proj";
import Projection from "ol/proj/Projection";
import { register } from "ol/proj/proj4";
import { ImageStatic, Vector as VectorSource, type Image as ImageSource } from "ol/source";
import proj4 from "proj4";
import { bodyUrl, layerUrl, readVector, writeFeature, type BodyInfo, type GeoFeature, type LayerInfo, type ProjectInfo, type Well } from "./api";
import { globeGraticule, globeRaster } from "./globe";
import { asLayerGeometry, folded, unwrapped, widestEdge, WIDEST_EDGE_DEGREES } from "./geometry";
import { editableStyle, frameStyle, generatedStyle, graticuleLabel, graticuleStroke, readTokens, wellStyle, type Tokens } from "./styles";

export const VIEWS = ["equirectangular", "north-polar", "south-polar", "globe"] as const;
export type ViewName = (typeof VIEWS)[number];
export type Tool = "select" | "draw";

const WHOLE_GLOBE = [-180, -90, 180, 90];

export interface EditorEvents {
  selected(feature: Feature | null): void;
  failed(error: Error): void;
  cursor(lonLat: [number, number] | null): void;
  recentred(lonLat: [number, number]): void;
}

const PREVIEW_OPACITY = 0.6;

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
  private readonly editable = new Map<string, VectorLayer<VectorSource>>();
  private readonly generated = new Map<string, VectorLayer<VectorSource<FeatureLike>, FeatureLike>>();
  private readonly resize: ResizeObserver;
  private keepFitted = true;
  private tokens: Tokens = readTokens();
  private project: ProjectInfo | null = null;
  private body: BodyInfo | null = null;
  private view: ViewName = "equirectangular";
  private globeCentre: [number, number] = [0, 0];
  private turning: { last: number[]; centre: [number, number]; frame: number } | null = null;
  private basemap: ImageLayer<ImageSource> | null = null;
  private basemapName: string | null = null;
  private graticule: Graticule | VectorLayer<VectorSource> | null = null;
  private editing: LayerInfo | null = null;
  private select: Select | null = null;
  private interactions: (Select | Modify | Draw | Snap)[] = [];
  private frame: VectorLayer<VectorSource<FeatureLike>, FeatureLike>[] = [];
  private wells: { layer: VectorLayer<VectorSource>; modify: Modify } | null = null;

  constructor(target: HTMLElement, private readonly events: EditorEvents) {
    this.map = new OlMap({ target, controls: [new ScaleLine({ units: "metric", className: "sh-scale" })] });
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
    target.addEventListener("pointerleave", () => this.events.cursor(null));
    this.map.on("moveend", () => this.reportCentre());
    this.map.on("pointerdrag", (event) => {
      if (this.turning) this.turn(event.pixel);
    });
    target.addEventListener("pointerdown", (event) => this.startTurn(event), true);
    target.addEventListener("pointerup", () => this.endTurn());
  }

  private startTurn(event: PointerEvent): void {
    if (this.view !== "globe" || this.editing || !this.body) return;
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
      for (const layer of [...this.editable.values(), ...this.generated.values()]) layer.setVisible(false);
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

  show(project: ProjectInfo, body: BodyInfo, view: ViewName, centre: [number, number] = [0, 0]): void {
    const turnedResolution = this.view === "globe" && view === "globe" && this.body?.id === body.id && !this.keepFitted ? this.map.getView().getResolution() : undefined;
    registerBody(body);
    this.project = project;
    this.body = body;
    this.view = view;
    this.globeCentre = centre;
    if (view === "globe") registerGlobe(body, centre);
    this.map.getLayers().clear();
    this.editable.clear();
    this.generated.clear();
    this.basemap = null;
    const code = this.viewCode();
    const extent = getProjection(code)!.getExtent();
    this.map.setView(new View({ projection: code, extent: view === "equirectangular" ? undefined : extent, showFullExtent: true, constrainOnlyCenter: view === "globe", center: view === "globe" ? [0, 0] : undefined }));
    this.keepFitted = turnedResolution === undefined;
    this.map.updateSize();
    this.fitAll();
    if (turnedResolution !== undefined) this.map.getView().setResolution(turnedResolution);
    this.addGraticule();
    for (const layer of body.layers.filter((l) => l.editable)) {
      this.etags.set(layer.file, layer.etag ?? '"none"');
      this.editable.set(layer.name, this.editableLayer(layer));
    }
  }

  setBasemap(name: string | null): void {
    if (this.basemap) this.map.removeLayer(this.basemap);
    this.basemap = null;
    this.basemapName = name;
    if (!name || !this.project || !this.body) return;
    const url = this.layerUrl("raster", name);
    this.basemap = new ImageLayer({
      source:
        this.view === "globe"
          ? globeRaster(url, this.body.radius_m, () => this.turning?.centre ?? this.globeCentre, this.viewCode())
          : new ImageStatic({
              url,
              projection: this.view === "equirectangular" ? this.geographic() : codesFor(this.body).raster,
              imageExtent: WHOLE_GLOBE,
              interpolate: true,
            }),
      zIndex: 0,
      opacity: this.isPreview(name) ? PREVIEW_OPACITY : 1,
    });
    this.map.addLayer(this.basemap);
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
    const layer = new VectorLayer({
      source: new VectorSource({
        url: this.layerUrl("vector", name),
        format: new GeoJSON({ dataProjection: this.geographic() }),
        wrapX: this.view === "equirectangular",
      }),
      style: generatedStyle(() => this.tokens, name),
      zIndex: 2,
      opacity: this.isPreview(name) ? PREVIEW_OPACITY : 1,
    });
    this.generated.set(name, layer);
    this.map.addLayer(layer);
  }

  setFrame(urls: { plates: string; continents: string } | null): void {
    this.frame.forEach((layer) => this.map.removeLayer(layer));
    this.frame = [];
    if (!urls) return;
    for (const [url, colour] of [[urls.continents, "foundation"], [urls.plates, "tectonics"]] as const) {
      const layer = new VectorLayer({
        source: new VectorSource({ url, format: new GeoJSON({ dataProjection: this.geographic() }), wrapX: this.view === "equirectangular" }),
        style: frameStyle(() => this.tokens, colour),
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

  setEditableVisible(name: string, visible: boolean): void {
    this.editable.get(name)?.setVisible(visible);
  }

  edit(layer: LayerInfo | null, tool: Tool): void {
    this.editing = layer;
    this.interactions.forEach((i) => this.map.removeInteraction(i));
    this.interactions = [];
    this.select = null;
    this.events.selected(null);
    const target = layer ? this.editable.get(layer.name) : undefined;
    if (!target || !layer) return this.redraw();
    target.setVisible(true);
    const source = target.getSource()!;
    if (tool === "select") {
      const select = new Select({ layers: [target], style: null, hitTolerance: 4 });
      select.on("select", () => {
        this.events.selected((select.getFeatures().item(0) as Feature) ?? null);
        this.redraw();
      });
      const modify = new Modify({ features: select.getFeatures() });
      modify.on("modifyend", (event) => event.features.forEach((f) => void this.save(f as Feature)));
      this.select = select;
      this.interactions.push(select, modify);
    } else {
      const draw = new Draw({ source, type: layer.geometry === "POINT" ? "Point" : "Polygon" });
      draw.on("drawend", (event) => void this.save(event.feature as Feature, true));
      this.interactions.push(draw);
    }
    this.interactions.push(new Snap({ source }));
    this.interactions.forEach((i) => this.map.addInteraction(i));
    this.redraw();
  }

  async deleteSelected(): Promise<void> {
    const feature = this.select?.getFeatures().item(0) as Feature | undefined;
    const layer = this.editing;
    if (!feature || !layer || feature.getId() === undefined) return;
    try {
      await this.write(layer, "DELETE", `/${feature.getId()}`);
    } catch (error) {
      return this.failedWrite(error as Error);
    }
    this.editable.get(layer.name)!.getSource()!.removeFeature(feature);
    this.select!.getFeatures().clear();
    this.events.selected(null);
  }

  async saveProperties(feature: Feature, properties: Record<string, unknown>): Promise<void> {
    feature.setProperties(properties);
    await this.save(feature);
    this.redraw();
  }

  themeChanged(): void {
    this.tokens = readTokens();
    this.addGraticule();
    this.redraw();
  }

  async reloadEditable(): Promise<void> {
    if (!this.project || !this.body) return;
    for (const layer of this.body.layers.filter((l) => l.editable)) await this.load(layer);
  }

  dispose(): void {
    this.resize.disconnect();
    this.map.setTarget(undefined);
  }

  private editableLayer(info: LayerInfo): VectorLayer<VectorSource> {
    const layer = new VectorLayer({
      source: new VectorSource({ wrapX: this.view === "equirectangular" }),
      style: editableStyle(() => this.tokens, info.name, (f) => this.isSelected(f)),
      zIndex: 3,
    });
    this.map.addLayer(layer);
    void this.load(info, layer).catch((error: Error) => this.events.failed(error));
    return layer;
  }

  private async load(info: LayerInfo, layer = this.editable.get(info.name)): Promise<void> {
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

  private async save(feature: Feature, isNew = false): Promise<void> {
    const layer = this.editing;
    if (!layer) return;
    const source = this.editable.get(layer.name)!.getSource()!;
    try {
      const geometry = this.format.writeGeometryObject(feature.getGeometry()!, {
        dataProjection: this.geographic(),
        featureProjection: this.viewCode(),
      }) as { type: string; coordinates: unknown };
      if (this.view === "equirectangular" && widestEdge(geometry.type, geometry.coordinates) > WIDEST_EDGE_DEGREES) {
        throw new Error(
          `An edge spans more than ${WIDEST_EDGE_DEGREES}° of longitude; shamash reads every edge the short way round. Draw it across the seam instead.`,
        );
      }
      const properties = Object.fromEntries(layer.columns.map((c) => [c.name, feature.get(c.name) ?? null]));
      const body: GeoFeature = {
        type: "Feature",
        geometry: asLayerGeometry(layer.geometry ?? "", geometry.type, folded(geometry.coordinates)),
        properties,
      };
      const written = await this.write(layer, isNew ? "POST" : "PUT", isNew ? "" : `/${feature.getId()}`, body);
      feature.setId(written.fid);
    } catch (error) {
      if (isNew) source.removeFeature(feature);
      await this.failedWrite(error as Error);
    }
  }

  private async failedWrite(error: Error): Promise<void> {
    this.events.failed(error);
    if (error instanceof ApiError && error.code === "LAYER_CHANGED") await this.reloadEditable();
  }

  private isSelected(feature: FeatureLike): boolean {
    return this.select?.getFeatures().getArray().includes(feature as Feature) ?? false;
  }

  private async write(layer: LayerInfo, method: "POST" | "PUT" | "DELETE", suffix: string, feature?: GeoFeature) {
    const url = `${bodyUrl(this.project!.name, this.body!.id)}/vector/${encodeURIComponent(layer.name)}/features${suffix}`;
    const written = await writeFeature(url, method, this.etags.get(layer.file) ?? '"none"', feature);
    this.etags.set(layer.file, written.etag);
    return written;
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

  private redraw(): void {
    for (const layer of [...this.editable.values(), ...this.generated.values()]) layer.changed();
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

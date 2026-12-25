import { Tip } from "./tooltip";
import { Component, inject, signal } from "@angular/core";
import { ApiError, fetchConfigSchema, fetchSettings, saveSettings, type ConfigFieldSpec } from "@src/api/client";
import { labelOf } from "@src/lib/format";
import { LogState } from "../state/log";
import { applyShadows, setSystemNotifications, setVerboseLog, shadowsOn, systemNotifications, updateCheck, verboseLog } from "../state/preferences";
import { desktop } from "../state/project";
import { SheetState } from "../state/sheets";
import { UpdateState } from "../state/update";
import { Info } from "./info";
import { clearPreviewCache, readPreviewCache } from "../map/api";

@Component({
  selector: "sh-settings-sheet",
  imports: [Tip, Info],
  template: `
    <div class="sh-page">
    <div class="sheet paged" role="dialog" aria-label="Settings">
      <button class="sh-cell close" aria-label="Close" (click)="sheets.open.set(null)">✕</button>
      <h2>Settings</h2>
      <h3 class="section sh-micro">Default values<sh-info docs="user-interface/settings" text="Simulation defaults the server uses when it creates orbits and moons, saved in its config.yml." /></h3>
      @for (field of fields(); track field.name) {
        <label class="row" [shTip]="field.description">
          <span class="sh-micro">
            {{ label(field.name) }}
            @if (field.description) { · <a [href]="'/docs/development/definitions/properties/' + field.docs" (click)="$event.preventDefault(); sheets.docs('development/definitions/properties/' + field.docs)">docs</a> }
          </span>
          <input type="text" inputmode="decimal" [id]="'setting-' + field.name" [value]="values()[field.name] ?? ''" (input)="edit(field.name, $any($event.target).value)" />
        </label>
      }
      <div class="buttons">
        <button class="sh-button go" [disabled]="!fields().length" (click)="save()">Save</button>
        <button class="sh-button" (click)="load()">Revert</button>
      </div>
      <h3 class="section sh-micro">Application</h3>
      <label class="row">
        <span class="sh-micro">Drop shadows</span>
        <input type="checkbox" class="switch" [checked]="shadows()" (change)="setShadows($any($event.target).checked)" />
      </label>
      <label class="row" shTip="Builds log every sub-step: the engine's debug lines and every line the algorithms print.">
        <span class="sh-micro">Verbose log</span>
        <input type="checkbox" class="switch" [checked]="verbose()" (change)="setVerbose($any($event.target).checked)" />
      </label>
      <label class="row" shTip="A finished build and every error show as a system notification while shamash is not in front.">
        <span class="sh-micro">System notifications</span>
        <input type="checkbox" class="switch" [checked]="notify()" (change)="setNotify($any($event.target).checked)" />
      </label>
      @if (notify() && permission() === "denied") { <p class="hint">Notifications are blocked for shamash in the system or browser settings.</p> }
      @if (inApp) {
        <label class="row" shTip="At every start shamash asks Codeberg for its newest release. Nothing is downloaded or installed.">
          <span class="sh-micro">Check for updates</span>
          <input type="checkbox" class="switch" [checked]="checksUpdates()" (change)="setUpdates($any($event.target).checked)" />
        </label>
      }
      @if (cacheBytes() !== null) {
        <div class="row">
          <span class="sh-micro">Preview cache · {{ megabytes(cacheBytes()!) }}</span>
          <button class="sh-button" [disabled]="!cacheBytes()" (click)="clearCache()">Clear preview cache</button>
        </div>
      }
    </div>
    </div>
  `,
  styles: `
    .sheet { width: min(520px, calc(100% - 24px)); }
    input[type="text"] { font: inherit; font-size: 13px; color: var(--on-field); background: var(--field); border: none; border-radius: 3px; box-shadow: var(--shadow-press); padding: 3px 10px; width: 10ch; text-align: right; }
    a { color: inherit; }
    .buttons { display: flex; gap: 8px; }
    .bad { color: var(--bad); }
    .section { margin: 6px 0 0; font-weight: 600; color: var(--ink-dim); }
  `,
  host: { "(document:keydown.escape)": "sheets.open.set(null)" },
})
export class SettingsSheet {
  protected readonly sheets = inject(SheetState);
  protected readonly fields = signal<ConfigFieldSpec[]>([]);
  protected readonly values = signal<Record<string, string>>({});
  private readonly notes = inject(LogState);
  protected readonly label = labelOf;
  protected readonly shadows = signal(shadowsOn());
  protected readonly verbose = signal(verboseLog());
  protected readonly notify = signal(systemNotifications());
  protected readonly inApp = !!desktop;
  protected readonly checksUpdates = signal(updateCheck());
  private readonly update = inject(UpdateState);
  protected readonly cacheBytes = signal<number | null>(null);
  protected readonly permission = signal(typeof Notification === "undefined" ? "denied" : Notification.permission);

  constructor() {
    this.load();
    readPreviewCache()
      .then((bytes) => this.cacheBytes.set(bytes))
      .catch((error: unknown) => {
        if (!(error instanceof ApiError && error.code === "PROJECT_NOT_OPEN")) this.notes.fail((error as Error).message);
      });
  }

  protected megabytes(bytes: number): string {
    const mb = bytes / 1e6;
    return `${mb < 10 ? mb.toFixed(1) : Math.round(mb)} MB`;
  }

  protected async clearCache(): Promise<void> {
    try {
      await clearPreviewCache();
      this.cacheBytes.set(0);
    } catch (error) {
      this.notes.fail((error as Error).message);
    }
  }

  protected async load(): Promise<void> {
    try {
      const [fields, config] = await Promise.all([fetchConfigSchema(), fetchSettings()]);
      this.fields.set(fields);
      this.values.set(Object.fromEntries(Object.entries(config).map(([k, v]) => [k, String(v)])));
    } catch (error) {
      this.notes.fail((error as Error).message);
    }
  }

  protected setVerbose(on: boolean): void {
    this.verbose.set(on);
    setVerboseLog(on);
  }

  protected setNotify(on: boolean): void {
    this.notify.set(on);
    setSystemNotifications(on);
    if (on && typeof Notification !== "undefined" && Notification.permission === "default") {
      Notification.requestPermission().then((answer) => this.permission.set(answer));
    }
  }

  protected setUpdates(on: boolean): void {
    this.checksUpdates.set(on);
    this.update.turn(on);
  }

  protected setShadows(on: boolean): void {
    this.shadows.set(on);
    applyShadows(on);
  }

  protected edit(name: string, text: string): void {
    this.values.update((values) => ({ ...values, [name]: text }));
  }

  protected async save(): Promise<void> {
    const config: Record<string, number> = {};
    for (const [name, text] of Object.entries(this.values())) {
      const value = Number(text);
      if (text.trim() === "" || !Number.isFinite(value)) {
        this.notes.fail(`${labelOf(name)}: "${text}" is not a number`);
        return;
      }
      config[name] = value;
    }
    try {
      const saved = await saveSettings(config);
      this.values.set(Object.fromEntries(Object.entries(saved).map(([k, v]) => [k, String(v)])));
      this.notes.inform("saved");
    } catch (error) {
      this.notes.fail(error instanceof ApiError ? error.message : String(error));
    }
  }
}

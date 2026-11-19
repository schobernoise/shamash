import { Component, inject, signal } from "@angular/core";
import { ApiError, fetchConfigSchema, fetchSettings, saveSettings, type ConfigFieldSpec } from "@src/api/client";
import { labelOf } from "@src/lib/format";
import { desktop } from "../state/project";
import { setStartWithSample, startWithSample } from "../state/preferences";
import { SheetState } from "../state/sheets";

@Component({
  selector: "sh-settings-sheet",
  template: `
    <div class="sheet" role="dialog" aria-label="Settings">
      <button class="sh-cell close" aria-label="Close" (click)="sheets.open.set(null)">✕</button>
      <h2>Settings</h2>
      <p class="hint">Simulation defaults the server uses when it creates orbits and moons, saved in its config.yml.</p>
      @for (field of fields(); track field.name) {
        <label class="row" [title]="field.description ?? ''">
          <span class="sh-micro">
            {{ label(field.name) }}
            @if (field.description) { · <a [href]="'/docs/#/properties/Settings/' + field.name" target="_blank">docs</a> }
          </span>
          <input type="text" inputmode="decimal" [id]="'setting-' + field.name" [value]="values()[field.name] ?? ''" (input)="edit(field.name, $any($event.target).value)" />
        </label>
      }
      <div class="buttons">
        <button class="sh-button go" [disabled]="!fields().length" (click)="save()">Save</button>
        <button class="sh-button" (click)="load()">Revert</button>
      </div>
      @if (message(); as m) { <p class="hint" [class.bad]="m.bad">{{ m.text }}</p> }
      <h2>This app</h2>
      <label class="row">
        <span class="sh-micro">Start with the sample system (Sun, Earth, Moon) when no world is open</span>
        <input type="checkbox" id="start-with-sample" [checked]="sample()" (change)="setSample($any($event.target).checked)" />
      </label>
      <p class="hint">Kept in this {{ bridge ? "app" : "browser" }}; it applies at the next start.</p>
    </div>
  `,
  styles: `
    .sheet { width: min(520px, calc(100% - 24px)); }
    input[type="text"] { font: inherit; color: var(--ink); background: var(--surface-raised); border: none; border-radius: var(--radius-cell); padding: 4px 6px; width: 10ch; text-align: right; }
    a { color: inherit; }
    .buttons { display: flex; gap: 8px; }
    .bad { color: var(--bad); }
  `,
})
export class SettingsSheet {
  protected readonly sheets = inject(SheetState);
  protected readonly fields = signal<ConfigFieldSpec[]>([]);
  protected readonly values = signal<Record<string, string>>({});
  protected readonly message = signal<{ text: string; bad: boolean } | null>(null);
  protected readonly label = labelOf;
  protected readonly bridge = desktop;
  protected readonly sample = signal(startWithSample());

  protected setSample(on: boolean): void {
    setStartWithSample(on);
    this.sample.set(startWithSample());
  }

  constructor() {
    this.load();
  }

  protected async load(): Promise<void> {
    try {
      const [fields, config] = await Promise.all([fetchConfigSchema(), fetchSettings()]);
      this.fields.set(fields);
      this.values.set(Object.fromEntries(Object.entries(config).map(([k, v]) => [k, String(v)])));
      this.message.set(null);
    } catch (error) {
      this.message.set({ text: (error as Error).message, bad: true });
    }
  }

  protected edit(name: string, text: string): void {
    this.values.update((values) => ({ ...values, [name]: text }));
  }

  protected async save(): Promise<void> {
    const config: Record<string, number> = {};
    for (const [name, text] of Object.entries(this.values())) {
      const value = Number(text);
      if (text.trim() === "" || !Number.isFinite(value)) {
        this.message.set({ text: `${labelOf(name)}: "${text}" is not a number`, bad: true });
        return;
      }
      config[name] = value;
    }
    try {
      const saved = await saveSettings(config);
      this.values.set(Object.fromEntries(Object.entries(saved).map(([k, v]) => [k, String(v)])));
      this.message.set({ text: "saved", bad: false });
    } catch (error) {
      this.message.set({ text: error instanceof ApiError ? error.message : String(error), bad: true });
    }
  }
}

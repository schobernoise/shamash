import { Component, computed, inject } from "@angular/core";
import { SpecTable, type SpecRow } from "../micro/spec-table";
import { WorldState } from "../state/world";

@Component({
  selector: "sh-files",
  imports: [SpecTable],
  template: `
    <section class="bracket">
      <h2>world file</h2>
      <sh-spec-table [rows]="summary()" />
      <div class="actions">
        <button class="key-button micro" (click)="world.loadDefault()">load seed world</button>
        <label class="key-button micro">
          open .yml
          <input type="file" accept=".yml,.yaml" (change)="open($event.target)" hidden />
        </label>
        <button class="key-button micro" [disabled]="!world.draft()" (click)="save()">save .yml</button>
      </div>
      <p class="micro">saving writes what the engine computes from the current draft, as shamash -p would</p>
    </section>
  `,
  styles: `
    section {
      max-width: 640px;
    }
    h2 {
      margin: 0 0 16px;
      font-weight: 400;
    }
    .actions {
      display: flex;
      gap: 8px;
      margin: 20px 0 12px;
    }
  `,
})
export class FilesPage {
  protected readonly world = inject(WorldState);

  protected readonly summary = computed<SpecRow[]>(() => {
    const world = this.world.draft()?.world;
    return [
      ["name", world?.name || "—"],
      ["description", world?.description || "—"],
      ["entities", String(world?.entities.length ?? 0)],
    ];
  });

  protected async open(target: EventTarget | null): Promise<void> {
    const file = (target as HTMLInputElement).files?.[0];
    if (file) this.world.loadYaml(await file.text());
  }

  protected save(): void {
    this.world.saveAsYaml().then(
      (yaml) => {
        const link = document.createElement("a");
        link.href = URL.createObjectURL(new Blob([yaml], { type: "application/yaml" }));
        link.download = `${this.world.draft()?.world.name || "world"}.yml`;
        link.click();
        URL.revokeObjectURL(link.href);
      },
      (error: Error) => this.world.failure.set(error),
    );
  }
}

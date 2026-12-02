import { Component, inject } from "@angular/core";
import { DomSanitizer } from "@angular/platform-browser";
import { LOGO_FULL } from "../shell/glyphs";
import { ProjectState } from "../state/project";
import { WorldState } from "../state/world";

@Component({
  selector: "sh-welcome",
  template: `
    <div class="welcome">
      <header>
        <h1 class="logo" aria-label="shamash" [innerHTML]="logo"></h1>
      </header>
      <div class="actions">
        <button class="sh-button go" (click)="run(project.create())">New project…</button>
        <button class="sh-button" (click)="run(project.open())">Open project…</button>
      </div>
      @if (project.recent().length) {
        <section class="sh-card">
          <span class="title">Recent</span>
          @for (folder of project.recent(); track folder) {
            <button class="recent" (click)="run(project.openRecent(folder))">{{ folder }}</button>
          }
        </section>
      }
    </div>
  `,
  styles: `
    :host { display: grid; place-items: center; height: 100vh; }
    .welcome { display: grid; gap: 28px; justify-items: start; width: min(520px, calc(100vw - 32px)); }
    header { display: flex; align-items: center; gap: 18px; }
    .logo { margin: 0; color: var(--ink); line-height: 0; }
    .logo ::ng-deep svg { width: 240px; height: auto; }
    .actions { display: flex; gap: 10px; }
    section { gap: 4px; width: 100%; box-sizing: border-box; }
    .recent { all: unset; cursor: pointer; padding: 4px 0; font-size: 13px; color: var(--ink-dim); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .recent:hover { color: var(--accent-ink); }
  `,
})
export class Welcome {
  protected readonly project = inject(ProjectState);
  private readonly world = inject(WorldState);
  protected readonly logo = inject(DomSanitizer).bypassSecurityTrustHtml(LOGO_FULL);

  protected run(action: Promise<unknown>): void {
    action.catch((error: Error) => this.world.failure.set(error));
  }
}

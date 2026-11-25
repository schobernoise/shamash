import { Component, inject } from "@angular/core";
import { DomSanitizer } from "@angular/platform-browser";
import { LOGO } from "../shell/glyphs";
import { ProjectState } from "../state/project";
import { WorldState } from "../state/world";

@Component({
  selector: "sh-welcome",
  template: `
    <div class="welcome">
      <header>
        <span class="logo" [innerHTML]="logo"></span>
        <h1>shamash</h1>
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
    .logo { color: var(--accent); }
    .logo ::ng-deep svg { width: 88px; height: 48px; }
    .logo ::ng-deep path { fill: none; stroke: currentColor; stroke-width: 4.5; stroke-linecap: round; }
    .logo ::ng-deep circle { fill: currentColor; }
    h1 { margin: 0; font-size: 44px; font-weight: 300; letter-spacing: 0.18em; text-transform: uppercase; }
    .actions { display: flex; gap: 10px; }
    section { gap: 4px; width: 100%; box-sizing: border-box; }
    .recent { all: unset; cursor: pointer; padding: 4px 0; font-size: 13px; color: var(--ink-dim); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .recent:hover { color: var(--accent-ink); }
  `,
})
export class Welcome {
  protected readonly project = inject(ProjectState);
  private readonly world = inject(WorldState);
  protected readonly logo = inject(DomSanitizer).bypassSecurityTrustHtml(LOGO);

  protected run(action: Promise<unknown>): void {
    action.catch((error: Error) => this.world.failure.set(error));
  }
}

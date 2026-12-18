import { Location } from "@angular/common";
import { Component, computed, inject, resource } from "@angular/core";
import { SheetState } from "../state/sheets";
import { DomSanitizer } from "@angular/platform-browser";
import { markdown } from "@src/lib/markdown";
import desktopPackage from "../../../package.json";
import { LOGO_FULL } from "../shell/glyphs";

interface Health {
  version: string;
  core: string;
  orogen: string;
  naturedynamics: string;
}

const REPOSITORY = "https://codeberg.org/schobernoise/shamash";
const FONTS: [string, string][] = [
  ["Space Grotesk", "fonts/LICENSE-SpaceGrotesk.txt"],
  ["Instrument Serif", "fonts/LICENSE-InstrumentSerif.txt"],
  ["IBM Plex Mono", "fonts/LICENSE-IBMPlex.txt"],
];

async function text(url: string): Promise<string> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url} answered ${response.status}`);
  return response.text();
}

@Component({
  selector: "sh-about",
  host: { "(document:keydown.escape)": "location.back()" },
  template: `
    <article class="about">
      <header>
        <h1 class="logo" aria-label="shamash" [innerHTML]="logo"></h1>
      </header>
      <section class="sh-card">
        <span class="title sh-micro">Versions</span>
        <dl>
          <dt class="sh-micro">shamash-desktop</dt><dd><span class="sh-pill">{{ desktopVersion }}</span></dd>
          @if (health.hasValue()) {
            <dt class="sh-micro">shamash-server</dt><dd><span class="sh-pill">{{ health.value().version }}</span></dd>
            <dt class="sh-micro">shamash-core</dt><dd><span class="sh-pill">{{ health.value().core }}</span></dd>
            <dt class="sh-micro">shamash-orogen</dt><dd><span class="sh-pill">{{ health.value().orogen }}</span></dd>
            <dt class="sh-micro">naturedynamics</dt><dd><span class="sh-pill">{{ health.value().naturedynamics }}</span></dd>
          }
        </dl>
      </section>
      <section class="sh-card">
        <span class="title sh-micro">Links</span>
        <a href="/docs/" (click)="$event.preventDefault(); sheets.docs()">Documentation of every property</a>
        <a [href]="REPOSITORY" target="_blank" rel="noopener">Source code on Codeberg</a>
        <a [href]="REPOSITORY + '/releases'" target="_blank" rel="noopener">Release notes</a>
      </section>
      <section class="sh-card prose" [innerHTML]="guide()"></section>
      <section class="sh-card prose">
        <span class="title sh-micro">Credits and licences</span>
        <p>shamash, AGPL-3.0-or-later: <a href="LICENSE.txt" target="_blank" rel="noopener">licence</a></p>
        <div [innerHTML]="attribution()"></div>
        <h3>Fonts</h3>
        <ul>
          @for (font of FONTS; track font[0]) { <li>{{ font[0] }}, SIL Open Font License: <a [href]="font[1]" target="_blank" rel="noopener">licence</a></li> }
        </ul>
      </section>
    </article>
  `,
  styles: `
    :host { display: block; height: 100%; overflow: auto; }
    .about { max-width: 760px; margin: 0 auto; padding: 24px 16px 80px; display: grid; grid-template-columns: minmax(0, 1fr); gap: 20px; }
    header { display: flex; align-items: center; justify-content: center; gap: 18px; }
    .logo { margin: 0; color: var(--ink); line-height: 0; display: flex; justify-content: center; }
    .logo ::ng-deep svg { width: 240px; height: auto; }
    dl { display: grid; grid-template-columns: max-content max-content; gap: 8px 18px; align-items: center; margin: 0; }
    dd { margin: 0; }
    a { color: var(--accent-ink); }
    .prose { font-size: 14px; line-height: 1.55; overflow-wrap: anywhere; }
    .prose ::ng-deep h2 { margin: 0; font-size: 20px; font-weight: 400; letter-spacing: 0.1em; text-transform: uppercase; }
    .prose ::ng-deep h3 { margin: 10px 0 0; font-size: 15px; font-weight: 500; }
    .prose ::ng-deep p, .prose ::ng-deep ul { margin: 0; }
    .prose ::ng-deep ul { padding-left: 20px; display: grid; gap: 4px; }
    .prose ::ng-deep code, .prose ::ng-deep pre { font-family: var(--font-micro); font-size: 12px; }
    .prose ::ng-deep pre { background: var(--surface-inset); padding: 10px 12px; border-radius: 3px; overflow: auto; }
    .prose ::ng-deep table { border-collapse: collapse; font-size: 12px; }
    .prose ::ng-deep th, .prose ::ng-deep td { text-align: left; vertical-align: top; padding: 6px 8px; border-bottom: var(--hairline) solid var(--hair); }
    .prose ::ng-deep a { color: var(--accent-ink); word-break: break-all; }
    @media (max-width: 599px) {
      .logo ::ng-deep svg { width: 180px; }
      .prose ::ng-deep table { display: block; overflow-x: auto; }
    }
  `,
})
export class About {
  protected readonly location = inject(Location);
  protected readonly sheets = inject(SheetState);
  private readonly sanitizer = inject(DomSanitizer);
  protected readonly logo = inject(DomSanitizer).bypassSecurityTrustHtml(LOGO_FULL);
  protected readonly desktopVersion = desktopPackage.version;
  protected readonly REPOSITORY = REPOSITORY;
  protected readonly FONTS = FONTS;
  protected readonly health = resource({ loader: async (): Promise<Health> => JSON.parse(await text("/healthz")) });
  private readonly guideSource = resource({ loader: () => text("docs/guides/general-desktop-guide.md") });
  private readonly attributionSource = resource({ loader: () => text("/v1/about/attribution") });
  protected readonly guide = computed(() => this.render(this.guideSource.hasValue() ? this.guideSource.value() : ""));
  protected readonly attribution = computed(() => this.render(this.attributionSource.hasValue() ? this.attributionSource.value() : ""));

  private render(source: string) {
    return this.sanitizer.bypassSecurityTrustHtml(markdown(source));
  }
}

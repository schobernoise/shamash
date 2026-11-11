import { Component, computed, inject, resource, signal } from "@angular/core";
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from "@angular/router";
import { PAGES } from "./app.routes";
import { SpecTable, type SpecRow } from "./micro/spec-table";
import { WorldState } from "./state/world";

interface Health {
  version: string;
  core: string;
}

const THEME_KEY = "shamash-desktop.theme";

async function fetchHealth(): Promise<Health> {
  const response = await fetch("/healthz");
  if (!response.ok) throw new Error(`/healthz answered ${response.status}`);
  return response.json();
}

@Component({
  selector: "sh-root",
  imports: [RouterOutlet, RouterLink, RouterLinkActive, SpecTable],
  templateUrl: "./app.html",
  styleUrl: "./app.css",
  host: { "(document:keydown)": "onKey($event)" },
})
export class App {
  protected readonly world = inject(WorldState);
  private readonly router = inject(Router);
  protected readonly PAGES = PAGES;
  protected readonly theme = signal(localStorage.getItem(THEME_KEY) ?? "dark");
  private readonly health = resource({ loader: fetchHealth });

  protected readonly spec = computed<SpecRow[]>(() => {
    const health = this.health.hasValue() ? this.health.value() : undefined;
    return [
      ["system", this.world.draft()?.world.name || "—"],
      ["bodies", String(this.world.entities().filter((e) => e.type !== "Orbit").length)],
      ["server", health?.version ?? "—"],
      ["core", health?.core ?? "—"],
    ];
  });

  protected readonly status = computed(() => {
    const error = this.world.error() ?? this.health.error();
    if (error) return { tone: "bad", text: error.message };
    if (this.world.computing()) return { tone: "", text: "computing" };
    return { tone: this.world.snapshot() ? "" : "idle", text: this.world.snapshot() ? "ready" : "no world" };
  });

  constructor() {
    this.applyTheme(this.theme());
    this.world.loadDefault();
  }

  protected onKey(event: KeyboardEvent): void {
    const page = PAGES.find((p) => p.key === event.key);
    if (page) {
      event.preventDefault();
      this.router.navigate(["/", page.path]);
    }
    if (event.key === "F9") this.toggleTheme();
  }

  protected toggleTheme(): void {
    this.theme.update((theme) => (theme === "dark" ? "light" : "dark"));
    this.applyTheme(this.theme());
    localStorage.setItem(THEME_KEY, this.theme());
  }

  private applyTheme(theme: string): void {
    document.documentElement.dataset["theme"] = theme;
  }
}

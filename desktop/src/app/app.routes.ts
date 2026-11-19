import type { Routes } from "@angular/router";
import { SolarSystemLens } from "./lenses/solar-system";
import { BuildPage } from "./pages/build";
import { FilesPage } from "./pages/files";
import { PhiPage } from "./phi/phi-page";
import { SigmaPage } from "./sigma/sigma-page";

export const KEYS: Record<string, string> = { F4: "/files", F6: "/build" };

export const routes: Routes = [
  { path: "sigma/lens/system", title: "shamash · solar system", component: SolarSystemLens },
  { path: "sigma/:body/:morph", title: "shamash · Σ", component: SigmaPage },
  { path: "sigma/:body", redirectTo: "sigma/:body/foundation" },
  { path: "phi/:body/:layer", title: "shamash · φ", component: PhiPage },
  { path: "phi/:body", redirectTo: "phi/:body/terrain" },
  { path: "phi", title: "shamash · φ", component: PhiPage },
  { path: "files", title: "shamash · files", component: FilesPage },
  { path: "build", title: "shamash · build", component: BuildPage },
  { path: "sigma", title: "shamash · Σ", component: SigmaPage },
  { path: "**", redirectTo: "sigma" },
];

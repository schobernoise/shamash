import type { Routes } from "@angular/router";
import { GalaxyLens } from "./lenses/galaxy";
import { MatrixLens } from "./lenses/matrix";
import { About } from "./pages/about";
import { NeighbourhoodLens } from "./lenses/neighbourhood";
import { SolarSystemLens } from "./lenses/solar-system";
import { PhiPage } from "./phi/phi-page";
import { SigmaPage } from "./sigma/sigma-page";

export const routes: Routes = [
  { path: "sigma/lens/neighborhood", title: "shamash · stellar neighbourhood", component: NeighbourhoodLens },
  { path: "sigma/lens/galaxy", title: "shamash · galaxy", component: GalaxyLens },
  { path: "sigma/lens/system", title: "shamash · solar system", component: SolarSystemLens },
  { path: "sigma/lens/matrix", title: "shamash · matrix", component: MatrixLens },
  { path: "sigma/:body/:morph", title: "shamash · Σ", component: SigmaPage },
  { path: "sigma/:body", redirectTo: "sigma/:body/foundation" },
  { path: "phi/:body/:layer", title: "shamash · φ", component: PhiPage },
  { path: "phi/:body", redirectTo: "phi/:body/tectonics" },
  { path: "phi", title: "shamash · φ", component: PhiPage },
  { path: "sigma", title: "shamash · Σ", component: SigmaPage },
  { path: "about", title: "shamash · about", component: About },
  { path: "**", redirectTo: "sigma" },
];

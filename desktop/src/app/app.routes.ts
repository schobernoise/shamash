import type { Routes } from "@angular/router";
import { BuildPage } from "./pages/build";
import { DatasheetPage } from "./pages/datasheet";
import { FilesPage } from "./pages/files";
import { MapPage } from "./pages/map";
import { SystemPage } from "./pages/system";

export const PAGES = [
  { key: "F2", path: "", title: "system", component: SystemPage },
  { key: "F3", path: "datasheet", title: "datasheet", component: DatasheetPage },
  { key: "F4", path: "files", title: "files", component: FilesPage },
  { key: "F5", path: "map", title: "map", component: MapPage },
  { key: "F6", path: "build", title: "build", component: BuildPage },
];

export const routes: Routes = [
  ...PAGES.map(({ path, title, component }) => ({ path, title: `shamash · ${title}`, component })),
  { path: "**", redirectTo: "" },
];

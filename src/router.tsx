/**
 * Tabs, as routes.
 *
 * Code-based rather than file-based: eight static tabs need no route
 * generation step, and a build-time codegen already exists in this project for
 * something that genuinely cannot be written by hand.
 */
import { Suspense, lazy } from "react";
import {
  Link,
  Outlet,
  createRootRoute,
  createRoute,
  createRouter,
  useRouterState,
} from "@tanstack/react-router";
import { WorldProvider } from "./state/WorldContext";
import { useSeed } from "./state/useWorld";
import { StatusBar } from "./components/StatusBar";
import { Overview } from "./routes/Overview";
import { LiveView } from "./routes/LiveView";
import { SettingsPage } from "./routes/SettingsPage";
import { CommandBar } from "./components/CommandBar";
import { TypeTab, OrbitsTab } from "./routes/panels";
import { MatrixTable } from "./components/MatrixTable";
import { useWorld } from "./state/WorldContext";
import { ErrorBanner } from "./components/ErrorBanner";

// CodeMirror is roughly two thirds of the bundle and only one tab needs it,
// so the editor is split out. Everything else is small enough that splitting
// would cost a request without saving anything worth measuring.
const YamlTab = lazy(async () => ({
  default: (await import("./routes/YamlTab")).YamlTab,
}));

const TABS: Array<{ to: string; label: string }> = [
  { to: "/", label: "overview" },
  { to: "/live", label: "live view" },
  { to: "/star", label: "star" },
  { to: "/planet", label: "planet" },
  { to: "/moon", label: "moon" },
  { to: "/envelopes", label: "envelopes" },
  { to: "/orbits", label: "orbits" },
  { to: "/matrix", label: "matrix" },
  { to: "/yaml", label: "yaml" },
  { to: "/settings", label: "settings" },
];

function Shell() {
  const { loading, error } = useSeed();
  const pathname = useRouterState({ select: (s) => s.location.pathname });

  return (
    <WorldProvider>
      <div className="app">
        <nav className="tabbar">
          <span className="brand">shamash</span>
          {TABS.map((tab) => (
            <Link
              key={tab.to}
              to={tab.to}
              className={`tab ${pathname === tab.to ? "active" : ""}`}
            >
              {tab.label}
            </Link>
          ))}
        </nav>
        <CommandBar />
        <main className="content">
          {loading ? (
            <div style={{ color: "var(--fg-dim)" }}>loading the seed world…</div>
          ) : error ? (
            <div className="banner">
              <span className="code">{error.code}</span>
              {error.message}
            </div>
          ) : (
            <Outlet />
          )}
        </main>
        <StatusBar />
      </div>
    </WorldProvider>
  );
}

function MatrixTab() {
  const { entities } = useWorld();
  return (
    <>
      <ErrorBanner />
      <MatrixTable entities={entities} />
    </>
  );
}

const rootRoute = createRootRoute({ component: Shell });

const route = (path: string, component: () => React.ReactNode) =>
  createRoute({ getParentRoute: () => rootRoute, path, component });

const routeTree = rootRoute.addChildren([
  route("/", Overview),
  route("/live", LiveView),
  route("/star", () => <TypeTab types={["Star"]} />),
  route("/planet", () => <TypeTab types={["Planet"]} />),
  route("/moon", () => <TypeTab types={["Moon"]} />),
  route("/envelopes", () => (
    <TypeTab types={["Atmosphere", "Biosphere", "Magnetosphere"]} />
  )),
  route("/orbits", OrbitsTab),
  route("/matrix", MatrixTab),
  route("/yaml", () => (
    <Suspense fallback={<div style={{ color: "var(--fg-dim)" }}>loading editor…</div>}>
      <YamlTab />
    </Suspense>
  )),
  route("/settings", SettingsPage),
]);

export const router = createRouter({ routeTree });

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}

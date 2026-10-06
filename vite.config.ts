import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

// The dev proxy is what keeps CORS out of the development loop entirely: the
// browser only ever talks to :5173, so `settings.cors_origins` matters for a
// deployed build, not for `make dev`.
const API = process.env.SHAMASH_API_URL ?? "http://127.0.0.1:8000";

const dirname = path.dirname(fileURLToPath(import.meta.url));

// Vite's dev server falls back to the main SPA's own index.html for *any*
// unmatched GET, extension or not -- load-bearing for the app's own client
// routes (`/star`, `/planet`, ...) surviving a refresh. `public/docs/` is a
// *second*, separate static site (docsify), and without this it inherits
// that same fallback two different ways: the first request for bare
// `/docs` or `/docs/` (exactly what a property popover's "docs ->" link
// opens) never reaches docsify at all and renders the main app's own
// "Not Found" route instead; and docsify's own *nested*-sidebar lookup
// (`loadSidebar: true` tries `_sidebar.md` in the current directory before
// walking up to the root one) depends on that per-directory probe 404ing
// when absent -- get the main app's index.html back instead, as this
// fallback would otherwise hand it, and docsify renders that raw HTML
// source as the sidebar's own content, having no reason to suspect it
// isn't real markdown. `nginx/default.conf.template` already carries the production
// fix for both (a dedicated `location /docs/ { try_files $uri $uri/ =404;
// }` ahead of its own SPA fallback, so a miss there is a real 404); this is
// that same special-casing for the dev server, which has no equivalent of
// nginx's `try_files`.
function serveDocsIndex(): Plugin {
  const docsRoot = path.resolve(dirname, "public/docs");
  const docsIndex = path.join(docsRoot, "index.html");
  return {
    name: "serve-docs-index",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const url = req.url ?? "";
        if (url !== "/docs" && !url.startsWith("/docs/")) {
          next();
          return;
        }
        if (url === "/docs" || url === "/docs/") {
          res.setHeader("Content-Type", "text/html");
          res.end(fs.readFileSync(docsIndex));
          return;
        }
        // A real file under public/docs/ (css, js, fonts, *.md) -- let
        // Vite's own static middleware serve it, same as always.
        const relative = decodeURIComponent(url.split("?")[0].slice("/docs/".length));
        if (fs.existsSync(path.join(docsRoot, relative))) {
          next();
          return;
        }
        // Doesn't exist -- a genuine 404, not the SPA fallback.
        res.statusCode = 404;
        res.end("Not found");
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), serveDocsIndex()],
  server: {
    port: 5173,
    proxy: {
      "/v1": { target: API, changeOrigin: true },
      "/healthz": { target: API, changeOrigin: true },
      "/openapi.json": { target: API, changeOrigin: true },
    },
  },
});

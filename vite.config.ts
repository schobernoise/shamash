import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const API = process.env.SHAMASH_API_URL ?? "http://127.0.0.1:8000";

const dirname = path.dirname(fileURLToPath(import.meta.url));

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
        const relative = decodeURIComponent(url.split("?")[0].slice("/docs/".length));
        if (fs.existsSync(path.join(docsRoot, relative))) {
          next();
          return;
        }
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

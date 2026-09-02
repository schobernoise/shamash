import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The dev proxy is what keeps CORS out of the development loop entirely: the
// browser only ever talks to :5173, so `settings.cors_origins` matters for a
// deployed build, not for `make ui-dev`.
const API = process.env.SHAMASH_API_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/v1": { target: API, changeOrigin: true },
      "/healthz": { target: API, changeOrigin: true },
      "/openapi.json": { target: API, changeOrigin: true },
    },
  },
});

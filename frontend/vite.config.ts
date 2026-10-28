import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";

const FORWARDED_PATH_PREFIXES = ["/api", "/id", "/git"] as const;
const DEFAULT_DEVELOPMENT_SERVER_URL = "http://127.0.0.1:8000";

// In development the browser talks only to Vite, the one origin of app and API (Q-35). Vite
// forwards `/api/*`, the public IRIs `/id/*` and the hosted workspaces' Git endpoint `/git/*`
// (a connector's sync) to the DMW server as they are, so no CORS set-up is needed (see README,
// "Configuration"). WebSockets are forwarded too; the server
// checks their Origin against threads.live_updates.allowed_origins.
export default defineConfig(({ mode }) => {
  const environment = loadEnv(mode, process.cwd(), "DMW_");
  const developmentServerUrl = environment["DMW_DEV_SERVER_URL"] ?? DEFAULT_DEVELOPMENT_SERVER_URL;

  return {
    plugins: [react()],
    envPrefix: "VITE_DMW_",
    server: {
      host: "127.0.0.1",
      port: 5173,
      strictPort: true,
      proxy: Object.fromEntries(
        FORWARDED_PATH_PREFIXES.map((prefix) => [prefix, { target: developmentServerUrl, changeOrigin: true, ws: true }]),
      ),
    },
    preview: { host: "127.0.0.1", port: 4173, strictPort: true },
    build: { outDir: "dist", sourcemap: true },
    test: {
      environment: "node",
      include: ["src/**/*.test.ts", "scripts/**/*.test.mjs"],
      // Vitest's default cache sits at the workspace root Vite finds, a folder above the checkout that every checkout shares.
      fsModuleCachePath: "node_modules/.vitest-cache",
      // The worker budget for local checks (CHECK_WORKERS, justfile); unset, Vitest takes every CPU.
      ...(environment["CHECK_WORKERS"] ? { maxWorkers: environment["CHECK_WORKERS"] } : {}),
    },
  };
});

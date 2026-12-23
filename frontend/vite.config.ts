import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
import { loadEnv, type Plugin } from "vite";
import { defineConfig } from "vitest/config";

// `/connector/` with its slash: the app's own `/connectors/…` pages stay the app's.
const FORWARDED_PATH_PREFIXES = ["/api", "/id", "/git", "/connector/"] as const;
const DEFAULT_DEVELOPMENT_SERVER_URL = "http://127.0.0.1:8000";

/**
 * Each build's id, also written to `build.json` beside `index.html`, so a tab left open across
 * an update can tell it runs an older build and offer a reload (F89, `src/serverStatus/appBuild.ts`).
 */
function buildStamp(buildId: string): Plugin {
  return {
    name: "dmw-build-stamp",
    apply: "build",
    generateBundle() {
      this.emitFile({ type: "asset", fileName: "build.json", source: `${JSON.stringify({ build: buildId })}\n` });
    },
  };
}

// In development the browser talks only to Vite, the one origin of app and API (Q-35). Vite
// forwards `/api/*`, the public IRIs `/id/*` and the hosted workspaces' Git endpoint `/git/*`
// (a connector's sync) to the DMW server as they are, so no CORS set-up is needed (see README,
// "Configuration"). WebSockets are forwarded too; the server
// checks their Origin against threads.live_updates.allowed_origins.
export default defineConfig(({ command, mode }) => {
  const environment = loadEnv(mode, process.cwd(), "DMW_");
  const developmentServerUrl = environment["DMW_DEV_SERVER_URL"] ?? DEFAULT_DEVELOPMENT_SERVER_URL;
  const buildId = command === "build" ? new Date().toISOString() : "";

  return {
    plugins: [react(), buildStamp(buildId)],
    envPrefix: "VITE_DMW_",
    define: { "import.meta.env.VITE_DMW_BUILD": JSON.stringify(buildId) },
    server: {
      host: "127.0.0.1",
      port: 5173,
      strictPort: true,
      proxy: Object.fromEntries(
        FORWARDED_PATH_PREFIXES.map((prefix) => [
          prefix,
          { target: developmentServerUrl, changeOrigin: true, ws: true },
        ]),
      ),
    },
    preview: { host: "127.0.0.1", port: 4173, strictPort: true },
    build: { outDir: "dist", sourcemap: true },
    test: {
      environment: "node",
      setupFiles: ["./src/testBrowserSetup.ts", "./src/app/regestHostTestSetup.ts"],
      include: ["src/**/*.test.ts", "scripts/**/*.test.mjs"],
      // The shared regest view's own tests (vendor/regest-view) import their app's host by this name: here, DMW's.
      alias: { "regest-view-host": fileURLToPath(new URL("./src/app/regestHost.tsx", import.meta.url)) },
      // No persistent module cache: its key doesn't cover the files an import.meta.glob finds
      // (localeResources.ts, helpContent.ts), so an added or removed locale or help file went
      // unseen until the cache was deleted (28 Oct, TermDetailCard.test.ts).
      fsModuleCache: false,
      // The worker budget for local checks (CHECK_WORKERS, justfile); unset, Vitest takes every CPU.
      // Read from the process: loadEnv above keeps only DMW_ variables, so it never had it.
      ...(process.env["CHECK_WORKERS"] ? { maxWorkers: process.env["CHECK_WORKERS"] } : {}),
    },
  };
});

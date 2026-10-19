import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";

const DEVELOPMENT_API_PREFIX = "/api";
const DEFAULT_DEVELOPMENT_SERVER_URL = "http://127.0.0.1:8000";

// In development the browser talks only to Vite. Vite forwards `/api/*` to the DMW server
// and strips the prefix, so no CORS set-up is needed (see README, "Configuration"). WebSockets
// are forwarded too; the server checks their Origin against threads.live_updates.allowed_origins.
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
      proxy: {
        [DEVELOPMENT_API_PREFIX]: {
          target: developmentServerUrl,
          changeOrigin: true,
          ws: true,
          rewrite: (path) => path.slice(DEVELOPMENT_API_PREFIX.length) || "/",
        },
      },
    },
    preview: { host: "127.0.0.1", port: 4173, strictPort: true },
    build: { outDir: "dist", sourcemap: true },
    test: {
      environment: "node",
      include: ["src/**/*.test.ts"],
    },
  };
});

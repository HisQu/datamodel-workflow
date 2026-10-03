import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const apiTarget = process.env.DMW_API_PROXY_TARGET ?? "http://127.0.0.1:8013";

export default defineConfig({
  envDir: false,
  plugins: [react(), tailwindcss()],
  server: {
    port: 3013,
    strictPort: true,
    proxy: {
      "/api": apiTarget,
      "/auth": apiTarget,
    },
  },
  test: { environment: "jsdom", globals: true, setupFiles: ["./src/testSetup.ts"] },
});

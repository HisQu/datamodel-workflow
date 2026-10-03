import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 3013,
    strictPort: true,
    proxy: {
      "/api": "http://127.0.0.1:8012",
      "/auth": "http://127.0.0.1:8012",
    },
  },
  test: { environment: "jsdom", globals: true, setupFiles: ["./src/testSetup.ts"] },
});

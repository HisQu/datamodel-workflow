import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["test/**/*.test.ts"],
    environment: "node",
    testTimeout: 15_000,
    restoreMocks: true,
    setupFiles: ["test/support/setup.ts"],
    // The pinned GTA, installed once for the API-route tests (ADR-0020).
    globalSetup: ["test/support/gtaGlobalSetup.ts"],
    hookTimeout: 600_000,
  },
});

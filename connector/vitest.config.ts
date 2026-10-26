import path from "node:path";

import { defineConfig } from "vitest/config";

// Vitest keeps its module cache at the workspace root Vite finds, and a package.json with
// workspaces above the checkout would make every checkout below share one: keep it here.
const VITEST_MODULE_CACHE = path.join(import.meta.dirname, "node_modules", ".vitest-cache");

export default defineConfig({
  test: {
    fsModuleCachePath: VITEST_MODULE_CACHE,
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

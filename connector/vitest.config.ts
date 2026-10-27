import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["test/**/*.test.ts"],
    environment: "node",
    // Vitest's default cache sits at the workspace root Vite finds, a folder above the checkout that every checkout shares.
    fsModuleCachePath: "node_modules/.vitest-cache",
    // The worker budget for local checks (CHECK_WORKERS, justfile); unset, Vitest takes every CPU.
    ...(process.env["CHECK_WORKERS"]
      ? { maxWorkers: process.env["CHECK_WORKERS"] }
      : {}),
    testTimeout: 15_000,
    restoreMocks: true,
    setupFiles: ["test/support/setup.ts"],
    // The pinned GTA, installed once for the API-route tests (ADR-0020).
    globalSetup: ["test/support/gtaGlobalSetup.ts"],
    hookTimeout: 600_000,
  },
});

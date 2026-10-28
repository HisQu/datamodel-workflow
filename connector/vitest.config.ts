import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["test/**/*.test.ts"],
    environment: "node",
    // No persistent module cache, as in the web app (frontend/vite.config.ts): it saved 5 s of
    // 221 warm and cost 19 s cold (28 Oct, full suite at 2 workers), and its key misses files an
    // import.meta.glob would find.
    fsModuleCache: false,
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

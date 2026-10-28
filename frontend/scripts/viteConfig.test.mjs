import { afterEach, describe, expect, it, vi } from "vitest";
import viteConfig from "../vite.config.ts";

const testOptions = () => viteConfig({ command: "serve", mode: "test", isSsrBuild: false, isPreview: false }).test;

describe("the web tests' worker budget", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("takes CHECK_WORKERS from the process, as the check recipes set it", () => {
    // Spec: justfile, `workers`: "CHECK_WORKERS=2 caps … both Vitest configs". Vite's loadEnv keeps
    // only DMW_ variables, so the cap never reached Vitest (29 Oct, every CPU taken beside a gate).
    vi.stubEnv("CHECK_WORKERS", "2");
    expect(testOptions().maxWorkers).toBe("2");
  });

  it("leaves Vitest its default when CHECK_WORKERS is unset", () => {
    vi.stubEnv("CHECK_WORKERS", undefined);
    expect(testOptions()).not.toHaveProperty("maxWorkers");
  });
});

// @vitest-environment node
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { resolveConfig } from "vite";
import { afterEach, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

it("defaults both proxies to the isolated demo and ignores private dotenv files", async () => {
  vi.stubEnv("DMW_API_PROXY_TARGET", undefined);
  vi.stubEnv("VITE_PRIVATE_SECRET", undefined);
  vi.resetModules();
  const { default: config } = await import("./vite.config");
  const root = await mkdtemp(join(tmpdir(), "dmw-vite-config-"));
  try {
    await writeFile(join(root, ".env"), "VITE_PRIVATE_SECRET=must-not-load\n");
    await writeFile(join(root, ".env.local"), "VITE_PRIVATE_SECRET=also-private\n");
    const resolved = await resolveConfig({ ...config, root, configFile: false, plugins: [] }, "serve");
    expect(resolved.envDir).toBe(false);
    expect(resolved.env.VITE_PRIVATE_SECRET).toBeUndefined();
    expect(resolved.server.proxy).toEqual({
      "/api": "http://127.0.0.1:8013",
      "/auth": "http://127.0.0.1:8013",
    });
    expect(resolved.server.strictPort).toBe(true);
  } finally {
    await rm(root, { recursive: true, force: true });
  }
});

it("uses an explicit process proxy target for both API and authentication", async () => {
  vi.stubEnv("DMW_API_PROXY_TARGET", "http://127.0.0.1:8012");
  vi.resetModules();
  const { default: config } = await import("./vite.config");
  expect(config.server?.proxy).toEqual({
    "/api": "http://127.0.0.1:8012",
    "/auth": "http://127.0.0.1:8012",
  });
});

import path from "node:path";
import { fileURLToPath } from "node:url";

import { expect, it, vi } from "vitest";

import type { GtaRouteConfig } from "../../src/gta/gtaContract.js";
import { GtaCancelledError, GtaSidecar } from "../../src/gta/gtaSidecar.js";
import { silentLogger } from "../../src/logging/logger.js";
import * as processes from "../../src/childProcess/processTree.js";
import { defaultConfiguration } from "../support/gtaTestInstallation.js";
import { eventually, temporaryDirectory } from "../support/fixtures.js";

function fakeSidecar(routes: () => Promise<GtaRouteConfig[]> = () => Promise.resolve([]), stallRefresh = false): { gta: GtaSidecar; requests: string[] } {
  const spawn = processes.spawnProcessTree;
  const requests: string[] = [];
  vi.spyOn(processes, "spawnProcessTree").mockImplementation((launch) => {
    const child = spawn({ ...launch, command: process.execPath, args: [fileURLToPath(new URL("../fakes/stalledGta.mjs", import.meta.url)), ...(stallRefresh ? ["--stall-refresh"] : [])] });
    const write = child.stdin.write.bind(child.stdin);
    vi.spyOn(child.stdin, "write").mockImplementation((chunk: unknown) => {
      requests.push(String(chunk));
      return write(String(chunk));
    });
    return child;
  });
  return { requests, gta: new GtaSidecar({
    gta: { ...defaultConfiguration.gta, restart_initial_delay_milliseconds: 10, request_timeout_seconds: 0.1 },
    cacheDirectory: path.join(temporaryDirectory("gta-failure"), "cache"),
    install: () => Promise.resolve({ interpreter: process.execPath, environmentDigest: "fake" }),
    routes, connectorVersion: "test", logger: silentLogger,
    cancellationGraceMilliseconds: 20,
  }) };
}

it("settles a stalled completion on abort, sends cancel, and restarts without replay", async () => {
  const { gta, requests } = fakeSidecar();
  try {
    await gta.routesStatus();
    const pid = gta.processId;
    const abort = new AbortController();
    const completion = gta.stream("fake", { provider: "mock", model: "fake", messages: [{ role: "user", content: "fictional" }] }, () => undefined, abort.signal);
    const rejected = expect(completion).rejects.toBeInstanceOf(GtaCancelledError);
    await eventually(() => requests.some((line) => line.includes("completion.stream")));
    abort.abort();
    await rejected;
    expect(requests.some((line) => line.includes("completion.cancel"))).toBe(true);
    await eventually(() => gta.state === "ready" && gta.processId !== pid);
    expect(requests.filter((line) => line.includes("completion.stream"))).toHaveLength(1);
    await expect(gta.routesStatus()).resolves.toEqual([]);
  } finally {
    await gta.stop();
  }
});

it("recovers after a transient route read failure without marking it fresh", async () => {
  const routes = vi.fn<() => Promise<GtaRouteConfig[]>>().mockResolvedValue([]);
  const { gta } = fakeSidecar(routes);
  try {
    await gta.routesStatus();
    vi.spyOn(Date, "now").mockReturnValue(Date.now() + 11_000);
    routes.mockRejectedValueOnce(new Error("transient read failure"));
    await expect(gta.routesStatus()).rejects.toThrow("transient read failure");
    await expect(gta.routesStatus()).resolves.toEqual([]);
    expect(routes).toHaveBeenCalledTimes(3);
  } finally {
    await gta.stop();
  }
});

it("bounds route reinitialization and permits a later refresh", async () => {
  const routes = vi.fn<() => Promise<GtaRouteConfig[]>>().mockResolvedValue([]);
  const { gta } = fakeSidecar(routes, true);
  try {
    await gta.routesStatus();
    vi.spyOn(Date, "now").mockReturnValue(Date.now() + 11_000);
    routes.mockResolvedValueOnce([{ id: "changed", provider: "openai" }]);
    await expect(gta.routesStatus()).rejects.toThrow("route refresh in time");
    await expect(gta.routesStatus()).resolves.toEqual([]);
    expect(routes).toHaveBeenCalledTimes(3);
  } finally {
    await gta.stop();
  }
});

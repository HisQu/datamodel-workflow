import path from "node:path";
import { fileURLToPath } from "node:url";

import { expect, it, vi } from "vitest";

import { GtaCancelledError, GtaSidecar } from "../../src/gta/gtaSidecar.js";
import { silentLogger } from "../../src/logging/logger.js";
import * as processes from "../../src/process/processTree.js";
import { defaultConfiguration } from "../support/gtaTestInstallation.js";
import { eventually, temporaryDirectory } from "../support/fixtures.js";

function fakeSidecar(): { gta: GtaSidecar; requests: string[] } {
  const spawn = processes.spawnProcessTree;
  const requests: string[] = [];
  vi.spyOn(processes, "spawnProcessTree").mockImplementation((launch) => {
    const child = spawn({ ...launch, command: process.execPath, args: [fileURLToPath(new URL("../fakes/stalledGta.mjs", import.meta.url))] });
    const write = child.stdin.write.bind(child.stdin);
    vi.spyOn(child.stdin, "write").mockImplementation((chunk: unknown) => {
      requests.push(String(chunk));
      return write(String(chunk));
    });
    return child;
  });
  return { requests, gta: new GtaSidecar({
    gta: { ...defaultConfiguration.gta, restart_initial_delay_milliseconds: 10 },
    cacheDirectory: path.join(temporaryDirectory("gta-failure"), "cache"),
    install: () => Promise.resolve({ interpreter: process.execPath, environmentDigest: "fake" }),
    routes: () => Promise.resolve([]), connectorVersion: "test", logger: silentLogger,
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

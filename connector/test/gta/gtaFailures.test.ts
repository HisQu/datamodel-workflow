import path from "node:path";
import { fileURLToPath } from "node:url";

import { expect, it, vi } from "vitest";

import type { GtaRouteConfig } from "../../src/gta/gtaContract.js";
import { GtaCancelledError, GtaSidecar } from "../../src/gta/gtaSidecar.js";
import { silentLogger, StructuredLogger } from "../../src/logging/logger.js";
import { JsonRpcError } from "../../src/gta/jsonRpcConnection.js";
import { ToolSetupFailure } from "../../src/tools/python/pythonEnvironments.js";
import { gtaProblemOf } from "../../src/routes/apiKey/apiFailures.js";
import * as processes from "../../src/childProcess/processTree.js";
import { defaultConfiguration } from "../support/gtaTestInstallation.js";
import { eventually, temporaryDirectory } from "../support/fixtures.js";

/** Success-only tests: a reply under full-suite load may take seconds, and nothing there should time out. */
const generousRequestTimeoutSeconds = 30;

interface FakeSidecarOptions {
  readonly routes?: () => Promise<GtaRouteConfig[]>;
  /** The fake answers no initialize after the first, so a route refresh can only time out. */
  readonly stallRefresh?: boolean;
  readonly requestTimeoutSeconds?: number;
  /** How late the fake answers `routes.status`. */
  readonly replyDelayMilliseconds?: number;
}

function fakeSidecar({ routes = () => Promise.resolve([]), stallRefresh = false, requestTimeoutSeconds = generousRequestTimeoutSeconds, replyDelayMilliseconds = 0 }: FakeSidecarOptions = {}): { gta: GtaSidecar; requests: string[] } {
  const spawn = processes.spawnProcessTree;
  const requests: string[] = [];
  vi.spyOn(processes, "spawnProcessTree").mockImplementation((launch) => {
    const child = spawn({ ...launch, command: process.execPath, args: [fileURLToPath(new URL("../fakes/stalledGta.mjs", import.meta.url)), ...(stallRefresh ? ["--stall-refresh"] : []), `--reply-delay=${String(replyDelayMilliseconds)}`] });
    const write = child.stdin.write.bind(child.stdin);
    vi.spyOn(child.stdin, "write").mockImplementation((chunk: unknown) => {
      requests.push(String(chunk));
      return write(String(chunk));
    });
    return child;
  });
  return { requests, gta: new GtaSidecar({
    gta: { ...defaultConfiguration.gta, restart_initial_delay_milliseconds: 10, request_timeout_seconds: requestTimeoutSeconds },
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
  const { gta } = fakeSidecar({ routes });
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
  // The stalled refresh must time out, so this bound stays short; it is still twenty times
  // the 0.1 s that the test's successful replies once had to beat.
  const { gta } = fakeSidecar({ routes, stallRefresh: true, requestTimeoutSeconds: 2 });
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

it("waits for a slow but answering GTA instead of failing it", async () => {
  // A reply that takes 300 ms, as on a loaded PC: the 0.1 s bound these tests once used failed it.
  const { gta } = fakeSidecar({ replyDelayMilliseconds: 300 });
  try {
    await expect(gta.routesStatus()).resolves.toEqual([]);
  } finally {
    await gta.stop();
  }
});

it("reads a key stored during a route read that was already under way (W-06, Sol L1)", async () => {
  let reads = 0;
  let release: (() => void) | null = null;
  // The second read waits until released, as a slow keychain does; every other read answers at once.
  const routes = () => {
    reads += 1;
    if (reads !== 2) return Promise.resolve([]);
    return new Promise<GtaRouteConfig[]>((resolve) => { release = () => { resolve([]); }; });
  };
  const { gta } = fakeSidecar({ routes });
  try {
    await gta.routesStatus(); // read 1, at start
    gta.keysChanged();
    const first = gta.routesStatus(); // read 2, held
    await eventually(() => release !== null);
    gta.keysChanged(); // a second key is stored while read 2 is under way
    (release as (() => void) | null)?.();
    await first;
    await gta.routesStatus();
    expect(reads).toBe(3); // read 2 began before the second key: it is read again
  } finally {
    await gta.stop();
  }
});

// Spec: D-4 of the connector-setup draft (15 Nov 09:41): a Run and the PC's page are told DMW's words for GTA's
// failure; another program's text (an installer's, the system's) stays in the PC's log, and GTA's code is relayed
// only as a code GTA publishes.
it.each([
  ["an installer's error", new Error("spawn C:\\Users\\Fictional\\gta\\python.exe ENOENT"), "GTA could not be started on this PC; the connector's log says why."],
  ["a setup failure", new ToolSetupFailure("uv does not start on this PC, and DMW pins no uv for this system.", null, "uv (C:\\Fictional\\uv.exe) does not start."), "GTA could not be started: uv does not start on this PC, and DMW pins no uv for this system."],
])("tells a turn DMW's words when GTA can't start for %s, and keeps the program's text for the log", async (_case, cause, detail) => {
  const lines: string[] = [];
  const gta = new GtaSidecar({
    gta: { ...defaultConfiguration.gta, restart_initial_delay_milliseconds: 10 },
    cacheDirectory: path.join(temporaryDirectory("gta-start-failure"), "cache"),
    install: () => Promise.reject(cause),
    routes: () => Promise.resolve([]), connectorVersion: "test", logger: new StructuredLogger({ write: (line) => lines.push(line) }),
    cancellationGraceMilliseconds: 20,
  });
  try {
    const failure = await gta.routesStatus().then(() => null, (error: unknown) => error);
    expect(gtaProblemOf(failure)).toEqual({ code: "agent_unavailable", detail, details: {} });
    expect(lines.some((line) => line.includes("gta_start_failed") && line.includes("Fictional"))).toBe(true);
  } finally {
    await gta.stop();
  }
});

it("relays GTA's code only when it is one GTA publishes", () => {
  const failed = (gtaCode: string) => gtaProblemOf(new JsonRpcError(-32000, "fictional", { gta_code: gtaCode })).details["gta_code"];
  expect(failed("provider_timeout")).toBe("provider_timeout");
  for (const unpublished of ["Bearer abc", "dmwm_fictional0123456789", "unsupported_feature"]) expect(failed(unpublished)).toBeNull();
});

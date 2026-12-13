import { afterEach, expect, it, vi } from "vitest";

import { ConnectorEndingError, liveProcessTreeCount, spawnProcessTree, type PipedChildProcess } from "../../src/childProcess/processTree.js";
import { silentLogger } from "../../src/logging/logger.js";
import { boundedEnd, stopDeadlineMilliseconds } from "../../src/runtime/boundedEnd.js";
import { eventually } from "../support/fixtures.js";

/**
 * A hung adapter, as on 26 Nov: it ignores the end of its input and keeps a child of its own
 * running. It prints that child's PID.
 */
function hungAdapterWithChild(): PipedChildProcess {
  const grandchild = "setInterval(() => undefined, 1000)";
  const adapter = `
    const { spawn } = require("node:child_process");
    const child = spawn(process.execPath, ["-e", ${JSON.stringify(grandchild)}], { stdio: "ignore" });
    process.stdout.write(String(child.pid) + "\\n");
    process.stdin.on("end", () => undefined);
    setInterval(() => undefined, 1000);
  `;
  return spawnProcessTree({ command: process.execPath, args: ["-e", adapter], cwd: process.cwd(), environment: process.env });
}

async function grandchildPid(adapter: PipedChildProcess): Promise<number> {
  return await new Promise((resolve) => { adapter.stdout.once("data", (chunk: Buffer) => { resolve(Number(chunk.toString("utf8").trim())); }); });
}

function runs(pid: number): boolean {
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
}

afterEach(() => { vi.useRealTimers(); });

// Spec: E1 (26 Nov: Quit left `run --tray` and a hung adapter running): a stopped connector
// that does not end in time kills every program it started, with their children, and exits,
// within the tray's 10 s.
it("kills a hung adapter's whole tree and exits once the stop is overdue", async () => {
  expect(stopDeadlineMilliseconds).toBeLessThan(10_000);
  const exit = vi.fn();
  const end = boundedEnd(silentLogger, exit);
  const adapter = hungAdapterWithChild();
  const grandchild = await grandchildPid(adapter);
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  end.start();
  await vi.advanceTimersByTimeAsync(stopDeadlineMilliseconds - 1);
  expect(exit).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(1);
  vi.useRealTimers();
  await eventually(() => exit.mock.calls.length > 0, 10_000);
  expect(exit).toHaveBeenCalledWith(0);
  expect(adapter.exitCode !== null || adapter.signalCode !== null).toBe(true);
  // A killed process answers a signal probe until the system has reaped it.
  await eventually(() => !runs(grandchild));
  expect(liveProcessTreeCount()).toBe(0);
}, 20_000);

// Spec: E1: a probe's adapter the run does not wait for ends with the run; the process is not
// made to exit then, it ends by itself.
it("ends programs nothing waited for once the run ended, without exiting", async () => {
  const exit = vi.fn();
  const end = boundedEnd(silentLogger, exit);
  const adapter = hungAdapterWithChild();
  const grandchild = await grandchildPid(adapter);
  await end.finished();
  expect(adapter.exitCode !== null || adapter.signalCode !== null).toBe(true);
  await eventually(() => !runs(grandchild));
  expect(exit).not.toHaveBeenCalled();
}, 20_000);

// Spec: E1, Sol r1: an hourly probe that goes on after the end starts no adapter the last sweep
// never saw; a new run may start programs again.
it("starts no program once the run ended, until a new run begins", async () => {
  await boundedEnd(silentLogger, vi.fn()).finished();
  expect(() => hungAdapterWithChild()).toThrow(ConnectorEndingError);
  const nextRun = boundedEnd(silentLogger, vi.fn());
  const adapter = hungAdapterWithChild();
  await nextRun.finished();
  expect(adapter.exitCode !== null || adapter.signalCode !== null).toBe(true);
}, 20_000);

// Spec: E1, Sol r1: a log that cannot be written (a full disk) never keeps the end from killing.
it("kills and exits when the overdue log line cannot be written", async () => {
  const failingLogger: typeof silentLogger = { ...silentLogger, log: () => { throw new Error("ENOSPC: fictional full disk"); } };
  const exit = vi.fn();
  const end = boundedEnd(failingLogger, exit);
  const adapter = hungAdapterWithChild();
  await grandchildPid(adapter);
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  end.start();
  await vi.advanceTimersByTimeAsync(stopDeadlineMilliseconds);
  vi.useRealTimers();
  await eventually(() => exit.mock.calls.length > 0, 10_000);
  expect(adapter.exitCode !== null || adapter.signalCode !== null).toBe(true);
}, 20_000);

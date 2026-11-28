import { afterEach, expect, it, vi } from "vitest";

import { liveProcessTreeCount, spawnProcessTree, type PipedChildProcess } from "../../src/childProcess/processTree.js";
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
  const adapter = hungAdapterWithChild();
  const grandchild = await grandchildPid(adapter);
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  const exit = vi.fn();
  const end = boundedEnd(silentLogger, exit);
  end.start();
  await vi.advanceTimersByTimeAsync(stopDeadlineMilliseconds - 1);
  expect(exit).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(1);
  vi.useRealTimers();
  await eventually(() => exit.mock.calls.length > 0, 10_000);
  expect(exit).toHaveBeenCalledWith(0);
  expect(adapter.exitCode !== null || adapter.signalCode !== null).toBe(true);
  expect(runs(grandchild)).toBe(false);
  expect(liveProcessTreeCount()).toBe(0);
}, 20_000);

// Spec: E1: a probe's adapter the run does not wait for ends with the run; the process is not
// made to exit then, it ends by itself.
it("ends programs nothing waited for once the run ended, without exiting", async () => {
  const adapter = hungAdapterWithChild();
  const grandchild = await grandchildPid(adapter);
  const exit = vi.fn();
  await boundedEnd(silentLogger, exit).finished();
  expect(adapter.exitCode !== null || adapter.signalCode !== null).toBe(true);
  await eventually(() => !runs(grandchild));
  expect(exit).not.toHaveBeenCalled();
}, 20_000);

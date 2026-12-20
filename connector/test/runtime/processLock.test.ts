import { spawn, type ChildProcess } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

import { afterEach, expect, it } from "vitest";

import { ConnectorAlreadyRunningError, ProcessLock } from "../../src/runtime/processLock.js";
import { required, temporaryDirectory } from "../support/fixtures.js";

const started: ChildProcess[] = [];
afterEach(() => {
  for (const child of started.splice(0)) child.kill();
});

/** A process of this test's own that runs another program than a connector. */
function otherProgram(): ChildProcess {
  const child = process.platform === "win32"
    ? spawn("ping", ["-n", "60", "127.0.0.1"], { stdio: "ignore", windowsHide: true })
    : spawn("sleep", ["60"], { stdio: "ignore" });
  started.push(child);
  return child;
}

function lockHeldBy(processId: number): string {
  const directory = temporaryDirectory("process-lock");
  fs.writeFileSync(path.join(directory, "connector.lock"), String(processId));
  return directory;
}

it("keeps a lock whose process runs a connector", () => {
  expect(() => ProcessLock.acquire(lockHeldBy(process.pid))).toThrow(ConnectorAlreadyRunningError);
});

// #294: a connector ended by force leaves its lock behind, and its ID may run another program by now.
it("takes a lock whose process ID now runs another program", () => {
  const directory = lockHeldBy(required(otherProgram().pid, "pid"));

  const lock = ProcessLock.acquire(directory);

  expect(fs.readFileSync(path.join(directory, "connector.lock"), "utf8")).toBe(String(process.pid));
  lock.release();
});

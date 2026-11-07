import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { ProcessLock } from "../../src/runtime/processLock.js";
import { temporaryDirectory } from "../support/fixtures.js";

describe("one connector process per server (connector-protocol.md \"Authentication\" 5)", () => {
  // Spec (lead, 7 Nov, from P7's finding at processLock.ts:20-46): a lock left by a connector
  // that ended, whose process ID now belongs to another live process (after a restart), is no
  // running connector: it blocks neither `run` nor `forget` nor `pair`.
  it("starts over a leftover connector.lock whose process ID is alive but holds nothing", () => {
    const directory = temporaryDirectory("process-lock-leftover");
    const unrelated = spawn(process.execPath, ["-e", "setInterval(() => {}, 60000)"], { stdio: "ignore" });
    try {
      // What a connector that crashed leaves behind, with an ID the system gave out again.
      fs.writeFileSync(path.join(directory, "connector.lock"), String(unrelated.pid));
      expect(ProcessLock.holder(directory)).toBeNull();
      const lock = ProcessLock.acquire(directory);
      expect(ProcessLock.holder(directory)).toBe(process.pid);
      lock.release();
      expect(ProcessLock.holder(directory)).toBeNull();
    } finally {
      unrelated.kill();
    }
  });
});

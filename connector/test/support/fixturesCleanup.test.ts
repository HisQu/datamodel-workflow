import { spawnSync } from "node:child_process";
import fs from "node:fs";
import { fileURLToPath } from "node:url";

import { expect, it } from "vitest";

import { temporaryDirectory } from "./fixtures.js";

// Spec: the cleanup brief requires each test's existing folders removed after its body,
// including when the runner reports that body as failed.
const probe = process.env["DMW_CLEANUP_PROBE"];
if (probe) {
  it("cleanup child", ({ onTestFinished }) => {
    const directory = temporaryDirectory("cleanup-child");
    fs.writeFileSync(probe, `${directory}\n${String(fs.existsSync(directory))}\n`);
    onTestFinished(() => { fs.appendFileSync(probe, String(fs.existsSync(directory))); });
    if (process.env["DMW_CLEANUP_FAIL"] === "yes") throw new Error("intentional cleanup failure");
  });
} else {
  it.each(["normal", "failed"])("removes folders after a %s test body", (outcome) => {
    const record = `${temporaryDirectory("cleanup-parent")}/probe.txt`;
    const child = spawnSync(process.execPath, [
      fileURLToPath(new URL("../../node_modules/vitest/vitest.mjs", import.meta.url)),
      "run", fileURLToPath(import.meta.url), "--project", "unit", "--maxWorkers", "1", "--pool", "threads",
    ], {
      env: { ...process.env, DMW_CLEANUP_PROBE: record, DMW_CLEANUP_FAIL: outcome === "failed" ? "yes" : "no" },
      encoding: "utf8", windowsHide: true, timeout: 30_000,
    });
    expect(child.error).toBeUndefined();
    expect(child.status, child.stdout + child.stderr).toBe(outcome === "failed" ? 1 : 0);
    if (outcome === "failed") expect(child.stdout + child.stderr).toContain("intentional cleanup failure");
    const [directory, existed, remains] = fs.readFileSync(record, "utf8").split("\n");
    expect([existed, remains]).toEqual(["true", "false"]);
    expect(fs.existsSync(directory ?? "")).toBe(false);
  }, 40_000);
}

import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { addressIn, disposableOrigin } from "./disposableTarget.mjs";

const DRIVER = fileURLToPath(new URL("./sandbox/drive.ts", import.meta.url));
const SANDBOX = "http://127.0.0.1:5173";

// Spec for all: F144 (Johannes, 2 Nov 2026), "the autoamted sandbox tests need to make sure they
// don't actuallyconnect to the productio ndatabase or clutter anything. i would like that
// neforced": walks and browser checks run against a DMW on this PC (a sandbox, the dev server, or
// a deploy rehearsal reached through `fleet forward`), never against a deployed server.
describe("the target of a walk or a browser check (F144)", () => {
  it("is a DMW on this PC", () => {
    for (const origin of [SANDBOX, "http://localhost:8080", "https://localhost:18443", "http://[::1]:8000", "http://127.0.0.2:9000"]) {
      expect(disposableOrigin(origin)).toBe(origin);
    }
    expect(disposableOrigin(`${SANDBOX}/`)).toBe(SANDBOX);
  });

  it("is never a server elsewhere, production among them, nor anything but a plain origin", () => {
    for (const given of ["https://dmw.example.org", "http://10.0.0.5:8000", "http://127.0.0.1.example.org", "http://user@127.0.0.1:5173", "file:///tmp/x", `${SANDBOX}/app`, "not an origin"]) {
      expect(() => disposableOrigin(given), given).toThrow(/F144/);
    }
  });

  it("keeps a walk's goto on its origin", () => {
    expect(addressIn(SANDBOX, "/threads?project=texts")).toBe(`${SANDBOX}/threads?project=texts`);
    for (const escape of ["//dmw.example.org/threads", "https://dmw.example.org/", ":@dmw.example.org/", "@dmw.example.org", "threads", "/\\dmw.example.org/"]) {
      expect(() => addressIn(SANDBOX, escape), escape).toThrow(/F144/);
    }
  });

  it("refuses a walk aimed at a server elsewhere before any browser starts", () => {
    // Spec: the orchestrator's acceptance for F144, "a walk aimed at production is refused".
    const folder = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-f144-walk-"));
    try {
      const walk = path.join(folder, "walk.json");
      const accounts = path.join(folder, "accounts.json");
      const out = path.join(folder, "out");
      fs.writeFileSync(walk, JSON.stringify({ seed: "rg-texts", segments: [{ as: "nobody", actions: [{ goto: "/" }] }] }));
      fs.writeFileSync(accounts, "{}");
      const run = spawnSync(process.execPath, [DRIVER, walk, "--origin", "https://dmw.example.org", "--accounts", accounts, "--out", out], { encoding: "utf8", timeout: 60000 });
      expect(run.status).not.toBe(0);
      expect(run.stderr).toMatch(/F144/);
      expect(fs.existsSync(path.join(out, "walk.json"))).toBe(false);
    } finally {
      fs.rmSync(folder, { recursive: true, force: true });
    }
  });
});

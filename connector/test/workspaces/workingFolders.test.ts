import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import { afterEach, describe, expect, it, vi } from "vitest";

import { releaseWorkingFolder } from "../../src/workspaces/workingFolders.js";

describe("releasing a session's working folder (CN-8)", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("deletes a temporary folder", () => {
    const folder = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-session-"));
    releaseWorkingFolder({ path: folder, temporary: true });
    expect(fs.existsSync(folder)).toBe(false);
  });

  it("does not fail when the folder is still held, as an exited agent's folder can be on Windows", () => {
    const held = Object.assign(new Error("EPERM, Permission denied"), { code: "EPERM" });
    vi.spyOn(fs, "rmSync").mockImplementation(() => {
      throw held;
    });
    expect(() => {
      releaseWorkingFolder({ path: path.join(os.tmpdir(), "dmw-session-held"), temporary: true });
    }).not.toThrow();
  });

  it("leaves a workspace folder alone", () => {
    const remove = vi.spyOn(fs, "rmSync");
    releaseWorkingFolder({ path: os.tmpdir(), temporary: false });
    expect(remove).not.toHaveBeenCalled();
  });
});

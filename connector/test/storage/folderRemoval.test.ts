import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { removeFolder, removeLeftoverFolders } from "../../src/storage/folderRemoval.js";
import { temporaryDirectory } from "../support/fixtures.js";

/** A process whose working folder is `folder` for `milliseconds`: on Windows it holds the folder. */
async function holdFolder(folder: string, milliseconds: number): Promise<void> {
  const holder = spawn(process.execPath, ["-e", `setTimeout(() => {}, ${milliseconds})`], { cwd: folder, stdio: "ignore" });
  await new Promise<void>((resolve) => holder.once("spawn", () => { resolve(); }));
}

describe("removing the connector's own folders (F-1)", () => {
  it("waits for a folder a process still holds for a moment, as a killed agent's tree does on Windows", async () => {
    const folder = fs.mkdtempSync(path.join(temporaryDirectory("removal"), "probe-"));
    await holdFolder(folder, 600);

    await expect(removeFolder(folder)).resolves.toBe(true);
    expect(fs.existsSync(folder)).toBe(false);
  });

  it("resolves false instead of throwing when the folder stays held", async () => {
    const held = Object.assign(new Error("EPERM, Permission denied"), { code: "EPERM" });
    vi.spyOn(fs.promises, "rm").mockRejectedValue(held);

    await expect(removeFolder(path.join(temporaryDirectory("removal"), "held"))).resolves.toBe(false);
  });

  it("sweeps leftovers one by one, keeps folders in use and names those it could not remove", () => {
    const parent = temporaryDirectory("leftovers");
    for (const name of ["probe-old", "probe-held", "probe-running"]) fs.mkdirSync(path.join(parent, name));
    const remove = fs.rmSync;
    vi.spyOn(fs, "rmSync").mockImplementation((entry, options) => {
      if (String(entry).endsWith("probe-held")) throw Object.assign(new Error("EPERM"), { code: "EPERM" });
      remove(entry, options);
    });

    const left = removeLeftoverFolders(parent, new Set([path.join(parent, "probe-running")]));

    expect(left).toEqual(["probe-held"]);
    expect(fs.readdirSync(parent).sort()).toEqual(["probe-held", "probe-running"]);
  });

  it("finds nothing to sweep when the folder does not exist", () => {
    expect(removeLeftoverFolders(path.join(temporaryDirectory("leftovers"), "missing"))).toEqual([]);
  });
});

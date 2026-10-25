import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { defaultPermissionProfile } from "../../src/config/builtInProfiles.js";
import { prepareWorkingFolder, releaseWorkingFolder, removeLeftoverSessionFolders } from "../../src/workspaces/workingFolders.js";
import { temporaryDirectory, testConfiguration } from "../support/fixtures.js";

// Spec: the orchestrator's brief requires empty sessions at a stable Thread/agent
// path, isolated from other Threads and all user-home harness state.
describe("Thread-scoped session folder paths", () => {
  const configuration = testConfiguration();
  const prepare = (data: string, thread = "thread-one", agent = "fake") =>
    prepareWorkingFolder(defaultPermissionProfile, configuration, data, thread, agent);

  it("reuses the path for the next turn and starts empty despite leftovers", async () => {
    const data = temporaryDirectory("stable-session");
    const first = await prepare(data);
    await releaseWorkingFolder(first);
    fs.mkdirSync(first.path, { recursive: true });
    fs.writeFileSync(path.join(first.path, "leftover.txt"), "fictional");
    const next = await prepare(data);
    try {
      expect(next.path).toBe(first.path);
      expect(fs.readdirSync(next.path)).toEqual([]);
    } finally {
      await releaseWorkingFolder(next);
    }
    expect(fs.existsSync(next.path)).toBe(false);
  });

  it("separates Threads and agents, including ids with the same sanitized spelling", async () => {
    const data = temporaryDirectory("isolated-session");
    const folders = await Promise.all([
      prepare(data, "../thread"), prepare(data, "..\\thread"),
      prepare(data, "../thread", "other"), prepare(data, "THREAD"), prepare(data, "thread"),
    ]);
    try {
      expect(new Set(folders.map((folder) => folder.path.toLowerCase())).size).toBe(5);
      for (const folder of folders) expect(path.dirname(folder.path)).toBe(path.join(data, "session-folders"));
    } finally {
      await Promise.all(folders.map(releaseWorkingFolder));
    }
  });

  it("refuses concurrent sessions and protects the active path from startup cleanup", async () => {
    const data = temporaryDirectory("concurrent-session");
    const first = await prepare(data);
    fs.writeFileSync(path.join(first.path, "active.txt"), "fictional");
    try {
      await expect(Promise.resolve().then(() => prepare(data))).rejects.toThrow("already has a live session");
      removeLeftoverSessionFolders(data);
      expect(fs.readFileSync(path.join(first.path, "active.txt"), "utf8")).toBe("fictional");
    } finally {
      await releaseWorkingFolder(first);
    }
  });

  it("keeps the path reserved until asynchronous deletion completes", async () => {
    const data = temporaryDirectory("closing-session");
    const first = await prepare(data);
    const original = fs.promises.rm.bind(fs.promises);
    let finish: (() => void) | undefined;
    const gate = new Promise<void>((resolve) => { finish = resolve; });
    const remove = vi.spyOn(fs.promises, "rm").mockImplementation(async (target, options) => {
      await gate;
      await original(target, options);
    });
    const closing = releaseWorkingFolder(first);
    try {
      await expect(Promise.resolve().then(() => prepare(data))).rejects.toThrow("already has a live session");
    } finally {
      finish?.();
      await closing;
      remove.mockRestore();
    }
    const next = await prepare(data);
    await releaseWorkingFolder(next);
  });

  it("never touches fictional user-home harness state during cleanup", async () => {
    const home = temporaryDirectory("fictional-home");
    const data = path.join(home, "dmw-data");
    const state = path.join(home, ".claude", "projects", "fictional-thread");
    fs.mkdirSync(state, { recursive: true });
    const transcript = path.join(state, "transcript.jsonl");
    fs.writeFileSync(transcript, "fictional transcript");
    const first = await prepare(data);
    await releaseWorkingFolder(first);
    removeLeftoverSessionFolders(data);
    expect(fs.readFileSync(transcript, "utf8")).toBe("fictional transcript");
  });
});

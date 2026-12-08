import fs from "node:fs";
import path from "node:path";

import { afterEach, describe, expect, it, vi } from "vitest";

import { temporaryDirectory } from "../support/fixtures.js";

import { defaultPermissionProfile } from "../../src/config/builtInProfiles.js";
import type { ConnectorConfiguration } from "../../src/config/loadConfiguration.js";
import { runBoxFolder } from "../../src/workspaces/runBoxes.js";
import { prepareWorkingFolder, releaseWorkingFolder, removeLeftoverSessionFolders, sessionFoldersDirectory, WorkingFolderInUseError } from "../../src/workspaces/workingFolders.js";

// Spec: threads.md T-3c. Every session of a Run works in the Run's box, which outlives the session; one
// live session per Thread and agent.
describe("a session's working folder is the Run's box", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });
  const noWorkspaces = { workspaces: {} } as unknown as ConnectorConfiguration;

  it("is the Run's box, kept when the session closes, and shared by the Run's agents", async () => {
    const data = temporaryDirectory("box-session");
    const thread = "0192f0d0-3333-7000-8000-000000000001";
    const claude = prepareWorkingFolder(defaultPermissionProfile, noWorkspaces, data, thread, "claude-code");
    const codex = prepareWorkingFolder(defaultPermissionProfile, noWorkspaces, data, thread, "codex");
    expect(claude.path).toBe(runBoxFolder(data, thread));
    expect(codex.path).toBe(claude.path);
    expect(claude.namedFolder).toBeNull();
    fs.writeFileSync(path.join(claude.path, "fictional-note.md"), "kept");
    await releaseWorkingFolder(claude);
    await releaseWorkingFolder(codex);
    expect(fs.readFileSync(path.join(claude.path, "fictional-note.md"), "utf8")).toBe("kept");
  });

  it("refuses a second live session of one Thread and agent until the first is released", async () => {
    const data = temporaryDirectory("box-reservation");
    const thread = "0192f0d0-3333-7000-8000-000000000002";
    const first = prepareWorkingFolder(defaultPermissionProfile, noWorkspaces, data, thread, "claude-code");
    expect(() => prepareWorkingFolder(defaultPermissionProfile, noWorkspaces, data, thread, "claude-code")).toThrow(WorkingFolderInUseError);
    await releaseWorkingFolder(first);
    await releaseWorkingFolder(prepareWorkingFolder(defaultPermissionProfile, noWorkspaces, data, thread, "claude-code"));
  });

  it("names a profile's workspace beside the box, never as the working folder", async () => {
    const data = temporaryDirectory("box-named");
    const workspace = temporaryDirectory("fictional-workspace");
    const named = { workspaces: { fictional: { path: workspace } } } as unknown as ConnectorConfiguration;
    const folder = prepareWorkingFolder({ ...defaultPermissionProfile, workspace: "fictional" }, named, data, "0192f0d0-3333-7000-8000-000000000005", "codex");
    expect(folder.namedFolder).toBe(path.resolve(workspace));
    expect(folder.path).not.toBe(path.resolve(workspace));
    await releaseWorkingFolder(folder);
  });

  it("does not fail when the memory folder is still held, as an exited agent's can be on Windows", async () => {
    const data = temporaryDirectory("box-held");
    const folder = prepareWorkingFolder(defaultPermissionProfile, noWorkspaces, data, "0192f0d0-3333-7000-8000-000000000006", "claude-code");
    const held = Object.assign(new Error("EPERM, Permission denied"), { code: "EPERM" });
    vi.spyOn(fs.promises, "rm").mockRejectedValue(held);
    await expect(releaseWorkingFolder(folder)).resolves.toBeUndefined();
  });
});

// Spec: agent-profiles.md AP-4 and the C1 lead (7 Nov 10:27, 10:31): Claude Code lets writes into its auto-memory folder
// through without asking, whatever its switch says (live check dmw-c1p9-livecheck-d9e5a323-2), so a DMW turn points it
// at a folder of the session's own: beside the session folder under DMW's data folder, never inside it or a workspace,
// made per session, removed with it, and swept with a crashed session's folders at the next start.
describe("the session's own folder for Claude Code's auto memory", () => {
  const isInside = (child: string, parent: string) => !path.relative(parent, child).startsWith("..") && !path.isAbsolute(path.relative(parent, child));
  const noWorkspaces = { workspaces: {} } as unknown as ConnectorConfiguration;

  it("is made beside the session folders, not in the box, and goes with the session", async () => {
    const data = temporaryDirectory("memory-redirect");
    const folder = prepareWorkingFolder(defaultPermissionProfile, noWorkspaces, data, "0192f0d0-3333-7000-8000-000000000003", "claude-code");
    expect(path.dirname(folder.memoryRedirect)).toBe(path.resolve(sessionFoldersDirectory(data)));
    expect(isInside(folder.memoryRedirect, folder.path)).toBe(false);
    expect(fs.statSync(folder.memoryRedirect).isDirectory()).toBe(true);
    await releaseWorkingFolder(folder);
    expect(fs.existsSync(folder.memoryRedirect)).toBe(false);
    // is made under DMW's data folder for a named workspace too, never in the workspace, and goes with the session.
    {
      const data = temporaryDirectory("memory-redirect-workspace");
      const workspace = temporaryDirectory("fictional-workspace");
      const named = { workspaces: { fictional: { path: workspace } } } as unknown as ConnectorConfiguration;
      const folder = prepareWorkingFolder({ ...defaultPermissionProfile, workspace: "fictional" }, named, data, "0192f0d0-3333-7000-8000-000000000004", "claude-code");
      expect(isInside(folder.memoryRedirect, path.resolve(sessionFoldersDirectory(data)))).toBe(true);
      expect(isInside(folder.memoryRedirect, workspace)).toBe(false);
      await releaseWorkingFolder(folder);
      expect(fs.existsSync(folder.memoryRedirect)).toBe(false);
      expect(fs.existsSync(workspace)).toBe(true);
    }
  });

  it("is swept with a crashed session's folders at the next start", () => {
    const data = temporaryDirectory("memory-redirect-crash");
    const left = path.join(sessionFoldersDirectory(data), "thread-fictional-claude-code-0123456789abcdef01234567.memory");
    fs.mkdirSync(left, { recursive: true });
    fs.writeFileSync(path.join(left, "fictional-saved-note.md"), "FICTIONAL-SAVED-NOTE\n");
    removeLeftoverSessionFolders(data);
    expect(fs.existsSync(left)).toBe(false);
  });
});

import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import { afterEach, describe, expect, it, vi } from "vitest";

import { temporaryDirectory } from "../support/fixtures.js";

import { defaultPermissionProfile } from "../../src/config/builtInProfiles.js";
import type { ConnectorConfiguration } from "../../src/config/loadConfiguration.js";
import { prepareWorkingFolder, releaseWorkingFolder, removeLeftoverSessionFolders, sessionFoldersDirectory } from "../../src/workspaces/workingFolders.js";

describe("releasing a session's working folder (CN-8)", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("deletes a temporary folder", async () => {
    const folder = temporaryDirectory("session");
    await releaseWorkingFolder({ path: folder, temporary: true, memoryRedirect: `${folder}.memory` });
    expect(fs.existsSync(folder)).toBe(false);
  });

  it("does not fail when the folder is still held, as an exited agent's folder can be on Windows", async () => {
    const held = Object.assign(new Error("EPERM, Permission denied"), { code: "EPERM" });
    vi.spyOn(fs.promises, "rm").mockRejectedValue(held);
    const folder = path.join(os.tmpdir(), "dmw-session-held");
    await expect(releaseWorkingFolder({ path: folder, temporary: true, memoryRedirect: `${folder}.memory` })).resolves.toBeUndefined();
  });

  it("leaves a workspace folder alone", async () => {
    const workspace = temporaryDirectory("workspace");
    fs.writeFileSync(path.join(workspace, "fictional-notes.txt"), "kept");
    await releaseWorkingFolder({ path: workspace, temporary: false, memoryRedirect: path.join(temporaryDirectory("session-folders"), "named.memory") });
    expect(fs.readdirSync(workspace)).toEqual(["fictional-notes.txt"]);
  });
});

// Spec: agent-profiles.md AP-4 and the C1 lead (7 Nov 10:27, 10:31): Claude Code lets writes into its auto-memory folder
// through without asking, whatever its switch says (live check dmw-c1p9-livecheck-d9e5a323-2), so a DMW turn points it
// at a folder of the session's own: beside the session folder under DMW's data folder, never inside it or a workspace,
// made per session, removed with it, and swept with a crashed session's folders at the next start.
describe("the session's own folder for Claude Code's auto memory", () => {
  const isInside = (child: string, parent: string) => !path.relative(parent, child).startsWith("..") && !path.isAbsolute(path.relative(parent, child));
  const noWorkspaces = { workspaces: {} } as unknown as ConnectorConfiguration;

  it("is made beside a temporary session folder, not inside it, and goes with it", async () => {
    const data = temporaryDirectory("memory-redirect");
    const folder = await prepareWorkingFolder(defaultPermissionProfile, noWorkspaces, data, "0192f0d0-3333-7000-8000-000000000003", "claude-code");
    expect(path.dirname(folder.memoryRedirect)).toBe(path.resolve(sessionFoldersDirectory(data)));
    expect(isInside(folder.memoryRedirect, folder.path)).toBe(false);
    expect(fs.statSync(folder.memoryRedirect).isDirectory()).toBe(true);
    await releaseWorkingFolder(folder);
    expect(fs.existsSync(folder.memoryRedirect)).toBe(false);
  });

  it("is made under DMW's data folder for a named workspace too, never in the workspace, and goes with the session", async () => {
    const data = temporaryDirectory("memory-redirect-workspace");
    const workspace = temporaryDirectory("fictional-workspace");
    const named = { workspaces: { fictional: { path: workspace } } } as unknown as ConnectorConfiguration;
    const folder = await prepareWorkingFolder({ ...defaultPermissionProfile, workspace: "fictional" }, named, data, "0192f0d0-3333-7000-8000-000000000004", "claude-code");
    expect(isInside(folder.memoryRedirect, path.resolve(sessionFoldersDirectory(data)))).toBe(true);
    expect(isInside(folder.memoryRedirect, workspace)).toBe(false);
    await releaseWorkingFolder(folder);
    expect(fs.existsSync(folder.memoryRedirect)).toBe(false);
    expect(fs.existsSync(workspace)).toBe(true);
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

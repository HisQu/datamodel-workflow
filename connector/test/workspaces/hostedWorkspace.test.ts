import { execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";

import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";

vi.setConfig({ testTimeout: 120_000 });

import type { Logger } from "../../src/logging/logger.js";
import type { WorkspaceChanged, WorkspaceMount } from "../../src/protocol/messages.js";
import { removeFolder } from "../../src/storage/folderRemoval.js";
import { GitCli } from "../../src/workspaces/hosted/gitCli.js";
import { HostedWorkspace } from "../../src/workspaces/hosted/hostedWorkspace.js";
import { WorkspaceManager } from "../../src/workspaces/hosted/workspaceManager.js";

import { temporaryDirectory } from "../support/fixtures.js";

/** Hosted workspaces against a local bare "server" with the real Git (M3-11). Fictional data. */

const projectId = "01a15e50-0000-7000-8000-000000000001";
const workspaceId = "01a15e50-0000-7000-8000-000000000002";
const sourceId = "01a15e50-0000-7000-8000-000000000003";
const userBranch = "users/u1/work";
const deviceBranch = "users/u1/dev/pc2";

const silent: Logger = { log: () => undefined, child: () => silent };

let bareTemplate = "";

beforeAll(() => {
  // A suite fixture: afterEach removes the per-test copies, not this shared template.
  bareTemplate = fs.mkdtempSync(path.join(process.env["DMW_TEST_TEMP_ROOT"] ?? os.tmpdir(), "hosted-bare-template-"));
  git(bareTemplate, "init", "-q", "--bare");
  // A file remote starts its own receive-pack: the client's -c does not disable the PC's server hooks.
  git(bareTemplate, "config", "core.hooksPath", "/dev/null");
  git(bareTemplate, "config", "uploadpack.allowFilter", "true");
  git(bareTemplate, "config", "uploadpack.allowAnySHA1InWant", "true");
});

afterAll(async () => {
  if (bareTemplate !== "" && !await removeFolder(bareTemplate)) throw new Error(`Temporary bare template remains: ${bareTemplate}`);
});

function directory(): string {
  return temporaryDirectory("hosted");
}

function git(cwd: string, ...args: string[]): string {
  return execFileSync("git", ["-c", "user.name=Fictional", "-c", "user.email=f@example.invalid", "-c", "core.autocrlf=false", "-c", "core.hooksPath=/dev/null", ...args], { cwd, encoding: "utf8" }).trim();
}

/** A bare repository that serves partial clones, standing for one of the server's. */
function bare(root: string, name: string): string {
  const location = path.join(root, `${name}.git`);
  fs.cpSync(bareTemplate, location, { recursive: true });
  return location;
}

function commitToSource(server: string, files: Record<string, string>, parent: string | null): string {
  const work = directory();
  git(work, "init", "-q", "--initial-branch=main");
  git(work, "remote", "add", "origin", path.join(server, `${sourceId}.git`));
  if (parent !== null) git(work, "pull", "-q", "origin", "main");
  for (const [name, content] of Object.entries(files)) {
    fs.mkdirSync(path.dirname(path.join(work, name)), { recursive: true });
    fs.writeFileSync(path.join(work, name), content);
  }
  git(work, "add", "-A");
  git(work, "commit", "-q", "-m", "Fictional change");
  git(work, "push", "-q", "origin", "main");
  return git(work, "rev-parse", "HEAD");
}

function remoteUrl(server: string): (clonePath: string) => string {
  return (clonePath) => pathToFileURL(path.join(server, clonePath.replace("/git/", ""))).href;
}

function change(mounts: WorkspaceMount[] = [], deviceBranchName = deviceBranch): WorkspaceChanged {
  return {
    project_id: projectId,
    workspace_id: workspaceId,
    revision: 1,
    clone_path: `/git/${workspaceId}.git`,
    user_branch: userBranch,
    device_branch: deviceBranchName,
    git_token: "not-used-on-file-remotes",
    token_expires_at: "2030-01-01T00:00:00.000Z",
    mounts,
  };
}

function mount(pinned: string | null, selection: string[]): WorkspaceMount {
  return { source_id: sourceId, name: "register", pinned, head: pinned, policy: "automatic", update_available: false, selection };
}

function pc(server: string, name: string): HostedWorkspace {
  return new HostedWorkspace(path.join(directory(), name), new GitCli(), remoteUrl(server));
}

/** The bytes of every Git object a PC's repositories hold, loose and packed: what reached it. */
function heldObjectBytes(workspace: HostedWorkspace): number {
  const folder = path.dirname(workspace.workFolder);
  const sources = path.join(folder, "sources");
  const repositories = [workspace.workFolder, ...(fs.existsSync(sources) ? fs.readdirSync(sources).map((name) => path.join(sources, name)) : [])];
  return repositories.reduce((total, repository) => {
    const counts = new Map(git(repository, "count-objects", "-v").split("\n").map((line): [string, string] => [line.split(": ")[0] ?? "", line.split(": ")[1] ?? ""]));
    return total + (Number(counts.get("size")) + Number(counts.get("size-pack"))) * 1024;
  }, 0);
}

describe("a hosted workspace on two PCs", () => {
  it("saves a note from the first PC and gives it to a freshly paired second one", async () => {
    const server = directory();
    bare(server, workspaceId);
    const first = pc(server, "pc1");
    await first.open(change());
    fs.writeFileSync(path.join(first.workFolder, "note.md"), "a fictional note\n");

    expect(await first.save()).toBe("saved");
    expect(await first.save()).toBe("unchanged");

    const second = pc(server, "pc2");
    await second.open(change());
    expect(fs.readFileSync(path.join(second.workFolder, "note.md"), "utf8")).toBe("a fictional note\n");
  });

  it("never saves secrets or rebuildable caches", async () => {
    const server = directory();
    const repository = bare(server, workspaceId);
    const first = pc(server, "pc1");
    await first.open(change());
    fs.writeFileSync(path.join(first.workFolder, "note.md"), "kept\n");
    fs.writeFileSync(path.join(first.workFolder, ".env"), "FICTIONAL_SECRET=abc\n");
    fs.mkdirSync(path.join(first.workFolder, ".venv"));
    fs.writeFileSync(path.join(first.workFolder, ".venv", "cache.bin"), "x");

    await first.save();

    expect(git(repository, "ls-tree", "-r", "--name-only", userBranch)).toBe("note.md");
  });

  it("keeps two offline edits apart: the second PC saves to its device branch and can merge", async () => {
    const server = directory();
    const repository = bare(server, workspaceId);
    const first = pc(server, "pc1");
    await first.open(change());
    fs.writeFileSync(path.join(first.workFolder, "base.md"), "base\n");
    await first.save();
    const second = pc(server, "pc2");
    await second.open(change());

    fs.writeFileSync(path.join(first.workFolder, "one.md"), "edited on the first PC\n");
    fs.writeFileSync(path.join(second.workFolder, "two.md"), "edited on the second PC\n");
    expect(await first.save()).toBe("saved");
    expect(await second.save()).toBe("diverged");

    expect(git(repository, "ls-tree", "-r", "--name-only", userBranch).split("\n").sort()).toEqual(["base.md", "one.md"]);
    expect(git(repository, "ls-tree", "-r", "--name-only", deviceBranch).split("\n").sort()).toEqual(["base.md", "two.md"]);

    expect(await second.reconcile()).toBe("merged");
    expect(git(repository, "ls-tree", "-r", "--name-only", userBranch).split("\n").sort()).toEqual(["base.md", "one.md", "two.md"]);
    expect(second.status().diverged).toBe(false);
  });

  it("leaves a real conflict for the user instead of choosing a side", async () => {
    const server = directory();
    const repository = bare(server, workspaceId);
    const first = pc(server, "pc1");
    await first.open(change());
    fs.writeFileSync(path.join(first.workFolder, "same.md"), "base\n");
    await first.save();
    const second = pc(server, "pc2");
    await second.open(change());
    fs.writeFileSync(path.join(first.workFolder, "same.md"), "first\n");
    fs.writeFileSync(path.join(second.workFolder, "same.md"), "second\n");
    await first.save();
    await second.save();

    expect(await second.reconcile()).toBe("conflict");

    expect(git(repository, "show", `${userBranch}:same.md`)).toBe("first");
    expect(git(repository, "show", `${deviceBranch}:same.md`)).toBe("second");
    expect(fs.readFileSync(path.join(second.workFolder, "same.md"), "utf8")).toBe("second\n");
    expect(second.status().diverged).toBe(true);
  });
});

describe("mounted sources", () => {
  it("holds nothing of a source nobody selected from, and only the selected paths otherwise", async () => {
    const server = directory();
    bare(server, workspaceId);
    bare(server, sourceId);
    const first = commitToSource(server, { "entries/1.txt": "A\n", "entries/2.txt": "A2\n", "other/big.txt": "never fetched\n" }, null);
    const workspace = pc(server, "pc1");
    await workspace.open(change([mount(first, [])]));
    await workspace.materialiseMounts(() => true);
    expect(fs.existsSync(path.join(path.dirname(workspace.workFolder), "sources", "register"))).toBe(false);

    await workspace.open(change([mount(first, ["entries/1.txt"])]));
    await workspace.materialiseMounts(() => true);

    const checkout = path.join(path.dirname(workspace.workFolder), "sources", "register");
    expect(fs.readFileSync(path.join(checkout, "entries", "1.txt"), "utf8")).toBe("A\n");
    expect(fs.existsSync(path.join(checkout, "entries", "2.txt"))).toBe(false);
    expect(fs.existsSync(path.join(checkout, "other"))).toBe(false);
    expect(workspace.status().mounts[0]?.held).toBe(first);
  });

  it("opens a workspace and materialises one selected entry of a large source through the real orchestration, never fetching the rest (SC-7, SC-8, T3-03)", async () => {
    const server = directory();
    bare(server, workspaceId);
    bare(server, sourceId);
    // 3,000 entries of about 1 KiB that don't compress: fetching them all would bring about 2.3 MiB.
    const entries = Object.fromEntries(Array.from({ length: 3000 }, (_, index) => [`entries/${String(index)}.txt`, `${randomBytes(768).toString("base64")}\n`]));
    const pin = commitToSource(server, entries, null);
    const workspace = pc(server, "pc1");

    await workspace.open(change([mount(pin, [])]));
    await workspace.materialiseMounts(() => true);
    const opened = heldObjectBytes(workspace);
    await workspace.open(change([mount(pin, ["entries/7.txt"])]));
    await workspace.materialiseMounts(() => true);
    const materialised = heldObjectBytes(workspace) - opened;

    // The server measures 1,242 bytes and 77,430 bytes for this shape (content.md, transfer budgets).
    expect(opened).toBeLessThan(512 * 1024);
    expect(materialised).toBeLessThan(512 * 1024);
    const checkout = path.join(path.dirname(workspace.workFolder), "sources", "register");
    expect(fs.readFileSync(path.join(checkout, "entries", "7.txt"), "utf8")).toBe(entries["entries/7.txt"]);
  });

  it("moves a checkout to the new pin only when no turn runs, and drops it when unmounted", async () => {
    const server = directory();
    bare(server, workspaceId);
    bare(server, sourceId);
    const first = commitToSource(server, { "entries/1.txt": "A\n" }, null);
    const second = commitToSource(server, { "entries/1.txt": "B\n" }, first);
    const workspace = pc(server, "pc1");
    const checkout = path.join(path.dirname(workspace.workFolder), "sources", "register", "entries", "1.txt");
    await workspace.open(change([mount(first, ["entries/1.txt"])]));
    await workspace.materialiseMounts(() => true);
    expect(fs.readFileSync(checkout, "utf8")).toBe("A\n");

    await workspace.open(change([mount(second, ["entries/1.txt"])]));
    await workspace.materialiseMounts(() => false);
    expect(fs.readFileSync(checkout, "utf8")).toBe("A\n");
    expect(workspace.status().mounts[0]?.held).toBe(first);

    await workspace.materialiseMounts(() => true);
    expect(fs.readFileSync(checkout, "utf8")).toBe("B\n");
    expect(workspace.status().mounts[0]?.held).toBe(second);

    await workspace.open(change([]));
    await workspace.materialiseMounts(() => true);
    expect(fs.existsSync(path.join(path.dirname(workspace.workFolder), "sources", "register"))).toBe(false);
  });

  it("does not keep the Git token in its state file", async () => {
    const server = directory();
    bare(server, workspaceId);
    const workspace = pc(server, "pc1");
    await workspace.open({ ...change(), git_token: "fictional-secret-token" });
    const stored = fs.readFileSync(path.join(path.dirname(workspace.workFolder), "state.json"), "utf8");
    expect(stored).not.toContain("fictional-secret-token");
  });
});

describe("the workspace manager", () => {
  it("applies a change that arrived during a turn after the turn, and autosaves in quiet time", async () => {
    const server = directory();
    fs.mkdirSync(path.join(server, "git"));
    bare(path.join(server, "git"), workspaceId);
    const data = directory();
    let running = 1;
    const manager = new WorkspaceManager({
      dataDirectory: data,
      serverUrl: pathToFileURL(server).href,
      logger: silent,
      turnsRunning: () => running,
      autosaveMilliseconds: 0,
    });

    manager.handleChanged(change());
    await manager.tick();
    expect(manager.workspace(projectId)).toBeUndefined();

    running = 0;
    await manager.tick(1);
    const workspace = manager.workspace(projectId);
    expect(workspace).toBeDefined();
    fs.writeFileSync(path.join(workspace?.workFolder ?? "", "n.md"), "x\n");
    await manager.tick(2);
    expect(git(path.join(server, "git", `${workspaceId}.git`), "ls-tree", "--name-only", userBranch)).toBe("n.md");
  });
});

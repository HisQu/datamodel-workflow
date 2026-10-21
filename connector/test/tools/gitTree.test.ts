import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

// Real Git on a busy Windows PC can take longer than the default 15 seconds.
vi.setConfig({ testTimeout: 120_000 });

import { gitBlobIdOfBytes, gitTreeId, verifyGitCommit } from "../../src/tools/sourceInputs/gitTree.js";
import type { SourceTreeEntry } from "../../src/tools/sourceInputs/types.js";
import { temporaryDirectory } from "../support/fixtures.js";

function gitIsInstalled(): boolean {
  try { execFileSync("git", ["--version"], { stdio: "ignore", windowsHide: true }); return true; }
  catch { return false; }
}

const available = gitIsInstalled();
if (!available) process.stderr.write("Skipping real Git tree tests: git is not on PATH.\n");

describe.skipIf(!available)("Git tree and commit verification", () => {
  it.each([40, 64] as const)("matches a real %i-hex repository with nested and executable files", (hexDigits) => {
    const directory = temporaryDirectory("source-git-tree");
    const git = (args: string[], input?: Buffer): Buffer => execFileSync("git", args, {
      cwd: directory, windowsHide: true, ...(input === undefined ? {} : { input }),
      env: { ...process.env, GIT_AUTHOR_NAME: "Fictional Author", GIT_AUTHOR_EMAIL: "fictional@example.invalid", GIT_COMMITTER_NAME: "Fictional Author", GIT_COMMITTER_EMAIL: "fictional@example.invalid" },
    });
    git(["init", "-q", `--object-format=${hexDigits === 40 ? "sha1" : "sha256"}`]);
    const entries: SourceTreeEntry[] = [];
    for (const [file, mode, bytes] of [
      ["a/inner/binary.dat", "100644", Buffer.from([0, 255, 128, 13, 10])],
      ["a.c", "100644", Buffer.from("Fictional sibling.\r\n")],
      [".gitignore", "100644", Buffer.from("invented-output/\n")],
      ["scripts/run.sh", "100755", Buffer.from("#!/bin/sh\necho fictional\n")],
      ["link", "120000", Buffer.from("a.c")],
    ] as const) {
      const destination = path.join(directory, file);
      fs.mkdirSync(path.dirname(destination), { recursive: true });
      fs.writeFileSync(destination, bytes);
      const blob = git(["hash-object", "-w", "--stdin"], bytes).toString("utf8").trim();
      git(["update-index", "--add", "--cacheinfo", `${mode},${blob},${file}`]);
      entries.push({ path: file, mode, blob, size: bytes.length });
      expect(gitBlobIdOfBytes(bytes, hexDigits)).toBe(blob);
    }
    const gitlink: SourceTreeEntry = { path: "submodule", mode: "160000", blob: "a".repeat(hexDigits), size: 0 };
    git(["update-index", "--add", "--cacheinfo", `${gitlink.mode},${gitlink.blob},${gitlink.path}`]);
    entries.push(gitlink);
    const tree = git(["write-tree"]).toString("utf8").trim();
    const commit = git(["commit-tree", tree, "-m", "Fictional source fixture"]).toString("utf8").trim();
    git(["update-ref", "HEAD", commit]);
    expect(gitTreeId(entries, hexDigits)).toBe(git(["rev-parse", "HEAD^{tree}"]).toString("utf8").trim());
    const body = git(["cat-file", "commit", "HEAD"]);
    expect(() => { verifyGitCommit(commit, tree, body); }).not.toThrow();
    const changed = Buffer.from(body);
    changed[changed.length - 2] = (changed[changed.length - 2] ?? 0) ^ 1;
    expect(() => { verifyGitCommit(commit, tree, changed); }).toThrow(/commit/);
    expect(() => { verifyGitCommit(commit, "b".repeat(hexDigits), body); }).toThrow(/commit/);
  });

  it("rejects files that collide with a directory", () => {
    const blob = "a".repeat(40);
    expect(() => gitTreeId([{ path: "a", mode: "100644", blob, size: 1 }, { path: "a/b", mode: "100644", blob, size: 1 }], 40)).toThrow(/Conflicting/);
  });
});

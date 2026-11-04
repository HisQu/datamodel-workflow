import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { canonicalJsonText, sha256Digest } from "../../src/protocol/canonicalJson.js";
import type { FileSetReference } from "../../src/protocol/messages.js";
import { fileContentsPageBytes, fileContentsPageFiles, fileSetPageEntries, type FileSetEntry, type FileSetReader } from "../../src/tools/fileSets/fileSetReader.js";
import type { JsonValue } from "../../src/tools/toolRunTypes.js";
import { temporaryDirectory } from "./fixtures.js";

/** One file of a fictional file set: its place, its bytes and what the server says of it. */
export interface FixtureFile {
  readonly path: string;
  readonly bytes: Buffer;
  readonly label?: JsonValue;
  /** Another digest than the bytes' SHA-256, as a server naming a source file by its Git blob ID. */
  readonly digest?: string;
}

export interface FixtureFileSet {
  readonly reference: FileSetReference;
  readonly entries: readonly FileSetEntry[];
  readonly bytes: ReadonlyMap<string, Buffer>;
}

/** A file set as the server lists it: in path order, each entry's canonical line in its digest. */
export function fixtureFileSet(files: readonly FixtureFile[]): FixtureFileSet {
  const sorted = [...files].sort((left, right) => Buffer.compare(Buffer.from(left.path), Buffer.from(right.path)));
  const entries: FileSetEntry[] = sorted.map((file) => ({
    path: file.path,
    digest: file.digest ?? `sha256:${createHash("sha256").update(file.bytes).digest("hex")}`,
    size_bytes: file.bytes.length,
    ...(file.label === undefined ? {} : { label: file.label }),
  }));
  const digest = createHash("sha256");
  for (const entry of entries) digest.update(`${canonicalJsonText(entry)}\n`, "utf8");
  return {
    reference: { digest: `sha256:${digest.digest("hex")}`, file_count: entries.length, total_bytes: sorted.reduce((total, file) => total + file.bytes.length, 0) },
    entries,
    bytes: new Map(sorted.map((file) => [file.path, file.bytes])),
  };
}

export interface ScopeUnit {
  readonly unit: string;
  readonly kind: string;
  readonly text: string;
}

/**
 * A frozen source scope as the server sends it under `tool_runs/2`: its descriptor for the
 * request, and its units as files `units/<index>` in unit order, labelled `{unit, kind}`.
 */
export function scopeFileSet(scope: JsonValue, units: readonly ScopeUnit[]): { readonly descriptor: JsonValue; readonly set: FixtureFileSet } {
  const sorted = [...units].sort((first, second) => Buffer.compare(Buffer.from(first.unit), Buffer.from(second.unit)));
  const descriptor = {
    format: "dmw-source-scope/1",
    scope,
    scope_digest: sha256Digest(sorted.map((unit) => unit.unit).join("\n")),
    unit_count: sorted.length,
    content_version: "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@" + "a".repeat(40),
    corpus_version: "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@" + "b".repeat(40),
    rendering_version: 1,
  };
  const set = fixtureFileSet(sorted.map((unit, index) => ({ path: `units/${String(index).padStart(8, "0")}`, bytes: Buffer.from(unit.text, "utf8"), label: { unit: unit.unit, kind: unit.kind } })));
  return { descriptor, set };
}

/** The turn's reads of its file sets, served by input name as the server serves them, with its page bounds. */
export function fixtureFileSetReader(sets: Readonly<Record<string, FixtureFileSet>>, pageEntries = fileSetPageEntries): FileSetReader & { readonly reads: string[] } {
  const reads: string[] = [];
  const setOf = (input: string): FixtureFileSet => sets[input] ?? failWith(`No fictional file set '${input}'.`);
  const bytesOf = (input: string, file: string): Buffer => setOf(input).bytes.get(file) ?? failWith("A file outside the fictional set.");
  return {
    reads,
    page: (input, offset) => {
      reads.push(`page ${input} ${String(offset)}`);
      const { reference, entries } = setOf(input);
      const page = entries.slice(offset, offset + pageEntries);
      const end = offset + page.length;
      return Promise.resolve({ digest: reference.digest, file_count: reference.file_count, offset, next_offset: end < reference.file_count ? end : null, entries: page });
    },
    contents: (input, paths) => {
      reads.push(`contents ${input} ${String(paths.length)}`);
      const files: { path: string; base64: string }[] = [];
      let size = 0;
      for (const file of paths.slice(0, fileContentsPageFiles)) {
        const bytes = bytesOf(input, file);
        if (files.length > 0 && size + bytes.length > fileContentsPageBytes) break;
        files.push({ path: file, base64: bytes.toString("base64") });
        size += bytes.length;
      }
      return Promise.resolve({ files });
    },
    content: (input, file) => {
      reads.push(`content ${input} ${file}`);
      return Promise.resolve(bytesOf(input, file));
    },
  };
}

/**
 * A git repository holding `files` at one commit, checked out at HEAD, as a workspace checkout
 * a tool pins (`pinned_checkout`). The commit ID depends on the files alone: fixed author,
 * dates and message, and no system or user git configuration.
 */
export function gitCheckout(files: readonly (readonly [path: string, body: Buffer])[], directory = temporaryDirectory("git-checkout")): string {
  fs.mkdirSync(directory, { recursive: true });
  const noConfiguration = path.join(temporaryDirectory("git-configuration"), "empty");
  fs.writeFileSync(noConfiguration, "");
  const identity = { NAME: "Fictional Author", EMAIL: "fictional@example.invalid", DATE: "1790000000 +0000" };
  const git = (args: string[], input?: Buffer): Buffer => execFileSync("git", args, {
    cwd: directory, windowsHide: true, ...(input === undefined ? {} : { input }),
    env: {
      ...process.env, GIT_CONFIG_NOSYSTEM: "1", GIT_CONFIG_GLOBAL: noConfiguration,
      ...Object.fromEntries(["AUTHOR", "COMMITTER"].flatMap((role) => Object.entries(identity).map(([field, value]) => [`GIT_${role}_${field}`, value]))),
    },
  });
  git(["init", "-q", "--object-format=sha1"]);
  for (const [file, body] of files) {
    const destination = path.join(directory, file);
    fs.mkdirSync(path.dirname(destination), { recursive: true });
    fs.writeFileSync(destination, body);
    const blob = git(["hash-object", "-w", "--stdin"], body).toString("utf8").trim();
    git(["update-index", "--add", "--cacheinfo", `100644,${blob},${file}`]);
  }
  const tree = git(["write-tree"]).toString("utf8").trim();
  // The message is part of the commit ID library tool fixtures pin (`checkouts` in their manifests).
  const commit = git(["commit-tree", tree, "-m", "Fictional source version"]).toString("utf8").trim();
  git(["update-ref", "HEAD", commit]);
  return commit;
}

function failWith(message: string): never {
  throw new Error(message);
}

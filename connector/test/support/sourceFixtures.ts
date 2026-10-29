import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

import { sha256Digest } from "../../src/protocol/canonicalJson.js";
import { listingDigestOf, selects } from "../../src/tools/sourceInputs/sourceVersions.js";
import { ScopeDigest } from "../../src/tools/sourceInputs/stage.js";
import type { FrozenSourceScope, FrozenSourceUnit, FrozenSourceVersion, SourceInputReader, SourceTreeEntry, SourceUnitText } from "../../src/tools/sourceInputs/types.js";
import type { JsonValue } from "../../src/tools/toolRunTypes.js";
import { temporaryDirectory } from "./fixtures.js";

/** The versions a fictional scope is frozen at. */
export const fictionalScopeVersions = {
  content_version: "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@" + "a".repeat(40),
  corpus_version: "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@" + "b".repeat(40),
  rendering_version: 1 as const,
};

export interface ScopeUnit {
  readonly unit: string;
  readonly kind: FrozenSourceUnit["kind"];
  readonly text: string;
}

/** A frozen scope over `units` (sorted by reference, as the server sends them) and their texts. */
export function frozenScope(scope: JsonValue, units: readonly ScopeUnit[], versions: Omit<FrozenSourceScope, "format" | "scope" | "scope_digest" | "unit_count"> = fictionalScopeVersions) {
  const sorted = [...units].sort((first, second) => Buffer.compare(Buffer.from(first.unit), Buffer.from(second.unit)));
  const texts: SourceUnitText[] = sorted.map((unit) => ({ unit: unit.unit, text: unit.text, text_sha256: sha256Digest(unit.text), source_map: null }));
  const frozen: FrozenSourceUnit[] = sorted.map((unit) => ({ unit: unit.unit, kind: unit.kind, text_sha256: sha256Digest(unit.text), size_bytes: Buffer.byteLength(unit.text) }));
  const digest = new ScopeDigest(versions);
  for (const unit of frozen) digest.add(unit);
  const descriptor: FrozenSourceScope = { format: "dmw-source-scope/1", scope, scope_digest: digest.digest(), unit_count: frozen.length, ...versions };
  return { descriptor, units: frozen, texts };
}

/** A git repository holding `files` and the frozen version of `paths` in it. */
/**
 * A git repository holding `files` at one commit, checked out at HEAD, and the frozen
 * version of `paths` in it. The commit ID depends on the files alone: fixed author, dates
 * and message, and no system or user git configuration.
 */
export function sourceVersionRepository(files: readonly (readonly [path: string, mode: SourceTreeEntry["mode"], body: Buffer])[], paths: readonly string[], prepare: (git: (args: string[]) => Buffer) => void = () => undefined, directory = temporaryDirectory("source-version-repository")) {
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
  const bodies = new Map<string, Buffer>();
  for (const [file, mode, body] of files) {
    const destination = path.join(directory, file);
    fs.mkdirSync(path.dirname(destination), { recursive: true });
    fs.writeFileSync(destination, body);
    const blob = git(["hash-object", "-w", "--stdin"], body).toString("utf8").trim();
    git(["update-index", "--add", "--cacheinfo", `${mode},${blob},${file}`]);
    bodies.set(blob, body);
  }
  prepare(git);
  const tree = git(["write-tree"]).toString("utf8").trim();
  const commit = git(["commit-tree", tree, "-m", "Fictional source version"]).toString("utf8").trim();
  git(["update-ref", "HEAD", commit]);
  const entries: SourceTreeEntry[] = git(["ls-tree", "-r", "-z", "-l", tree]).toString("utf8").split("\0").filter(Boolean).map((line) => {
    const match = /^(100644|100755|120000|160000) (?:blob|commit) ([0-9a-f]+) +([0-9]+|-)\t([\s\S]+)$/.exec(line);
    if (match === null) throw new Error("Unexpected fictional Git listing.");
    return { path: match[4] as string, mode: match[1] as SourceTreeEntry["mode"], blob: match[2] as string, size: match[3] === "-" ? 0 : Number(match[3]) };
  });
  const selected = entries.filter((entry) => selects(paths, entry.path));
  const version: FrozenSourceVersion = {
    format: "dmw-source-version/1", source: `fictional-collection@${commit}`, commit, tree,
    commit_object: git(["cat-file", "commit", commit]).toString("base64"), paths: [...paths],
    entry_count: entries.length, selected_count: selected.length, selected_bytes: selected.reduce((total, entry) => total + entry.size, 0),
    listing_digest: listingDigestOf(entries),
  };
  return { version, entries, bodies };
}

type Scope = ReturnType<typeof frozenScope>;
type Repository = ReturnType<typeof sourceVersionRepository>;

/**
 * The turn's source reads for frozen scopes and source versions, served by input name as
 * the connector's turn layer serves them from the server, paged at `pageEntries` tree entries.
 */
export function fixtureSourceReader(scopes: Readonly<Record<string, Scope>>, repositories: Readonly<Record<string, Repository>> = {}, pageEntries = 2000): SourceInputReader {
  const scopeOf = (input: string): Scope => scopes[input] ?? failWith(`No fictional source scope '${input}'.`);
  const repositoryOf = (input: string): Repository => repositories[input] ?? failWith(`No fictional source version '${input}'.`);
  return {
    page: (input, offset) => {
      const { descriptor, units } = scopeOf(input);
      const page = units.slice(offset, offset + 128);
      return Promise.resolve({ scope_digest: descriptor.scope_digest, unit_count: units.length, offset, next_offset: offset + page.length < units.length ? offset + page.length : null, units: page });
    },
    texts: (input, wanted) => {
      const { texts } = scopeOf(input);
      return Promise.resolve({ units: wanted.map((reference) => texts.find((text) => text.unit === reference) ?? failWith("Unknown fictional source unit.")) });
    },
    tree: (input, offset) => {
      const { version, entries } = repositoryOf(input);
      const page = entries.slice(offset, offset + pageEntries);
      return Promise.resolve({ source: version.source, entry_count: entries.length, offset, next_offset: offset + page.length < entries.length ? offset + page.length : null, entries: page });
    },
    blob: (input, blob) => Promise.resolve(repositoryOf(input).bodies.get(blob) ?? failWith("Unlisted fictional blob.")),
  };
}

function failWith(message: string): never {
  throw new Error(message);
}

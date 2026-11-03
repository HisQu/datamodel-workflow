import { createJsonSchemaValidator } from "../../jsonSchema/jsonSchemaValidator.js";
import type { FrozenScope } from "../../protocol/generated/frozenSourceScope.js";
import { frozenSourceScopeSchema } from "../../protocol/generated/frozenSourceScopeSchema.js";
import type { JsonValue } from "../toolRunTypes.js";

/**
 * A frozen source scope as module C publishes it (`schema/connector-protocol/
 * frozen-source-scope.schema.json`, from `frozen_scopes/models.py`), its defaults applied.
 */
export type FrozenSourceScope = Readonly<Required<FrozenScope>> & { readonly scope: JsonValue };

export interface FrozenSourceUnit {
  readonly unit: string;
  /** `statement`: one K-9 statement of DMW's accepted instance data (feature `statement_units/1`).
   * `record`: one derived record, its bytes in base64 (feature `record_units/1`). */
  readonly kind: "document" | "segment" | "item" | "term" | "statement" | "record";
  readonly text_sha256: string;
  readonly size_bytes: number;
}

export interface SourceUnitPage {
  readonly scope_digest: string;
  readonly unit_count: number;
  readonly offset: number;
  readonly next_offset: number | null;
  readonly units: readonly FrozenSourceUnit[];
}

export interface SourceUnitText {
  readonly unit: string;
  readonly text: string;
  readonly text_sha256: string;
  readonly source_map: null;
}

/** Supplied by the turn layer; credentials and URLs never enter a tool's request. */
export interface SourceInputReader {
  page(input: string, offset: number, signal: AbortSignal): Promise<SourceUnitPage>;
  texts(input: string, units: readonly string[], signal: AbortSignal): Promise<{ readonly units: readonly SourceUnitText[] }>;
  tree(input: string, offset: number, signal: AbortSignal): Promise<SourceTreePage>;
  blob(input: string, blobId: string, signal: AbortSignal): Promise<Buffer>;
}

export interface FrozenSourceVersion {
  readonly format: "dmw-source-version/1";
  readonly source: string;
  readonly commit: string;
  readonly tree: string;
  readonly commit_object: string;
  readonly paths: readonly string[];
  readonly entry_count: number;
  readonly selected_count: number;
  readonly selected_bytes: number;
  readonly listing_digest: string;
}

export interface SourceTreeEntry {
  readonly path: string;
  readonly mode: "100644" | "100755" | "120000" | "160000";
  readonly blob: string;
  readonly size: number;
}

export interface SourceTreePage {
  readonly source: string;
  readonly entry_count: number;
  readonly offset: number;
  readonly next_offset: number | null;
  readonly entries: readonly SourceTreeEntry[];
}

export const sourceTreePageEntries = 2000;

/** Listing paths may include dotfiles and names that are never materialised. */
export function plainSourcePath(value: unknown): value is string {
  return typeof value === "string" && value.split("/").every((segment) => segment !== "" && segment !== "." && segment !== ".." && Buffer.byteLength(segment, "utf8") <= 255 && !/[\\:\p{Cc}]/u.test(segment));
}

export function frozenSourceVersion(value: JsonValue): FrozenSourceVersion | null {
  if (value === null || typeof value !== "object" || Array.isArray(value) || !("format" in value) || value["format"] !== "dmw-source-version/1") return null;
  const version = value as unknown as FrozenSourceVersion;
  const keys = ["format", "source", "commit", "tree", "commit_object", "paths", "entry_count", "selected_count", "selected_bytes", "listing_digest"];
  if (Object.keys(value).length !== keys.length || keys.some((key) => !(key in value)) ||
      typeof version.commit !== "string" || !/^(?:[0-9a-f]{40}|[0-9a-f]{64})$/.test(version.commit) ||
      typeof version.tree !== "string" || !new RegExp(`^[0-9a-f]{${String(version.commit.length)}}$`).test(version.tree) ||
      typeof version.source !== "string" || !/^[^@\s]+@[^@]+$/.test(version.source) || !version.source.endsWith(`@${version.commit}`) ||
      typeof version.commit_object !== "string" || version.commit_object === "" || Buffer.from(version.commit_object, "base64").toString("base64") !== version.commit_object ||
      !Array.isArray(version.paths) || !version.paths.every(plainSourcePath) ||
      ![version.entry_count, version.selected_count, version.selected_bytes].every((count) => Number.isSafeInteger(count) && count >= 0) ||
      version.selected_count > version.entry_count || typeof version.listing_digest !== "string" || !sourceDigestPattern.test(version.listing_digest)) {
    throw new Error("Invalid frozen source version descriptor.");
  }
  return version;
}

export function checkedSourceTreeEntry(value: unknown, hexDigits: 40 | 64): SourceTreeEntry {
  if (value === null || typeof value !== "object") throw new Error("Invalid source tree entry.");
  const entry = value as SourceTreeEntry;
  if (!plainSourcePath(entry.path) || !["100644", "100755", "120000", "160000"].includes(entry.mode) ||
      typeof entry.blob !== "string" || !new RegExp(`^[0-9a-f]{${String(hexDigits)}}$`).test(entry.blob) ||
      !Number.isSafeInteger(entry.size) || entry.size < 0 || (entry.mode === "160000" && entry.size !== 0)) throw new Error("Invalid source tree entry.");
  return { path: entry.path, mode: entry.mode, blob: entry.blob, size: entry.size };
}

export const sourcePageUnits = 128;
export const sourcePageBytes = 4 * 1024 * 1024;
export const sourceUnitBytes = 1024 * 1024;
export const sourceDigestPattern = /^sha256:[0-9a-f]{64}$/;

const frozenScopeValidator = createJsonSchemaValidator<FrozenSourceScope>(frozenSourceScopeSchema, { applyDefaults: true });

/** A tool input that names a frozen source scope, checked against C's contract before anything reads it (C3-09); `null` for any other input. */
export function frozenSourceScope(value: JsonValue): FrozenSourceScope | null {
  if (value === null || typeof value !== "object" || Array.isArray(value) || !("format" in value) || value["format"] !== "dmw-source-scope/1") return null;
  // A copy: the defaults go into it, never into the turn's input, whose digest was checked.
  const checked = frozenScopeValidator.check({ ...value });
  if (!checked.valid) throw new Error("Invalid frozen source scope descriptor.");
  return checked.value;
}

export function checkedSourceUnit(value: FrozenSourceUnit): FrozenSourceUnit {
  if (typeof value.unit !== "string" || value.unit.length === 0 || value.unit.length > 2000 || !["document", "segment", "item", "term", "statement", "record"].includes(value.kind) || !sourceDigestPattern.test(value.text_sha256) || !Number.isSafeInteger(value.size_bytes) || value.size_bytes < 0 || value.size_bytes > sourceUnitBytes) throw new Error("Invalid frozen source unit.");
  return value;
}

import type { JsonValue } from "../toolRunTypes.js";

export interface FrozenSourceScope {
  readonly format: "dmw-source-scope/1";
  readonly scope: JsonValue;
  readonly scope_digest: string;
  readonly unit_count: number;
  readonly content_version: string;
  readonly corpus_version: string | null;
  readonly rendering_version: 1;
}

export interface FrozenSourceUnit {
  readonly unit: string;
  readonly kind: "document" | "segment" | "item" | "term";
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
}

export const sourcePageUnits = 128;
export const sourcePageBytes = 4 * 1024 * 1024;
export const sourceUnitBytes = 1024 * 1024;
export const sourceDigestPattern = /^sha256:[0-9a-f]{64}$/;

export function frozenSourceScope(value: JsonValue): FrozenSourceScope | null {
  if (value === null || typeof value !== "object" || Array.isArray(value) || !("format" in value) || value["format"] !== "dmw-source-scope/1") return null;
  const scope = value as unknown as FrozenSourceScope;
  if (!sourceDigestPattern.test(scope.scope_digest) || !Number.isSafeInteger(scope.unit_count) || scope.unit_count < 0 || value["rendering_version"] !== 1 || typeof scope.content_version !== "string" || !(scope.corpus_version === null || typeof scope.corpus_version === "string")) {
    throw new Error("Invalid frozen source scope descriptor.");
  }
  return scope;
}

export function checkedSourceUnit(value: FrozenSourceUnit): FrozenSourceUnit {
  if (typeof value.unit !== "string" || value.unit.length === 0 || value.unit.length > 2000 || !["document", "segment", "item", "term"].includes(value.kind) || !sourceDigestPattern.test(value.text_sha256) || !Number.isSafeInteger(value.size_bytes) || value.size_bytes < 0 || value.size_bytes > sourceUnitBytes) throw new Error("Invalid frozen source unit.");
  return value;
}

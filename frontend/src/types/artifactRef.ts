import type { components } from "../threads/api.generated";

export type ArtifactRef = components["schemas"]["ArtifactRef"];

function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function nonemptyString(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function sha256(value: unknown): value is string {
  return typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
}

/** Validate URL-authored references before they reach the typed API. */
export function isArtifactRef(value: unknown): value is ArtifactRef {
  if (!record(value) || !nonemptyString(value.kind) || !/^[a-z][a-z0-9_]*$/.test(value.kind)
    || !nonemptyString(value.producer_id) || !sha256(value.sha256)) return false;
  const origin = value.origin;
  if (origin == null) return true;
  if (!record(origin) || !nonemptyString(origin.thread_id) || !nonemptyString(origin.attempt_id)
    || !nonemptyString(origin.item_id) || !nonemptyString(origin.stage_id) || !sha256(origin.sha256)
    || origin.stage_id !== value.producer_id || origin.sha256 !== value.sha256) return false;
  if (origin.draft_revision != null && (typeof origin.draft_revision !== "number"
    || !Number.isSafeInteger(origin.draft_revision) || origin.draft_revision < 1)) return false;
  return origin.created_at == null || nonemptyString(origin.created_at);
}

export function parseArtifactRef(value: string | null | undefined): ArtifactRef | undefined {
  if (!value) return undefined;
  try {
    const reference: unknown = JSON.parse(value);
    return isArtifactRef(reference) ? reference : undefined;
  } catch { return undefined; }
}

/** Optional wire fields may be omitted or null; neither identifies another result. */
export function artifactRefKey(reference: ArtifactRef): string {
  const origin = reference.origin;
  return JSON.stringify([reference.kind, reference.producer_id, reference.sha256, origin ? [
    origin.thread_id, origin.attempt_id, origin.item_id, origin.stage_id, origin.sha256,
    origin.draft_revision ?? null, origin.created_at ?? null,
  ] : null]);
}

export function sameArtifactRef(left: ArtifactRef, right: ArtifactRef): boolean {
  return artifactRefKey(left) === artifactRefKey(right);
}

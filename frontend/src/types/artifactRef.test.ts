import { artifactRefKey, isArtifactRef, parseArtifactRef, sameArtifactRef } from "./artifactRef";
import type { ArtifactRef } from "./artifactRef";

const reference: ArtifactRef = { kind: "model", producer_id: "fictional-producer", sha256: "a".repeat(64), origin: {
  thread_id: "fictional-thread", attempt_id: "fictional-run", item_id: "fictional-item", stage_id: "fictional-producer", sha256: "a".repeat(64),
} };

test("omitted and null optional fields have the same artifact identity", () => {
  const explicitNull = { ...reference, origin: { ...reference.origin!, draft_revision: null, created_at: null } };
  expect(sameArtifactRef(reference, explicitNull)).toBe(true);
  expect(artifactRefKey(reference)).toBe(artifactRefKey(explicitNull));
  expect(sameArtifactRef({ ...reference, origin: undefined }, { ...reference, origin: null })).toBe(true);
  expect(sameArtifactRef({ ...reference, origin: null }, reference)).toBe(false);
});

test("parser preserves exact references and omitted or null optional values", () => {
  expect(isArtifactRef(reference)).toBe(true);
  expect(parseArtifactRef(JSON.stringify(reference))).toEqual(reference);
  const explicitNull = { ...reference, origin: { ...reference.origin!, draft_revision: null, created_at: null } };
  const parsed = parseArtifactRef(JSON.stringify(explicitNull));
  expect(parsed).toEqual(explicitNull);
  expect(sameArtifactRef(parsed!, reference)).toBe(true);
  const dated = { ...reference, origin: { ...reference.origin!, draft_revision: 1, created_at: "2026-01-01T00:00:00Z" } };
  expect(parseArtifactRef(JSON.stringify(dated))).toEqual(dated);
});

test.each(["candidate", "release"])("%s references can omit their origin", kind => {
  const selected: ArtifactRef = { kind, producer_id: kind, sha256: "b".repeat(64) };
  expect(parseArtifactRef(JSON.stringify(selected))).toEqual(selected);
  expect(isArtifactRef({ ...selected, origin: null })).toBe(true);
});

test.each([
  null, false, [], "reference", 1,
  { ...reference, kind: "" }, { ...reference, kind: "Invalid kind" },
  { ...reference, producer_id: "" }, { ...reference, sha256: "a".repeat(63) },
  { ...reference, sha256: "A".repeat(64) }, { ...reference, sha256: 123 },
  { ...reference, origin: [] }, { ...reference, origin: false },
  { ...reference, origin: { ...reference.origin!, thread_id: "" } },
  { ...reference, origin: { ...reference.origin!, attempt_id: 1 } },
  { ...reference, origin: { ...reference.origin!, item_id: null } },
  { ...reference, origin: { ...reference.origin!, stage_id: "another-producer" } },
  { ...reference, origin: { ...reference.origin!, sha256: "b".repeat(64) } },
  { ...reference, origin: { ...reference.origin!, draft_revision: "1" } },
  { ...reference, origin: { ...reference.origin!, draft_revision: 0 } },
  { ...reference, origin: { ...reference.origin!, draft_revision: 1.5 } },
  { ...reference, origin: { ...reference.origin!, draft_revision: Number.MAX_SAFE_INTEGER + 1 } },
  { ...reference, origin: { ...reference.origin!, created_at: 1 } },
  { ...reference, origin: { ...reference.origin!, created_at: "" } },
])("guard and parser reject malformed reference %#", value => {
  expect(isArtifactRef(value)).toBe(false);
  expect(parseArtifactRef(JSON.stringify(value))).toBeUndefined();
});

test.each([undefined, null, "", "{", "undefined"])("parser ignores absent or malformed JSON %#", value => {
  expect(parseArtifactRef(value)).toBeUndefined();
});

test("every populated producing field changes the artifact identity", () => {
  for (const field of ["kind", "producer_id", "sha256"] as const) {
    const changed = { ...reference, [field]: "another-value" };
    expect(sameArtifactRef(reference, changed)).toBe(false);
    expect(artifactRefKey(reference)).not.toBe(artifactRefKey(changed));
  }
  for (const field of ["thread_id", "attempt_id", "item_id", "stage_id", "sha256", "created_at"] as const) {
    expect(sameArtifactRef(reference, { ...reference, origin: { ...reference.origin!, [field]: "another-value" } })).toBe(false);
  }
  expect(sameArtifactRef(reference, { ...reference, origin: { ...reference.origin!, draft_revision: 0 } })).toBe(false);
  expect(sameArtifactRef(reference, { ...reference, origin: { ...reference.origin!, created_at: "" } })).toBe(false);
});

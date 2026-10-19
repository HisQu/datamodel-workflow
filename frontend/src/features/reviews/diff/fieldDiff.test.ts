import { describe, expect, it } from "vitest";
import { canonicalJson, fieldDiff, sameValue } from "./fieldDiff";

describe("fieldDiff", () => {
  it("lists changed, added and removed leaves with dotted paths", () => {
    const before = { name: "Find candidate passages", parameters: { minimum_hits: 1, maximum_units: 80 }, propose: null };
    const after = { name: "Find candidate passages", parameters: { minimum_hits: 2 }, limits: { timeout_seconds: 30 }, propose: null };
    expect(fieldDiff(before, after)).toEqual([
      { path: "limits", kind: "added", before: undefined, after: { timeout_seconds: 30 } },
      { path: "parameters.maximum_units", kind: "removed", before: 80, after: undefined },
      { path: "parameters.minimum_hits", kind: "changed", before: 1, after: 2 },
    ]);
  });

  it("matches a Workflow's steps by key, so an inserted step does not shift the others", () => {
    const decide = { key: "decide", step: "s@1", start: "on_request" };
    const before = { steps: [{ key: "gather", step: "g@1" }, decide] };
    const after = { steps: [{ key: "find", workflow: "w@2" }, { key: "gather", step: "g@1" }, { ...decide, start: "automatic" }] };
    expect(fieldDiff(before, after).map((change) => `${change.kind} ${change.path}`)).toEqual([
      "added steps[find]",
      "changed steps[decide].start",
    ]);
  });

  it("compares a list that fills up entry by entry, matched by id", () => {
    const item = { id: "IAS38-118a", reference: "IAS 38.118(a)" };
    expect(fieldDiff({ items: [] }, { items: [item] })).toEqual([{ path: "items[IAS38-118a]", kind: "added", before: undefined, after: item }]);
    expect(fieldDiff({ items: [item] }, { items: [{ ...item, reference: "IAS 38.118" }] }).map((change) => change.path)).toEqual(["items[IAS38-118a].reference"]);
  });

  it("treats a list of plain values as one leaf", () => {
    expect(fieldDiff({ dmw: ["read_source_text"] }, { dmw: ["read_source_text", "submit_annotations"] })).toEqual([
      { path: "dmw", kind: "changed", before: ["read_source_text"], after: ["read_source_text", "submit_annotations"] },
    ]);
  });

  it("finds nothing between equal definitions written in another member order", () => {
    expect(fieldDiff({ a: 1, b: { c: [1, 2] } }, { b: { c: [1, 2] }, a: 1 })).toEqual([]);
    expect(sameValue({ a: undefined, b: 1 }, { b: 1 })).toBe(true);
  });
});

describe("canonicalJson", () => {
  it("sorts members at every depth and drops undefined ones", () => {
    expect(canonicalJson({ b: 1, a: { d: undefined, c: [{ z: 1, y: 2 }] } })).toBe(
      '{\n  "a": {\n    "c": [\n      {\n        "y": 2,\n        "z": 1\n      }\n    ]\n  },\n  "b": 1\n}',
    );
  });
});

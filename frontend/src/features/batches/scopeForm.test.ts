import { describe, expect, it } from "vitest";
import { documentKeys, scopeOf } from "./scopeForm";

describe("scopeOf", () => {
  it("names the whole corpus, chosen documents or a metadata filter", () => {
    expect(scopeOf({ documents: { kind: "corpus" }, segmentType: "" })).toEqual({ scope: { corpus: "bound" } });
    expect(scopeOf({ documents: { kind: "documents", keysText: "1/1\n 1/2, 1/1\n" }, segmentType: "" })).toEqual({
      scope: { documents: ["1/1", "1/2"] },
    });
    expect(scopeOf({ documents: { kind: "metadata", field: "volume", value: " 3 " }, segmentType: "" })).toEqual({
      scope: { metadata: { volume: "3" } },
    });
  });

  it("narrows to segments of one type inside the chosen documents", () => {
    expect(scopeOf({ documents: { kind: "corpus" }, segmentType: "scene" })).toEqual({
      scope: { segments: { type: "scene", within: { corpus: "bound" } } },
    });
  });

  it("says what is missing instead of guessing", () => {
    expect(scopeOf({ documents: { kind: "documents", keysText: " \n," }, segmentType: "" })).toEqual({ problem: "noDocuments" });
    expect(scopeOf({ documents: { kind: "metadata", field: "volume", value: "" }, segmentType: "" })).toEqual({ problem: "noMetadata" });
    expect(scopeOf({ documents: { kind: "corpus" }, segmentType: "Scene 1" })).toEqual({ problem: "segmentType" });
  });

  it("reads keys separated by lines or commas", () => {
    expect(documentKeys("a, b\nc\n\n a")).toEqual(["a", "b", "c"]);
  });
});

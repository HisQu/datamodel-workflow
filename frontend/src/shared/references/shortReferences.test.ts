import { describe, expect, it } from "vitest";
import { iriLocalName, shortReference } from "./shortReferences";

const ITEM = "0b7f4c1e-2a3d-4e5f-8a9b-0c1d2e3f4a5b";
const COMMIT = "6685aa0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f";

describe("shortReference", () => {
  it("shows a versioned reference by its version", () => {
    expect(shortReference("version", `${ITEM}@${COMMIT}`)).toBe("6685aa");
  });

  it("shows a bare version by its first characters", () => {
    expect(shortReference("version", COMMIT)).toBe("6685aa");
  });

  it("shortens Git object IDs only", () => {
    expect(shortReference("gitObject", COMMIT)).toBe("6685aa0");
    expect(shortReference("gitObject", "main")).toBe("main");
  });

  it("shows an item ID by the first group of its UUID, with or without a version", () => {
    expect(shortReference("itemId", ITEM)).toBe("0b7f4c1e");
    expect(shortReference("itemId", `${ITEM}@${COMMIT}`)).toBe("0b7f4c1e");
  });
});

describe("iriLocalName", () => {
  it.each([
    ["http://example.org/onto#Monk", "Monk"],
    ["http://example.org/onto/Abbey", "Abbey"],
    ["urn:isbn:42", "42"],
    ["rdf:type", "type"],
    ["http://example.org/onto/", "http://example.org/onto/"],
    ["Monk", "Monk"],
  ])("%s → %s", (iri, name) => {
    expect(iriLocalName(iri)).toBe(name);
  });
});

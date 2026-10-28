import { describe, expect, it } from "vitest";
import { termOfMessage } from "./frameMessages";

describe("termOfMessage", () => {
  it("reads the IRI of a term link's message", () => {
    expect(termOfMessage({ type: "dmw-term", iri: "https://example.org/fictional#Petition" })).toBe("https://example.org/fictional#Petition");
  });

  it("ignores anything else a framed page posts", () => {
    expect(termOfMessage("dmw-term")).toBeNull();
    expect(termOfMessage({ type: "navigate", iri: "https://example.org/fictional#Petition" })).toBeNull();
    expect(termOfMessage({ type: "dmw-term", iri: "not an iri" })).toBeNull();
    expect(termOfMessage({ type: "dmw-term", iri: `https://example.org/${"a".repeat(2000)}` })).toBeNull();
  });
});

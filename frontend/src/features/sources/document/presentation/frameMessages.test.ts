import { describe, expect, it } from "vitest";
import { resultOfStatement, statementOfMessage, termOfMessage } from "./frameMessages";

describe("termOfMessage", () => {
  it("reads the IRI of a term link's message", () => {
    expect(termOfMessage({ type: "dmw-term", iri: "https://example.org/fictional#Petition" })).toBe("https://example.org/fictional#Petition");
  });

  it("ignores anything else a framed page posts", () => {
    expect(termOfMessage("dmw-term")).toBeNull();
    expect(termOfMessage({ type: "navigate", iri: "https://example.org/fictional#Petition" })).toBeNull();
    expect(termOfMessage({ type: "dmw-statement", iri: "https://example.org/fictional#Petition" })).toBeNull();
    expect(termOfMessage({ type: "dmw-term", iri: "not an iri" })).toBeNull();
    expect(termOfMessage({ type: "dmw-term", iri: `https://example.org/${"a".repeat(2000)}` })).toBeNull();
  });
});

describe("a statement's click", () => {
  // Spec: F84 D-07: a statement on the regest page opens its result beside; only a result
  // of the document shown opens.
  const result = { source: "t1#7", iri: "https://example.org/id/extractions/t1/7" };
  const other = { source: "t1#17", iri: "https://example.org/id/extractions/t1/17" };

  it("opens the result the statement belongs to", () => {
    const iri = statementOfMessage({ type: "dmw-statement", iri: `${result.iri}/statements/3` });
    expect(iri).not.toBeNull();
    expect(resultOfStatement(iri ?? "", [other, result])).toBe(result);
  });

  it("opens nothing for a statement of no result of the document", () => {
    expect(resultOfStatement("https://example.org/id/extractions/t9/7/statements/1", [result, other])).toBeNull();
    expect(resultOfStatement(`${result.iri}7/statements/1`, [result])).toBeNull();
  });
});

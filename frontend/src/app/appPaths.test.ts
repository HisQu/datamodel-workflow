import { describe, expect, it } from "vitest";
import { appPaths, parseDocumentAddress } from "./appPaths";

// Fictional identifiers in the server's forms: a UUIDv7 item ID and a Git blob ID.
const DOCUMENT_ID = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a";
const BLOB_ID = "3b18e512dba79e4c8300dd08aeb37f8e728b8dad";

describe("document addresses", () => {
  it("reads an ID with a version", () => {
    expect(parseDocumentAddress(`${DOCUMENT_ID}@${BLOB_ID}`)).toEqual({
      documentId: DOCUMENT_ID,
      version: BLOB_ID,
    });
  });

  it("reads an ID without a version as the latest version", () => {
    expect(parseDocumentAddress(DOCUMENT_ID)).toEqual({ documentId: DOCUMENT_ID, version: null });
  });

  it.each([
    ["missing", undefined],
    ["empty", ""],
    ["an empty ID", `@${BLOB_ID}`],
    ["an empty version", `${DOCUMENT_ID}@`],
    ["two versions", `${DOCUMENT_ID}@${BLOB_ID}@${BLOB_ID}`],
    ["white space inside", `${DOCUMENT_ID} @${BLOB_ID}`],
  ])("rejects %s", (_case, segment) => {
    expect(parseDocumentAddress(segment)).toBeNull();
  });

  it("builds a path that reads back to the same address", () => {
    const address = { documentId: DOCUMENT_ID, version: BLOB_ID };
    const path = appPaths.sourceDocument(address);
    expect(path).toBe(`/sources/${DOCUMENT_ID}@${BLOB_ID}`);
    const segment = decodeURIComponent(path.slice("/sources/".length));
    expect(parseDocumentAddress(segment)).toEqual(address);
  });

  it("percent-encodes characters that would break the path", () => {
    expect(appPaths.sourceDocument({ documentId: "a/b c", version: null })).toBe("/sources/a%2Fb%20c");
  });
});

describe("ontology paths", () => {
  it("puts the version and an encoded term IRI in the path", () => {
    expect(
      appPaths.ontology({ version: "1.4.0", termIri: "http://example.org/onto#Person" }),
    ).toBe("/ontology/1.4.0/terms/http%3A%2F%2Fexample.org%2Fonto%23Person");
  });

  it("leaves out the term when none is selected", () => {
    expect(appPaths.ontology({ version: "1.4.0", termIri: null })).toBe("/ontology/1.4.0");
    expect(appPaths.ontology()).toBe("/ontology");
  });
});

import { describe, expect, it } from "vitest";
import {
  formatDocumentAddress,
  formatSegmentRef,
  parseCollectionVersionRef,
  parseContentAddress,
  parseDocumentAddress,
  parseDocumentVersionRef,
} from "./contentReferences";

// Fictional identifiers in the server's forms: UUIDv7 item and corpus IDs, Git object IDs.
const DOCUMENT_ID = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a";
const BLOB_ID = "3b18e512dba79e4c8300dd08aeb37f8e728b8dad";
const CORPUS_ID = "0192f0c1-7a3e-7c4d-9b1a-000000000001";
const COMMIT_ID = "9c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d";

describe("document addresses", () => {
  it("reads an ID with a version, and an ID alone as the latest version", () => {
    expect(parseDocumentAddress(`${DOCUMENT_ID}@${BLOB_ID}`)).toEqual({ documentId: DOCUMENT_ID, version: BLOB_ID });
    expect(parseDocumentAddress(DOCUMENT_ID)).toEqual({ documentId: DOCUMENT_ID, version: null });
  });

  it.each([
    ["missing", undefined],
    ["empty", ""],
    ["an empty ID", `@${BLOB_ID}`],
    ["an empty version", `${DOCUMENT_ID}@`],
    ["two versions", `${DOCUMENT_ID}@${BLOB_ID}@${BLOB_ID}`],
    ["white space inside", `${DOCUMENT_ID} @${BLOB_ID}`],
  ])("rejects %s", (_case, text) => {
    expect(parseDocumentAddress(text)).toBeNull();
  });

  it("writes what it reads", () => {
    for (const text of [DOCUMENT_ID, `${DOCUMENT_ID}@${BLOB_ID}`]) {
      const address = parseDocumentAddress(text);
      expect(address === null ? null : formatDocumentAddress(address)).toBe(text);
    }
  });
});

describe("exact references", () => {
  it("reads a document version reference only with a version", () => {
    expect(parseDocumentVersionRef(`${DOCUMENT_ID}@${BLOB_ID}`)).toEqual({ documentId: DOCUMENT_ID, version: BLOB_ID });
    expect(parseDocumentVersionRef(DOCUMENT_ID)).toBeNull();
  });

  it("reads a corpus version reference", () => {
    expect(parseCollectionVersionRef(`${CORPUS_ID}@${COMMIT_ID}`)).toEqual({ collectionId: CORPUS_ID, commit: COMMIT_ID });
    expect(parseCollectionVersionRef(CORPUS_ID)).toBeNull();
  });

  it("writes a segment reference in the server's form", () => {
    expect(formatSegmentRef({ documentId: DOCUMENT_ID, version: BLOB_ID }, "subentry.2/sentence.1")).toBe(
      `${DOCUMENT_ID}@${BLOB_ID}#subentry.2/sentence.1`,
    );
  });
});

describe("content addresses as users type them", () => {
  it("reads a segment reference into its document and segment path", () => {
    expect(parseContentAddress(` ${DOCUMENT_ID}@${BLOB_ID}#subentry.2 `)).toEqual({
      document: { documentId: DOCUMENT_ID, version: BLOB_ID },
      segmentPath: "subentry.2",
    });
  });

  it("reads a document without a segment", () => {
    expect(parseContentAddress(DOCUMENT_ID)).toEqual({
      document: { documentId: DOCUMENT_ID, version: null },
      segmentPath: null,
    });
  });

  it.each([
    ["an empty segment path", `${DOCUMENT_ID}@${BLOB_ID}#`],
    ["two segment separators", `${DOCUMENT_ID}@${BLOB_ID}#head#head`],
    ["no document", "#head"],
  ])("rejects %s", (_case, text) => {
    expect(parseContentAddress(text)).toBeNull();
  });
});

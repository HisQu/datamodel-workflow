import { describe, expect, it } from "vitest";
import { parseDocumentAddress } from "../references/contentReferences";
import { appPaths, entryNumberOfFragment, pathOfRenamedSection, segmentPathOfFragment } from "./appPaths";

// Fictional identifiers in the server's forms: a UUIDv7 item ID and a Git blob ID.
const DOCUMENT_ID = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a";
const BLOB_ID = "3b18e512dba79e4c8300dd08aeb37f8e728b8dad";

describe("document paths", () => {
  it("builds a path that reads back to the same address", () => {
    const address = { documentId: DOCUMENT_ID, version: BLOB_ID };
    const path = appPaths.sourceDocument(address);
    expect(path).toBe(`/documents/${DOCUMENT_ID}@${BLOB_ID}`);
    const segment = decodeURIComponent(path.slice("/documents/".length));
    expect(parseDocumentAddress(segment)).toEqual(address);
  });

  it("puts a segment in the fragment, so the address reads as the segment reference", () => {
    const path = appPaths.sourceDocument({ documentId: DOCUMENT_ID, version: BLOB_ID }, "subentry.2/sentence.1");
    expect(path).toBe(`/documents/${DOCUMENT_ID}@${BLOB_ID}#subentry.2/sentence.1`);
    expect(segmentPathOfFragment("#subentry.2/sentence.1")).toBe("subentry.2/sentence.1");
    expect(segmentPathOfFragment("")).toBeNull();
  });

  it("percent-encodes characters that would break the path", () => {
    expect(appPaths.sourceDocument({ documentId: "a/b c", version: null })).toBe("/documents/a%2Fb%20c");
  });
});

describe("addresses from before a section's rename (WA-7, I-10)", () => {
  it("keep the rest of the path, the query and the fragment", () => {
    expect(pathOfRenamedSection("/sources", "", "")).toBe("/documents");
    expect(pathOfRenamedSection("/sources/import", "?corpus=c", "")).toBe("/documents/import?corpus=c");
    expect(pathOfRenamedSection(`/sources/${DOCUMENT_ID}@${BLOB_ID}`, "", "#subentry.2")).toBe(`/documents/${DOCUMENT_ID}@${BLOB_ID}#subentry.2`);
    expect(pathOfRenamedSection("/ontology", "", "")).toBe("/data-model");
    expect(pathOfRenamedSection("/ontology/c9/terms/t", "?pane=relations", "")).toBe("/data-model/c9/terms/t?pane=relations");
    expect(pathOfRenamedSection("/ontology/releases/d1", "", "#version-2")).toBe("/data-model/releases/d1#version-2");
    expect(pathOfRenamedSection("/data", "?state=accepted", "")).toBe("/data-model/instances?state=accepted");
    expect(pathOfRenamedSection("/data/extractions/t1/9", "?revision=2", "")).toBe("/data-model/instances/t1/9?revision=2");
  });
});

describe("project settings paths", () => {
  it("put the project in the path", () => {
    expect(appPaths.projectSettings("a project")).toBe("/projects/a%20project/settings");
  });
});

describe("ontology paths", () => {
  it("puts the version and an encoded term IRI in the path", () => {
    expect(
      appPaths.ontology({ version: "1.4.0", termIri: "http://example.org/onto#Person" }),
    ).toBe("/data-model/1.4.0/terms/http%3A%2F%2Fexample.org%2Fonto%23Person");
  });

  it("leaves out the term when none is selected", () => {
    expect(appPaths.ontology({ version: "1.4.0", termIri: null })).toBe("/data-model/1.4.0");
    expect(appPaths.ontology()).toBe("/data-model");
  });
});

describe("thread paths", () => {
  const THREAD_ID = "0192f0c6-0000-7000-8000-00000000000a";

  it("cites an entry in the fragment, as the reference <thread>#<number> reads", () => {
    expect(appPaths.thread(THREAD_ID, 12)).toBe(`/threads/${THREAD_ID}#12`);
    expect(entryNumberOfFragment("#12")).toBe(12);
    expect(entryNumberOfFragment("#0")).toBeNull();
    expect(entryNumberOfFragment("#subentry.2")).toBeNull();
  });
});

describe("Workflow paths", () => {
  it("puts the Workflow version in one readable path segment", () => {
    expect(appPaths.workflow(`${DOCUMENT_ID}@${BLOB_ID}`)).toBe(`/workflows/${DOCUMENT_ID}@${BLOB_ID}`);
    expect(appPaths.workflowEdit(`${DOCUMENT_ID}@${BLOB_ID}`)).toBe(`/workflows/${DOCUMENT_ID}@${BLOB_ID}?mode=edit`);
    expect(appPaths.workflows()).toBe("/workflows");
    expect(appPaths.workflows("artifacts")).toBe("/workflows?tab=artifacts");
    expect(appPaths.newStep()).toBe("/workflows/new/step");
    expect(appPaths.itemEdit(`${DOCUMENT_ID}@${BLOB_ID}`)).toBe(`/items/${DOCUMENT_ID}@${BLOB_ID}/edit`);
  });
});

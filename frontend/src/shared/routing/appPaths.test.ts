import { describe, expect, it } from "vitest";
import { parseDocumentAddress } from "../references/contentReferences";
import { appPaths, entryNumberOfFragment, isOutsideProjects, pathOfRenamedSection, placeAddress, projectAddressOf, segmentPathOfFragment } from "./appPaths";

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

// Spec: Q-37 (decided 20 Oct): "a link must name everything needed to open the same item again (NFR-16), and users
// can work in two projects in two tabs": every working route names its project, `/p/<project>/…`.
describe("project addresses", () => {
  it("name the project before the place, with the place's query and fragment kept", () => {
    expect(placeAddress("project-a", appPaths.thread("run-1", 12))).toBe("/p/project-a/threads/run-1#12");
    expect(placeAddress("a project", appPaths.projectSettingsAccess("person-1"))).toBe("/p/a%20project/settings/access?person=person-1");
    expect(projectAddressOf("/p/a%20project/settings/access?person=person-1")).toEqual({ projectSegment: "a project", place: "/settings/access?person=person-1" });
  });

  it("read no project from an address that names none, and the inner one from an address followed as a place", () => {
    expect(projectAddressOf(appPaths.thread("run-1"))).toBeNull();
    expect(projectAddressOf("/profile")).toBeNull();
    expect(projectAddressOf("/p/project-a/p/project-b/documents")).toEqual({ projectSegment: "project-b", place: "/documents" });
  });

  it("tell the pages outside every project from the places in one", () => {
    for (const outside of [appPaths.profile(), appPaths.projects(), appPaths.administrationGroups(), appPaths.connectorPairing(), "/projects/p1/settings/rules"]) {
      expect(isOutsideProjects(outside)).toBe(true);
    }
    for (const place of [appPaths.sources(), appPaths.thread("run-1"), appPaths.item("item@v1"), appPaths.projectSettings(), appPaths.ontology()]) {
      expect(isOutsideProjects(place)).toBe(false);
    }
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
    expect(appPaths.workflows()).toBe("/workflows");
    expect(appPaths.workflows("artifacts")).toBe("/workflows?tab=artifacts");
    expect(appPaths.newStep()).toBe("/workflows/new/step");
  });
});

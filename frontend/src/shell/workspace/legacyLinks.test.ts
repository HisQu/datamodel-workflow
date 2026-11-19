import { describe, expect, it } from "vitest";
import { currentPlaceOf, placeSavedRoute, projectForPlace, subjectRoute, thingNamedBy, translateLegacyLink } from "./legacyLinks";

const at = (path: string) => {
  const url = new URL(path, "http://app.invalid");
  return { pathname: url.pathname, search: url.search, hash: url.hash };
};

describe("old links that named two pages (WA-10, F90)", () => {
  it("leaves addresses of one page alone", () => {
    expect(translateLegacyLink(at("/documents/d1@v1?x=1#2"))).toBeNull();
  });

  it("opens the split view's second page beside the first, keeping the first's query and fragment", () => {
    expect(translateLegacyLink(at("/threads/t?unit=t1&split=%2Fsources%2Fd1%3Fversion%3D2#12"))).toEqual({
      kind: "pair",
      main: "/threads/t?unit=t1#12",
      side: "/sources/d1?version=2",
    });
  });

  it("opens no page from a `split` outside the app, and never a third one", () => {
    expect(translateLegacyLink(at("/threads/t?split=https%3A%2F%2Fexample.org"))).toEqual({ kind: "pair", main: "/threads/t", side: null });
    expect(translateLegacyLink(at(`/threads/t?split=${encodeURIComponent("/reviews?split=/data")}`))).toEqual({ kind: "pair", main: "/threads/t", side: "/reviews" });
  });

  it("puts the Thread beside a document, keeping the pinned version and the segment", () => {
    expect(translateLegacyLink(at("/documents/d1@v1?beside=thread&thread=t7#chapter.2"))).toEqual({
      kind: "pair",
      main: "/documents/d1@v1#chapter.2",
      side: "/threads/t7",
    });
  });

  it("puts the ontology route beside a page, with the term it showed", () => {
    expect(translateLegacyLink(at("/threads/t1?beside=ontology&ontologyVersion=c9&term=https%3A%2F%2Fx.org%2FT&pane=relations#12"))).toEqual({
      kind: "pair",
      main: "/threads/t1#12",
      side: "/data-model/c9/terms/https%3A%2F%2Fx.org%2FT?pane=relations",
    });
  });

  it("asks the server for a Thread's subject, keeping the entry anchor", () => {
    expect(translateLegacyLink(at("/threads/t1?beside=source#4"))).toEqual({ kind: "subjectOfThread", main: "/threads/t1#4", threadId: "t1" });
    expect(subjectRoute("d1@v1#chapter.2")).toBe("/documents/d1@v1#chapter.2");
    expect(subjectRoute(null)).toBeNull();
  });

  it("survives a malformed Thread address", () => {
    expect(() => translateLegacyLink(at("/threads/%E0%A4%A?beside=source#4"))).not.toThrow();
  });

  it("keeps a `split` the address already has", () => {
    expect(translateLegacyLink(at("/threads/t1?beside=source&split=%2Fworkflows"))).toEqual({ kind: "pair", main: "/threads/t1", side: "/workflows" });
  });
});

// Spec: Q-37 and the orchestrator's answer of 19 Nov: every stored or bookmarked address without a project still
// opens: by the thing it names, else the project last worked in, else the one project the person sees, else the
// person chooses; never a guess between two projects.
describe("addresses from before the project was part of every address (Q-37)", () => {
  const OPENABLE = ["project-a", "project-b"];

  it("opens a Run, its entry, its graph and a result of it in the Run's own project", () => {
    for (const path of ["/threads/run-1", "/threads/run-1/graph", "/data-model/instances/run-1/4"]) {
      expect(thingNamedBy(path)).toEqual({ kind: "run", threadId: "run-1" });
    }
    expect(projectForPlace(["project-b"], "project-a", OPENABLE)).toEqual({ kind: "open", projectId: "project-b" });
  });

  it("brings a saved tab back in the project it showed, unless it names a thing that knows its own, under its current section", () => {
    expect(placeSavedRoute("project-a", "/workflows")).toBe("/p/project-a/workflows");
    expect(placeSavedRoute("project-a", "/threads/run-1#4")).toBe("/threads/run-1#4");
    expect(placeSavedRoute("project-a", "/sources/doc-1@v2")).toBe("/documents/doc-1@v2");
    expect(placeSavedRoute(null, "/workflows")).toBe("/workflows");
  });

  it("opens a change set under review and an import proposal in the change set's own project", () => {
    expect(thingNamedBy("/reviews/change-1")).toEqual({ kind: "review", changeSetId: "change-1" });
    expect(thingNamedBy("/import-proposals/change-2")).toEqual({ kind: "importProposal", changeSetId: "change-2" });
  });

  it("opens a document in the project whose corpus holds it, at its version or its latest", () => {
    expect(thingNamedBy(currentPlaceOf(at("/sources/doc-1@v2")))).toEqual({ kind: "document", documentId: "doc-1", version: "v2" });
    expect(thingNamedBy("/documents/doc-1")).toEqual({ kind: "document", documentId: "doc-1", version: null });
    expect(thingNamedBy("/documents/import")).toBeNull();
  });

  it("opens a term, an item and a section, which name no project, in the project last worked in", () => {
    // Work in preparation (`/threads/new`) is no Run: its page opens it in its intent's project.
    for (const path of ["/data-model/v1/terms/t", "/items/step@v2", "/documents", "/threads", "/threads/new"]) expect(thingNamedBy(path)).toBeNull();
    expect(projectForPlace(null, "project-b", OPENABLE)).toEqual({ kind: "open", projectId: "project-b" });
  });

  it("opens the one project the person sees without a project last worked in, and otherwise lets them choose", () => {
    expect(projectForPlace(null, null, ["project-a"])).toEqual({ kind: "open", projectId: "project-a" });
    expect(projectForPlace(null, null, OPENABLE)).toEqual({ kind: "choose", choices: OPENABLE });
    // A project last worked in that the person can't open any more is no answer either.
    expect(projectForPlace(null, "project-gone", OPENABLE)).toEqual({ kind: "choose", choices: OPENABLE });
  });

  it("never guesses between two projects a thing names, and opens a thing's project the person can't open there, to say so", () => {
    expect(projectForPlace(OPENABLE, null, OPENABLE)).toEqual({ kind: "choose", choices: OPENABLE });
    expect(projectForPlace(OPENABLE, "project-b", OPENABLE)).toEqual({ kind: "open", projectId: "project-b" });
    expect(projectForPlace(["project-closed"], "project-a", OPENABLE)).toEqual({ kind: "open", projectId: "project-closed" });
  });
});

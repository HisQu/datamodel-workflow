import { describe, expect, it } from "vitest";
import { appPaths, ROUTE_PATTERNS } from "./appPaths";
import { isOutsideProjects, scopeOfPattern, thingNamedBy } from "./routeScopes";

// Spec: Q-37 (decided 20 Oct): "a link must name everything needed to open the same item again (NFR-16), and users
// can work in two projects in two tabs". The orchestrator's decision of 19 Nov: ROUTE_SCOPES says for each route one
// of: outside, a project's section, or a thing of a named kind.
describe("where routes live (Q-37)", () => {
  it("tells the pages outside every project from the places in one", () => {
    for (const outside of [
      appPaths.profile(),
      appPaths.profileMemories(),
      appPaths.projects(),
      appPaths.administrationGroups(),
      appPaths.connectorPairing(),
      "/projects/p1/settings/rules",
    ]) {
      expect(isOutsideProjects(outside)).toBe(true);
    }
    for (const place of [
      appPaths.sources(),
      appPaths.thread("run-1"),
      appPaths.item("item@v1"),
      appPaths.projectSettings(),
      appPaths.ontology(),
    ]) {
      expect(isOutsideProjects(place)).toBe(false);
    }
  });

  it("names the thing each thing route names, by its kind, and none for a section", () => {
    const named: [string, string, string][] = [
      ["/threads/run-1", "run", "run-1"],
      ["/threads/run-1/graph", "run", "run-1"],
      ["/threads/run-1/host-offers/offer-1", "hostOffer", "run-1/offer-1"],
      ["/data-model/instances/run-1/4", "result", "run-1#4"],
      ["/batches/batch-1/vitae/2", "batch", "batch-1"],
      ["/reviews/change-1", "review", "change-1"],
      ["/import-proposals/change-2", "importProposal", "change-2"],
      ["/data-model/releases/dataset-1", "release", "dataset-1"],
      ["/documents/doc-1@v2", "document", "doc-1@v2"],
      ["/data-model/c0ffee/terms/term", "dataModelVersion", "c0ffee"],
      ["/items/step@v2/edit", "item", "step@v2"],
      ["/workflows/flow@v3", "item", "flow@v3"],
    ];
    for (const [path, kind, id] of named) expect(thingNamedBy(path)).toEqual({ kind, id });
    // A result is named by its whole key, so a later revision is another thing; revision 0 is the result itself.
    expect(thingNamedBy("/data-model/instances/run-1/4", "?revision=2")).toEqual({ kind: "result", id: "run-1#4/r2" });
    expect(thingNamedBy("/data-model/instances/run-1/4", "?revision=0")).toEqual({ kind: "result", id: "run-1#4" });
    // Work in preparation is no Run yet: its query names its project.
    expect(thingNamedBy("/threads/new/", "?intent=%7B%7D&request=r1")).toEqual({
      kind: "preparation",
      id: "?intent=%7B%7D&request=r1",
    });
    // Spec: the fix check of 19 Nov (P2): the Data model showing a Run's slice (F95) is that Run's place, whichever data model version it names.
    for (const path of ["/data-model", "/data-model/c0ffee", "/data-model/c0ffee/terms/term"]) {
      expect(thingNamedBy(path, "?slice=run-1.4")).toEqual({ kind: "run", id: "run-1" });
    }
    expect(thingNamedBy("/data-model", "?slice=not-a-slice")).toBeNull();
    // A router prefers a fixed segment to a parameter, and so does this.
    for (const section of [
      "/documents/import",
      "/data-model/instances",
      "/workflows/new/step",
      "/threads",
      "/documents",
      "/profile/memories",
    ]) {
      expect(thingNamedBy(section)).toBeNull();
    }
  });

  it("says where every pattern lives, and refuses a path that is no route", () => {
    for (const pattern of Object.values(ROUTE_PATTERNS)) expect(() => scopeOfPattern(pattern)).not.toThrow();
    expect(() => scopeOfPattern("/no-such-route")).toThrow();
  });
});

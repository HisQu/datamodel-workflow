import { describe, expect, it } from "vitest";
import { readOntologyTermListing } from "./ontologyApi";

const listing = (extra: Record<string, unknown>) => ({ version: "content@" + "c".repeat(40), modules: [], terms: [], ...extra });

// Spec: b89, the orchestrator's notice of 4 Nov: GET .../ontology/terms gains the additive field
// `namespaces: [{prefix, namespace}]`, the namespaces the model's modules declare; the web reads it as optional, so a
// server without it still reads as declaring none.
describe("readOntologyTermListing", () => {

  it("reads a listing without the field as declaring none", () => {
    expect(readOntologyTermListing(listing({})).namespaces).toEqual([]);
    // reads the pinned repositories as module B groups them, with the branch each follows.
    {
      const repositories = [{ repository: "https://example.invalid/harbour/ontology", ref: "main" }, { repository: "https://example.invalid/tides/ontology", ref: null }];
      expect(readOntologyTermListing(listing({ upstream_repositories: repositories })).upstreamRepositories).toEqual(repositories);
      expect(readOntologyTermListing(listing({})).upstreamRepositories).toEqual([]);
    }
  });
});

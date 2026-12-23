import { describe, expect, it } from "vitest";

import { readDatasetVersion } from "./knowledgeDataDecoders";

/** A dataset version as the server answers `POST /datasets/{id}/versions` (fictional). */
function versionBody(coreOntology: unknown): unknown {
  return {
    iri: "https://dmw.example/data/datasets/d1/versions/1",
    release: {
      dataset_id: "d1",
      number: 1,
      project_id: "p1",
      metadata: { title: "Fictional letters", description: "", licence: "CC-BY-4.0", keywords: ["letters"] },
      members: [{ extraction: "t1#4", assertion_digest: "a", provenance_digest: "b", accepted_by: "c" }],
      decisions: [],
      mapping: { mapping_version: "dmw-provenance@1", core_ontology: coreOntology, terms: {} },
      iri_base: "https://dmw.example/data/",
      created_by: "u1",
      created_at: "2026-10-21T10:00:00Z",
    },
    package_digest: "sha256:0",
    package_quads: 293,
  };
}

describe("a dataset version (F-5)", () => {
  it("reads a version whose mapping names no core ontology, as the shipped mapping does", () => {
    const version = readDatasetVersion(versionBody(null));
    expect(version).toMatchObject({ number: 1, members: ["t1#4"], coreOntology: null, packageQuads: 293 });
    // reads a version whose mapping names a core ontology.
    {
      const core = {
        iri: "https://ontology.example/core",
        version_iri: "https://ontology.example/core/1",
        repository: "https://git.example/core",
        branch: "main",
        commit: "0".repeat(40),
      };
      expect(readDatasetVersion(versionBody(core)).coreOntology).toEqual({
        versionIri: core.version_iri,
        commit: core.commit,
      });
    }
  });
});

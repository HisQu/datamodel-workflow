import { describe, expect, it } from "vitest";
import type { OntologyModule } from "../../../api/content/ontologyApi";
import { moduleGroups, moduleShowing } from "./moduleGroups";

const module = (
  itemId: string,
  graph: OntologyModule["graph"],
  library: string | null,
  core = false,
): OntologyModule => ({
  reference: `${itemId}@1`,
  itemId,
  name: itemId,
  graph,
  core,
  library: library === null ? null : { projectId: library, version: `${library}-content@1` },
  release: null,
  upstream: null,
  missingImports: [],
  header: null,
});

describe("the modules a version sees (D-08, H-09)", () => {
  it("are the project's own, then each pinned library's, the DMW basis known by the closure's core", () => {
    const { own, inherited } = moduleGroups([
      module("draft", "model", null),
      module("process", "process", "dmw", true),
      module("terms", "model", "dmw"),
      // A library extending the process ontology is no basis (Sol r1 P3).
      module("fictional-module", "process", "fictional-library"),
    ]);

    expect(own.map((entry) => entry.itemId)).toEqual(["draft"]);
    expect(
      inherited.map((group) => [group.libraryProjectId, group.isDmwBasis, group.modules.map((entry) => entry.itemId)]),
    ).toEqual([
      ["dmw", true, ["process", "terms"]],
      ["fictional-library", false, ["fictional-module"]],
    ]);
  });
});

describe("a term picked in the search opens in a view that holds it (Sol r1, r2)", () => {
  const modules = [module("draft", "model", null), module("process", "process", "dmw", true)];

  it("the inherited module that declares it, since the project's own view doesn't hold it", () => {
    expect(moduleShowing(modules, "process@1")).toBe("process");
    // the project's own view for its own term, whatever module was chosen before.
    expect(moduleShowing(modules, "draft@1")).toBeNull();
  });
});

import { describe, expect, it } from "vitest";
import type { OntologyModule } from "../../../api/content/ontologyApi";
import { moduleGroups } from "./moduleGroups";

const module = (itemId: string, graph: OntologyModule["graph"], library: string | null): OntologyModule => ({
  reference: `${itemId}@1`,
  itemId,
  name: itemId,
  graph,
  library: library === null ? null : { projectId: library, version: `${library}-content@1` },
});

describe("the modules a version sees (D-08, H-09)", () => {
  it("are the project's own, then each pinned library's, the DMW basis known by its process ontology", () => {
    const { own, inherited } = moduleGroups([
      module("draft", "model", null),
      module("process", "process", "dmw"),
      module("terms", "model", "dmw"),
      module("fictional-module", "model", "fictional-library"),
    ]);

    expect(own.map((entry) => entry.itemId)).toEqual(["draft"]);
    expect(inherited.map((group) => [group.libraryProjectId, group.isDmwBasis, group.modules.map((entry) => entry.itemId)])).toEqual([
      ["dmw", true, ["process", "terms"]],
      ["fictional-library", false, ["fictional-module"]],
    ]);
  });
});

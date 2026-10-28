import { expect, it } from "vitest";
import type { WorkflowSummary } from "../../../../api/content/workflowsApi";
import { workflowGroups } from "./workflowGroups";

const workflow = (id: string, facts: Partial<WorkflowSummary> = {}): WorkflowSummary => ({
  reference: `${id}@1`, name: id, description: "", stepCount: 1, readsSourceVersion: false, runsInProject: true, outputTypes: [], purpose: null,
  library: null, fromBasis: false, partOf: [], ...facts,
});

it("groups by what the listing says a Workflow is, a starred one only under favourites (F97)", () => {
  const listed = [
    workflow("modelling", { fromBasis: true }),
    workflow("prepare", { fromBasis: true, partOf: [{ reference: "modelling@1", name: "modelling" }] }),
    workflow("render", { library: "fictional-library" }),
    workflow("own"),
    workflow("guideline", { fromBasis: true }),
    workflow("unnamed-basis", { fromBasis: true, runsInProject: false }),
  ];
  const groups = workflowGroups(listed, new Set(["guideline"])).map((group) => [group.name, group.workflows.map((item) => item.name), group.folded, group.marksOrigin]);
  expect(groups).toEqual([
    ["favourites", ["guideline"], false, true],
    ["project", ["render", "own"], false, false],
    // Those the project runs come first.
    ["basis", ["modelling", "unnamed-basis"], false, false],
    // Favourites and parts mark where each comes from, as their heading doesn't.
    ["parts", ["prepare"], true, true],
  ]);
  expect(workflowGroups([workflow("own")], new Set()).map((group) => group.name)).toEqual(["project"]);
});

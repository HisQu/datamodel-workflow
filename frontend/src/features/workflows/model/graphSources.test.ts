import { expect, it } from "vitest";
import {
  ANNOTATE_AND_MODEL,
  BUILD_GUIDELINE,
  fixtureCatalogue,
  fixtureWorkflow,
  GUIDELINE,
  GUIDELINE_ITEM,
} from "./processFixtures";
import { workflowGraph } from "./workflowGraph";

// Spec: processes.md P-13 and P-14: a Workflow that only proposes an artifact stands in where no maker is recorded,
// never where a Run is: that would name a maker nobody recorded.
it("draws no producer for an artifact a Run without a Workflow made", () => {
  const madeBy = { workflow: null, thread: "run-1" };
  const catalogue = fixtureCatalogue({
    artifacts: new Map([[GUIDELINE_ITEM, { ...GUIDELINE, madeBy }]]),
    declaredProducers: new Map([[GUIDELINE_ITEM, BUILD_GUIDELINE]]),
  });
  const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), catalogue, new Set());
  expect(graph.nodes.find((node) => node.id === `artifact:${GUIDELINE_ITEM}`)).toMatchObject({
    producer: null,
    producedBy: null,
    expandable: false,
  });
});

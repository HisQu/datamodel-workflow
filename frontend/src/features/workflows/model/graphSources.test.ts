import { expect, it } from "vitest";
import type { ArtifactSummary } from "../../../api/content/processDefinitions";
import {
  ANNOTATE_AND_MODEL,
  BUILD_GUIDELINE,
  fixtureCatalogue,
  fixtureWorkflow,
  GUIDELINE,
  GUIDELINE_ITEM,
} from "./processFixtures";
import { workflowGraph } from "./workflowGraph";

// Spec: processes.md P-13 and P-14: an artifact opens to the Workflow whose run made it. A Workflow that only proposes
// the artifact stands in where no maker is recorded, never where a Run is: that would name a maker nobody recorded.
it.each<[string, ArtifactSummary["madeBy"], "made" | "declared" | null]>([
  ["a run of a Workflow", { workflow: BUILD_GUIDELINE, thread: "run-1" }, "made"],
  ["a Run without a Workflow", { workflow: null, thread: "run-1" }, null],
  ["nothing recorded", null, "declared"],
])("draws the producer of an artifact made by %s", (_maker, madeBy, producedBy) => {
  const catalogue = fixtureCatalogue({
    artifacts: new Map([[GUIDELINE_ITEM, { ...GUIDELINE, madeBy }]]),
    declaredProducers: new Map([[GUIDELINE_ITEM, BUILD_GUIDELINE]]),
  });
  const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), catalogue, new Set());
  const node = graph.nodes.find((candidate) => candidate.id === `artifact:${GUIDELINE_ITEM}`);
  if (node?.kind !== "artifact") throw new Error("the fixture Workflow reads the guideline");
  expect(node.producedBy).toBe(producedBy);
  expect(node.producer?.reference).toBe(producedBy === null ? undefined : BUILD_GUIDELINE);
  expect(node.expandable).toBe(producedBy !== null);
});

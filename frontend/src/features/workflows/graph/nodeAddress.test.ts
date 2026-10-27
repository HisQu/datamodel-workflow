import { describe, expect, it } from "vitest";
import { appPaths } from "../../../shared/routing/appPaths";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow } from "../model/processFixtures";
import { workflowGraph } from "../model/workflowGraph";
import { nodeAddress } from "./nodeAddress";

describe("nodeAddress", () => {
  // F36, F40: opening a step and editing it are one action, from within its Workflow.
  it("opens a readable step editable in the Workflow it is in", () => {
    const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set());
    const step = graph.nodes.find((node) => node.kind === "step" && node.step !== null);
    if (step?.kind !== "step") {
      throw new Error("the fixture has no readable step");
    }
    expect(nodeAddress(step)).toBe(appPaths.workflowEditStep(step.inWorkflow, step.stepKey));
  });
});

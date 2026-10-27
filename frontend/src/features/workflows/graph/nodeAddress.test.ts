import { describe, expect, it } from "vitest";
import { appPaths } from "../../../shared/routing/appPaths";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow } from "../model/processFixtures";
import { workflowGraph } from "../model/workflowGraph";
import { nodeAddress } from "./nodeAddress";

describe("nodeAddress", () => {
  // F51: a card's name is for viewing; Edit opens the edit Thread instead.
  it("opens a step's own page at the pinned version, not the Workflow's editor", () => {
    const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set());
    const step = graph.nodes.find((node) => node.kind === "step" && node.step !== null);
    if (step?.kind !== "step") {
      throw new Error("the fixture has no readable step");
    }
    expect(nodeAddress(step)).toBe(appPaths.item(step.reference));
  });
});

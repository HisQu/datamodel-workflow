import { describe, expect, it } from "vitest";
import { ANNOTATE_AND_MODEL, denseWorkflow, fixtureCatalogue, fixtureWorkflow } from "../model/processFixtures";
import { workflowGraph } from "../model/workflowGraph";
import { EDGE_KIND_ORDER, EDGE_KINDS, edgeClassName } from "./edgeKinds";

describe("edge kinds", () => {
  it("names in the legend every kind of edge the graph draws (its words: i18n/locales.test.ts)", () => {
    const drawn = new Set(
      [
        ...workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set()).edges,
        ...workflowGraph(denseWorkflow(4), fixtureCatalogue(), new Set()).edges,
      ].map((edge) => edge.kind),
    );
    expect([...drawn].every((kind) => EDGE_KIND_ORDER.includes(kind))).toBe(true);
    expect([...EDGE_KIND_ORDER].sort()).toEqual(Object.keys(EDGE_KINDS).sort());
  });

  it("dots only a then into a step that runs on request", () => {
    expect(edgeClassName("then", true)).toContain("app-flow-edge-optional");
    expect(edgeClassName("step_result", true)).not.toContain("app-flow-edge-optional");
    expect(edgeClassName("read", false)).toBe("app-flow-edge app-flow-edge-read");
  });
});

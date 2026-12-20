import { describe, expect, it } from "vitest";
import type { StepPlan } from "../../../api/content/stepPlans";
import { placementAxes, type PlacementAxes } from "./placementAxes";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow } from "./processFixtures";
import { workflowGraph } from "./workflowGraph";

function plan(stepKey: string, needsPerson: boolean, usesLlm: boolean | null): StepPlan {
  return {
    stepKey,
    name: stepKey,
    stepKind: "agent",
    ready: true,
    waitsFor: [],
    reasons: [],
    inputs: [],
    asked: [],
    prompt: null,
    llmRequirements: null,
    needsPerson,
    usesLlm,
  };
}

// The sub-workflow open, so its own step is a card too.
const GRAPH = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set(["prepare_subject"]));

/** The axes the cards get, by the flat step key of each card that has any. */
function axesByStep(plans: readonly StepPlan[]): Record<string, PlacementAxes> {
  const axes = placementAxes(GRAPH, new Map(plans.map((item) => [item.stepKey, item])));
  const byStep: Record<string, PlacementAxes> = {};
  for (const node of GRAPH.nodes) {
    const found = axes.get(node.id);
    if (node.kind === "step" && node.progressKey !== null && found !== undefined) byStep[node.progressKey] = found;
  }
  return byStep;
}

describe("placementAxes (WD-1+3)", () => {
  it("gives each step card the axes the server's plan of its placement says, an inner step by its flat key", () => {
    expect(
      axesByStep([
        plan("annotate", false, true),
        plan("review_annotations", true, false),
        plan("prepare_subject.expand", false, false),
      ]),
    ).toEqual({
      annotate: { needsPerson: false, usesLlm: true },
      review_annotations: { needsPerson: true, usesLlm: false },
      "prepare_subject.expand": { needsPerson: false, usesLlm: false },
    });
  });

  it("gives a card no axes when the server planned no placement for it, never a guess", () => {
    expect(axesByStep([plan("annotate", false, true)])).toEqual({ annotate: { needsPerson: false, usesLlm: true } });
    expect(axesByStep([])).toEqual({});
  });
});

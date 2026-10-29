import { expect, it } from "vitest";
import type { WorkflowSummary } from "../../../api/content/workflowsApi";
import { processTerm } from "../../../api/content/processTerms";
import { workflowGroups } from "./workflowGroups";

const workflow = (id: string, facts: Partial<WorkflowSummary> = {}): WorkflowSummary => ({
  reference: `${id}@1`, name: id, description: "", stepCount: 1, readsSourceVersion: false, runsInProject: true, inputs: [], outputTypes: [], purpose: null,
  library: null, fromBasis: false, partOf: [], kindClass: processTerm("Workflow"), kindOf: null, ...facts,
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

it("splits the project's Workflows and the DMW basis by kind, each after its own group (P-19)", () => {
  const general = { reference: "annotate@1", name: "Annotate entities" };
  const memories = processTerm("ReviewMemoriesWorkflow");
  const listed = [
    workflow("annotate"),
    workflow("places", { kindOf: general }),
    workflow("review-memories", { fromBasis: true, kindClass: memories }),
    workflow("persons", { kindOf: { ...general, reference: "annotate@2" } }),
    workflow("modelling", { fromBasis: true }),
    workflow("edit", { fromBasis: true, kindClass: processTerm("EditItemWorkflow"), kindOf: general }),
  ];
  const groups = workflowGroups(listed, new Set()).map((group) => [group.name, group.kind?.key ?? null, group.workflows.map((item) => item.name)]);
  expect(groups).toEqual([
    ["project", null, ["annotate"]],
    // One general Workflow is one kind, whichever of its versions a kind pins.
    ["project", "item:annotate", ["places", "persons"]],
    ["basis", null, ["modelling"]],
    ["basis", `class:${memories}`, ["review-memories"]],
    // The general Workflow is the nearer kind than a purpose's class.
    ["basis", "item:annotate", ["edit"]],
  ]);
  // A kind the project runs comes before one it doesn't, as its Workflows do.
  const offered = [workflow("rare", { kindClass: memories, runsInProject: false }), workflow("places", { kindOf: general })];
  expect(workflowGroups(offered, new Set()).map((group) => group.kind?.key)).toEqual(["item:annotate", `class:${memories}`]);
});

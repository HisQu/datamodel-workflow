import { describe, expect, it } from "vitest";
import type { WorkflowDefinition } from "../../../api/content/processDefinitions";
import { combinedState, graphProgress } from "./graphProgress";
import {
  ANNOTATE_AND_MODEL,
  BUILD_GUIDELINE,
  fixtureCatalogue,
  fixtureWorkflow,
  GUIDELINE_ITEM,
  PREPARE_SUBJECT,
} from "./processFixtures";
import { expandableNodeIds, workflowGraph, type GraphNode } from "./workflowGraph";

const ARTIFACT_NODE = `artifact:${GUIDELINE_ITEM}`;
const annotateAndModel = fixtureWorkflow(ANNOTATE_AND_MODEL);

function ids(nodes: readonly GraphNode[]) {
  return nodes.map((node) => node.id);
}

describe("workflowGraph", () => {
  it("shows the main pipeline in order with every input collapsed by default", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set());
    expect(ids(graph.nodes.filter((node) => node.band === "main"))).toEqual(["annotate", "review_annotations", "propose", "check", "assess"]);
    expect(ids(graph.nodes.filter((node) => node.band === "input"))).toEqual(["prepare_subject", ARTIFACT_NODE]);
    expect(graph.nodes.every((node) => node.parentId === null)).toBe(true);
    expect(graph.edges.filter((edge) => edge.kind === "sequence").map((edge) => `${edge.source}>${edge.target}`)).toEqual([
      "annotate>review_annotations",
      "review_annotations>propose",
      "propose>check",
      "check>assess",
    ]);
  });

  it("draws inputs as dashed feeds into the steps that read them, and skips bindings the sequence already shows", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set());
    const feeds = graph.edges.filter((edge) => edge.route === "feed");
    expect(feeds.map((edge) => [edge.kind, edge.source, edge.target, edge.inputs])).toEqual([
      ["artifact", ARTIFACT_NODE, "annotate", ["guideline"]],
      ["data", "prepare_subject", "annotate", ["expanded"]],
    ]);
    // `propose` reads `annotate` (not its predecessor) and `review_annotations` (its predecessor).
    const dataInPipeline = graph.edges.filter((edge) => edge.kind === "data" && edge.route === "skip");
    expect(dataInPipeline.map((edge) => [edge.source, edge.target, edge.inputs])).toEqual([["annotate", "propose", ["annotations"]]]);
  });

  it("expands a sub-workflow in place with flattened keys, and binds through its export", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set(["prepare_subject"]));
    const inner = graph.nodes.find((node) => node.id === "prepare_subject.expand");
    expect(inner).toMatchObject({ kind: "step", parentId: "prepare_subject", depth: 1, progressKey: "prepare_subject.expand" });
    expect(ids(graph.nodes).indexOf("prepare_subject")).toBeLessThan(ids(graph.nodes).indexOf("prepare_subject.expand"));
    expect(graph.edges.find((edge) => edge.target === "annotate" && edge.kind === "data")?.source).toBe("prepare_subject.expand");
  });

  it("opens an artifact source to its producing Workflow, outside the Thread's progress", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set([ARTIFACT_NODE]));
    const artifact = graph.nodes.find((node) => node.id === ARTIFACT_NODE);
    expect(artifact).toMatchObject({ kind: "artifact", expanded: true, producer: { reference: BUILD_GUIDELINE } });
    const render = graph.nodes.find((node) => node.parentId === ARTIFACT_NODE);
    expect(render).toMatchObject({ kind: "step", stepKey: "render", progressKey: null });
  });

  it("keeps unreadable items as unresolved nodes that cannot expand", () => {
    const catalogue = fixtureCatalogue({ workflows: new Map([[ANNOTATE_AND_MODEL, annotateAndModel]]) });
    const graph = workflowGraph(annotateAndModel, catalogue, new Set(["prepare_subject", ARTIFACT_NODE]));
    expect(graph.nodes.find((node) => node.id === "prepare_subject")).toMatchObject({ workflow: null, expandable: false, expanded: false });
    expect(graph.nodes.find((node) => node.id === ARTIFACT_NODE)).toMatchObject({ producer: null, expandable: false });
    expect(graph.nodes.some((node) => node.parentId !== null)).toBe(false);
  });

  it("does not expand a Workflow inside itself", () => {
    const looping: WorkflowDefinition = {
      ...fixtureWorkflow(PREPARE_SUBJECT),
      steps: [{ kind: "workflow", key: "again", role: "main", workflow: PREPARE_SUBJECT }],
    };
    const catalogue = fixtureCatalogue({ workflows: new Map([[PREPARE_SUBJECT, looping]]) });
    expect(workflowGraph(looping, catalogue, new Set(["again"])).nodes).toMatchObject([{ id: "again", expandable: false, expanded: false }]);
    expect(expandableNodeIds(looping, catalogue).size).toBe(0);
  });

  it("draws a Workflow of input steps only as its own pipeline", () => {
    const inputsOnly: WorkflowDefinition = {
      ...annotateAndModel,
      steps: annotateAndModel.steps.map((step) => ({ ...step, role: "input" as const })),
    };
    const graph = workflowGraph(inputsOnly, fixtureCatalogue(), new Set());
    expect(graph.nodes.filter((node) => node.kind !== "artifact").every((node) => node.band === "main")).toBe(true);
  });

  it("lists every expandable node for 'expand all'", () => {
    expect([...expandableNodeIds(annotateAndModel, fixtureCatalogue())].sort()).toEqual([ARTIFACT_NODE, "prepare_subject"].sort());
  });
});

describe("graphProgress", () => {
  it("puts a Thread's step states on step nodes and combines a collapsed sub-workflow's", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set());
    const states = graphProgress(graph, { "prepare_subject.expand": "done", annotate: "in_progress", review_annotations: "not_due" });
    expect(states.get("prepare_subject")).toBe("done");
    expect(states.get("annotate")).toBe("in_progress");
    expect(states.has(ARTIFACT_NODE)).toBe(false);
  });

  it("combines step states with failures and running steps first", () => {
    expect(combinedState([])).toBeNull();
    expect(combinedState(["done", "failed", "in_progress"])).toBe("failed");
    expect(combinedState(["done", "due"])).toBe("due");
    expect(combinedState(["done", "not_due"])).toBe("in_progress");
    expect(combinedState(["skipped", "done"])).toBe("done");
    expect(combinedState(["skipped"])).toBe("skipped");
    expect(combinedState(["not_due", "not_due"])).toBe("not_due");
  });
});

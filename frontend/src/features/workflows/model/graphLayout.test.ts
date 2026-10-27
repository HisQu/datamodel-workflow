import { describe, expect, it } from "vitest";
import { GRAPH_LAYOUT, layoutWorkflowGraph, type NodeBox } from "./graphLayout";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow, GUIDELINE_ITEM } from "./processFixtures";
import { cardGeometry } from "./cardGeometry";
import { workflowGraph, type WorkflowGraph } from "./workflowGraph";

const ARTIFACT_NODE = `artifact:${GUIDELINE_ITEM}`;
const CORPUS_NODE = "artifact:role:corpus_description";
const annotateAndModel = fixtureWorkflow(ANNOTATE_AND_MODEL);

function boxOf(boxes: ReadonlyMap<string, NodeBox>, id: string): NodeBox {
  const box = boxes.get(id);
  if (box === undefined) {
    throw new Error(`no box for ${id}`);
  }
  return box;
}

const PIPELINE = ["annotate", "review_annotations", "propose", "check", "assess"];

/** The view's layout: each card sized by its geometry, at the standard density. */
function layout(graph: WorkflowGraph, open: ReadonlySet<string> = new Set()): ReadonlyMap<string, NodeBox> {
  return layoutWorkflowGraph(graph, (node) => cardGeometry(node, { density: "standard", open: open.has(node.id) }));
}

describe("layoutWorkflowGraph", () => {
  it("puts the main pipeline in one row, left to right, and the inputs above it", () => {
    const boxes = layout(workflowGraph(annotateAndModel, fixtureCatalogue(), new Set()));
    const row = PIPELINE.map((id) => boxOf(boxes, id));
    expect(new Set(row.map((box) => box.y)).size).toBe(1);
    row.slice(1).forEach((box, index) => {
      expect(box.x).toBeGreaterThan(boxOf(boxes, PIPELINE[index] ?? "").x);
    });
    const rowTop = row[0]?.y ?? 0;
    // A sub-workflow is a group on the main line (F61); the sources are the inputs.
    expect(boxOf(boxes, "prepare_subject").y).toBe(rowTop);
    for (const input of [CORPUS_NODE, ARTIFACT_NODE]) {
      expect(boxOf(boxes, input).y + boxOf(boxes, input).height).toBeLessThanOrEqual(rowTop - GRAPH_LAYOUT.bandGap);
    }
  });

  it("keeps the pipeline straight when a sub-workflow or an input expands, and frames their own steps", () => {
    const collapsed = layout(workflowGraph(annotateAndModel, fixtureCatalogue(), new Set()));
    const expanded = layout(workflowGraph(annotateAndModel, fixtureCatalogue(), new Set(["prepare_subject", ARTIFACT_NODE])));
    expect(new Set(PIPELINE.map((id) => boxOf(expanded, id).y)).size).toBe(1);
    const frame = boxOf(expanded, "prepare_subject");
    expect(frame.height).toBeGreaterThan(boxOf(collapsed, "prepare_subject").height);
    const inner = boxOf(expanded, "prepare_subject.expand");
    expect(inner.x).toBe(GRAPH_LAYOUT.framePadding);
    expect(inner.y).toBe(GRAPH_LAYOUT.frameHeader);
    expect(inner.y + inner.height).toBeLessThanOrEqual(frame.height);
  });

  it("does not let open frames overlap", () => {
    const boxes = layout(workflowGraph(annotateAndModel, fixtureCatalogue(), new Set(["prepare_subject", ARTIFACT_NODE])));
    const [a, b] = [boxOf(boxes, "prepare_subject"), boxOf(boxes, ARTIFACT_NODE)];
    const apart = a.x + a.width <= b.x || b.x + b.width <= a.x || a.y + a.height <= b.y || b.y + b.height <= a.y;
    expect(apart).toBe(true);
  });

  it("aligns the pipeline at the top, so the port rows line up, and widens an open card", () => {
    const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), new Set());
    const boxes = layout(graph);
    const tops = PIPELINE.map((id) => boxOf(boxes, id).y);
    expect(new Set(tops).size).toBe(1);
    const portsTops = graph.nodes.filter((node) => node.band === "main").map((node) => cardGeometry(node, { density: "standard", open: false }).portsTop);
    expect(new Set(portsTops.filter((top) => top !== null)).size).toBe(1);
    const opened = layout(graph, new Set(["review_annotations"]));
    expect(boxOf(opened, "review_annotations").width).toBeGreaterThan(boxOf(boxes, "review_annotations").width);
    expect(boxOf(opened, "propose").x).toBeGreaterThan(boxOf(boxes, "propose").x);
  });

  it("starts every level at the origin", () => {
    const boxes = layout(workflowGraph(annotateAndModel, fixtureCatalogue(), new Set()));
    expect(Math.min(...[...boxes.values()].map((box) => box.x))).toBe(0);
    expect(Math.min(...[...boxes.values()].map((box) => box.y))).toBe(0);
  });
});

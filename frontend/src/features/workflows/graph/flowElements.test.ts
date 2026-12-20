import type { TFunction } from "i18next";
import { describe, expect, it } from "vitest";
import { stepSummaryOf } from "../../../api/content/processItemsApi";
import { cardGeometry, THEN_Y } from "../model/cardGeometry";
import { edgeRoutes } from "../model/edgeRoutes";
import { layoutWorkflowGraph } from "../model/graphLayout";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow, STEPS } from "../model/processFixtures";
import { workflowGraph, type WorkflowGraph } from "../model/workflowGraph";
import type { CanvasEditing } from "./canvasEditing";
import { cardInteraction } from "./cardInteraction";
import { flowElements } from "./flowElements";
import { nodeText } from "./nodeText";

const t = ((key: string) => key) as unknown as TFunction;

const EDITING: CanvasEditing = {
  selectedKey: null,
  onSelect: () => undefined,
  problemsByKey: new Map(),
  changedKeys: new Set(),
  onBind: () => undefined,
  canBind: () => true,
  onMove: () => undefined,
  onDrop: () => false,
};

/** The graph as the read view (`editing` false) or the editor draws it. */
function elements(graph: WorkflowGraph, editing: boolean) {
  const geometry = new Map(
    graph.nodes.map((node) => [node.id, cardGeometry(node, { density: "standard", open: false })]),
  );
  const boxes = layoutWorkflowGraph(graph, (node) => geometry.get(node.id) ?? { width: 0, height: 0 });
  const routes = edgeRoutes(graph, boxes, (node) => geometry.get(node.id) ?? { anchors: new Map(), thenY: THEN_Y });
  return flowElements(graph, boxes, routes, (node) => ({
    run: null,
    axes: null,
    text: nodeText(node, null, t),
    geometry: geometry.get(node.id) ?? null,
    frameAnchors: null,
    open: false,
    details: null,
    interaction: cardInteraction(node, "", editing ? EDITING : undefined, { stepLinkInThread: null, edits: false }),
  }));
}

describe("flowElements", () => {
  it("lets the editor move main steps and bind steps' ports, and keeps the read view still", () => {
    const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set(), {
      allOutputs: true,
    });
    const edit = elements(graph, true);
    const card = (id: string) => edit.nodes.find((node) => node.id === id);
    expect(card("annotate")).toMatchObject({
      draggable: true,
      connectable: true,
      data: { interaction: { connectable: true } },
    });
    // A sub-workflow is on the main line (F61): it binds and moves along it.
    expect(card("prepare_subject")).toMatchObject({ draggable: true, connectable: true });
    expect(card("selection:label_list:role:label_list")).toMatchObject({ draggable: false, connectable: false });
    expect(
      elements(graph, false).nodes.every(
        (node) => !node.draggable && !node.connectable && !node.data.interaction.connectable,
      ),
    ).toBe(true);
  });

  it("gives every edge the named ports at both ends, in both views", () => {
    const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set(), {
      allOutputs: true,
    });
    for (const editing of [false, true]) {
      for (const edge of elements(graph, editing).edges) {
        const model = graph.edges.find((candidate) => candidate.id === edge.id);
        expect(edge.sourceHandle).toBe(model?.sourcePort ?? "then:out");
        expect(edge.targetHandle).toBe(model?.targetPort ?? "then:in");
      }
    }
  });

  it("gives two placeholders that read one source two edges, each to its own named input", () => {
    const base = fixtureCatalogue();
    const annotate = STEPS.find((step) => step.reference === "step-annotate@1");
    if (annotate?.definition.kind !== "agent") {
      throw new Error("fixture changed");
    }
    const twice = stepSummaryOf(
      "step-annotate@1",
      {
        ...annotate.definition,
        placeholders: {
          ...annotate.definition.placeholders,
          corpus_again: annotate.definition.placeholders["corpus"] ?? { source: "input", input: "expanded" },
        },
      },
      annotate.ports,
    );
    const catalogue = { ...base, steps: new Map([...base.steps, [twice.reference, twice]]) };
    const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), catalogue, new Set(), { allOutputs: true });
    const intoAnnotate = elements(graph, true).edges.filter(
      (edge) => edge.source === "artifact:role:corpus_description" && edge.target === "annotate",
    );
    expect(intoAnnotate.map((edge) => edge.targetHandle).sort()).toEqual(["in:corpus", "in:corpus_again"]);
    expect(new Set(intoAnnotate.map((edge) => edge.data?.route.path)).size).toBe(2);
  });
});

describe("workflowGraph for the editor", () => {
  it("shows every part a step gives, an unused answer too, and marks which ports bind", () => {
    const read = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set());
    const edit = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set(), {
      allOutputs: true,
    });
    const ports = (graph: WorkflowGraph, id: string) => graph.nodes.find((node) => node.id === id)?.ports ?? [];
    expect(ports(read, "assess").some((port) => port.name === "answer")).toBe(false);
    expect(ports(edit, "assess").find((port) => port.name === "answer")).toMatchObject({
      bindable: true,
      connected: false,
    });
    // A placeholder a selector fills is not a slot the Workflow binds; a slot is.
    expect(ports(edit, "annotate").find((port) => port.name === "guideline")).toMatchObject({ bindable: false });
    expect(ports(edit, "annotate").find((port) => port.name === "expanded")).toMatchObject({ bindable: true });
    expect(ports(edit, "selection:label_list:role:label_list").every((port) => !port.bindable)).toBe(true);
  });
});

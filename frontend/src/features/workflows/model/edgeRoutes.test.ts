import { describe, expect, it } from "vitest";
import { cardGeometry, CARD, frameAnchors, THEN_Y, type GraphDensity, type Point } from "./cardGeometry";
import { absoluteOrigins, edgeRoutes } from "./edgeRoutes";
import { layoutWorkflowGraph } from "./graphLayout";
import { ANNOTATE_AND_MODEL, denseWorkflow, fixtureCatalogue, fixtureWorkflow, GUIDELINE_ITEM } from "./processFixtures";
import { SKIP_CHANNELS } from "./skipChannels";
import type { WorkflowDefinition } from "../../../api/content/processDefinitions";
import { isExpandable, workflowGraph, type GraphNode } from "./workflowGraph";

const annotateAndModel = fixtureWorkflow(ANNOTATE_AND_MODEL);

/** The graph as the view lays it out, with each edge's route and the anchors it must meet. */
function drawn(expanded: ReadonlySet<string>, density: GraphDensity = "standard", open: ReadonlySet<string> = new Set()) {
  const graph = workflowGraph(annotateAndModel, fixtureCatalogue(), expanded);
  const isFrame = (node: GraphNode) => isExpandable(node) && node.expanded;
  const geometry = new Map(graph.nodes.filter((node) => !isFrame(node)).map((node) => [node.id, cardGeometry(node, { density, open: open.has(node.id) })]));
  const boxes = layoutWorkflowGraph(graph, (node) => geometry.get(node.id) ?? { width: 0, height: 0 });
  const anchorsOf = (node: GraphNode) => {
    const card = geometry.get(node.id);
    const box = boxes.get(node.id);
    return card ?? { anchors: box === undefined ? new Map<string, Point>() : frameAnchors(node, box.width, box.height), thenY: THEN_Y };
  };
  return { graph, boxes, routes: edgeRoutes(graph, boxes, anchorsOf), origins: absoluteOrigins(graph, boxes), anchorsOf };
}

/** The first and last point of an SVG path. */
function ends(path: string): { start: Point; end: Point } {
  const numbers = [...path.matchAll(/-?\d+(?:\.\d+)?/g)].map((match) => Number(match[0]));
  return { start: { x: numbers[0] ?? NaN, y: numbers[1] ?? NaN }, end: { x: numbers.at(-2) ?? NaN, y: numbers.at(-1) ?? NaN } };
}

describe("edgeRoutes", () => {
  it.each([
    ["collapsed", new Set<string>(), "standard" as const, new Set<string>()],
    ["with every input open", new Set(["prepare_subject", `artifact:${GUIDELINE_ITEM}`]), "standard" as const, new Set<string>()],
    ["compact, with a card open", new Set<string>(), "compact" as const, new Set(["propose"])],
  ])("starts and ends every edge on its ports (%s)", (_name, expanded, density, open) => {
    const { graph, routes, boxes, origins, anchorsOf } = drawn(expanded, density, open);
    expect(routes.size).toBe(graph.edges.length);
    for (const edge of graph.edges) {
      const route = routes.get(edge.id);
      const source = graph.nodes.find((node) => node.id === edge.source);
      const target = graph.nodes.find((node) => node.id === edge.target);
      if (route === undefined || source === undefined || target === undefined) {
        throw new Error(`no route for ${edge.id}`);
      }
      const { start, end } = ends(route.path);
      const sourceOrigin = origins.get(source.id) ?? { x: NaN, y: NaN };
      const targetOrigin = origins.get(target.id) ?? { x: NaN, y: NaN };
      const at = (anchor: Point | undefined, origin: Point) => (anchor === undefined ? undefined : { x: origin.x + anchor.x, y: origin.y + anchor.y });
      const expectedStart = edge.sourcePort === null ? { x: sourceOrigin.x + (boxes.get(source.id)?.width ?? NaN), y: sourceOrigin.y + THEN_Y } : at(anchorsOf(source).anchors.get(edge.sourcePort), sourceOrigin);
      const expectedEnd = edge.targetPort === null ? { x: targetOrigin.x, y: targetOrigin.y + THEN_Y } : at(anchorsOf(target).anchors.get(edge.targetPort), targetOrigin);
      expect(start.x).toBeCloseTo(expectedStart?.x ?? NaN, 0);
      expect(start.y).toBeCloseTo(expectedStart?.y ?? NaN, 0);
      expect(end.x).toBeCloseTo(expectedEnd?.x ?? NaN, 0);
      expect(end.y).toBeCloseTo(expectedEnd?.y ?? NaN, 0);
    }
  });

  it("runs an edge that skips steps under the row", () => {
    const { graph, routes, boxes, origins } = drawn(new Set());
    const skip = graph.edges.find((edge) => edge.route === "skip");
    const rowBottom = Math.max(...graph.nodes.filter((node) => node.band === "main").map((node) => (origins.get(node.id)?.y ?? 0) + (boxes.get(node.id)?.height ?? 0)));
    const lowest = Math.max(...[...(routes.get(skip?.id ?? "")?.path.matchAll(/-?\d+(?:\.\d+)?/g) ?? [])].filter((_, index) => index % 2 === 1).map((match) => Number(match[0])));
    expect(lowest).toBeGreaterThan(rowBottom);
  });

  it("ends an input's edge at the top of its tab, above the card", () => {
    const { graph, anchorsOf } = drawn(new Set());
    const annotate = graph.nodes.find((node) => node.id === "annotate");
    expect(annotate === undefined ? undefined : anchorsOf(annotate).anchors.get("in:guideline")?.y).toBe(-CARD.tab.rise);
  });
});

describe("skip lanes", () => {
  /** The fixture pipeline (one skip edge) and a Workflow that runs it as an open sub-workflow. */
  function nested() {
    const outer: WorkflowDefinition = {
      reference: "0192f0e2-aaaa-7000-8000-0000000000ff@c0ffeef",
      name: "Outer",
      description: "",
      exports: {},
      steps: [{ kind: "workflow", key: "inner", role: "main", workflow: ANNOTATE_AND_MODEL }],
    };
    const base = fixtureCatalogue();
    const catalogue = fixtureCatalogue({ workflows: new Map([...base.workflows, [outer.reference, outer]]) });
    const graph = workflowGraph(outer, catalogue, new Set(["inner"]));
    const geometry = new Map(graph.nodes.filter((node) => !(isExpandable(node) && node.expanded)).map((node) => [node.id, cardGeometry(node, { density: "standard", open: false })]));
    const boxes = layoutWorkflowGraph(graph, (node) => geometry.get(node.id) ?? { width: 0, height: 0 });
    const routes = edgeRoutes(graph, boxes, (node) => geometry.get(node.id) ?? { anchors: new Map(), thenY: THEN_Y });
    return { graph, boxes, routes };
  }

  it("keeps the lanes of edges that skip steps inside the open frame of their level", () => {
    const { graph, boxes, routes } = nested();
    const frame = boxes.get("inner");
    const skips = graph.edges.filter((edge) => edge.route === "skip");
    expect(skips.length).toBeGreaterThan(0);
    for (const edge of skips) {
      const extent = routes.get(edge.id)?.extent;
      expect(extent).toBeDefined();
      expect((extent?.y ?? 0) + (extent?.height ?? 0)).toBeLessThanOrEqual((frame?.y ?? 0) + (frame?.height ?? 0));
    }
  });

  it("reaches below every card at the top level, so the canvas fits the routes as well as the cards", () => {
    const { graph, boxes, routes } = drawn(new Set());
    const cardsBottom = Math.max(...graph.nodes.map((node) => (boxes.get(node.id)?.y ?? 0) + (boxes.get(node.id)?.height ?? 0)));
    const routesBottom = Math.max(...[...routes.values()].map((route) => route.extent.y + route.extent.height));
    expect(routesBottom).toBeGreaterThan(cardsBottom);
  });
});

describe("routes beside the cards", () => {
  /** Every card a route passes through, other than its own two and the frames around them. */
  function crossings(workflow: WorkflowDefinition, catalogue = fixtureCatalogue()) {
    const graph = workflowGraph(workflow, catalogue, new Set());
    const geometry = new Map(graph.nodes.map((node) => [node.id, cardGeometry(node, { density: "standard", open: false })]));
    const boxes = layoutWorkflowGraph(graph, (node) => geometry.get(node.id) ?? { width: 0, height: 0 });
    const routes = edgeRoutes(graph, boxes, (node) => geometry.get(node.id) ?? { anchors: new Map(), thenY: THEN_Y });
    const origins = absoluteOrigins(graph, boxes);
    const cards = graph.nodes.flatMap((node) => {
      const at = origins.get(node.id);
      const box = boxes.get(node.id);
      return at === undefined || box === undefined ? [] : [{ id: node.id, left: at.x + 1, right: at.x + box.width - 1, top: at.y + 1, bottom: at.y + box.height - 1 }];
    });
    const found: string[] = [];
    for (const edge of graph.edges) {
      const route = routes.get(edge.id);
      if (route === undefined || route.curve) {
        continue;
      }
      route.points.slice(1).forEach((end, index) => {
        const start = route.points[index] ?? end;
        for (const card of cards) {
          if (card.id === edge.source || card.id === edge.target) {
            continue;
          }
          // Runs are horizontal or vertical: a run crosses a card where both its spans overlap the card's.
          const overlaps = Math.max(start.x, end.x) > card.left && Math.min(start.x, end.x) < card.right && Math.max(start.y, end.y) > card.top && Math.min(start.y, end.y) < card.bottom;
          if (overlaps) {
            found.push(`${edge.source} → ${edge.target} through ${card.id}`);
          }
        }
      });
    }
    return { found, skips: graph.edges.filter((edge) => edge.route === "skip").length };
  }

  it("never runs an edge through a card, however many edges skip steps", () => {
    const dense = crossings(denseWorkflow(32));
    expect(dense.skips).toBe(60);
    expect(dense.found).toEqual([]);
    expect(crossings(fixtureWorkflow(ANNOTATE_AND_MODEL)).found).toEqual([]);
  });

  it("widens the gap after a card by the channels of the edges leaving it", () => {
    const graph = workflowGraph(denseWorkflow(32), fixtureCatalogue(), new Set());
    const geometry = new Map(graph.nodes.map((node) => [node.id, cardGeometry(node, { density: "standard", open: false })]));
    const boxes = layoutWorkflowGraph(graph, (node) => geometry.get(node.id) ?? { width: 0, height: 0 });
    const s0 = boxes.get("s0");
    const s1 = boxes.get("s1");
    // Sixty edges leave s0 to the right: their channels lie between s0 and s1.
    expect((s1?.x ?? 0) - ((s0?.x ?? 0) + (s0?.width ?? 0))).toBeGreaterThan(2 * (SKIP_CHANNELS.runMargin + 59 * SKIP_CHANNELS.runSpacing));
  });
});

import { describe, expect, it } from "vitest";
import { cardGeometry, CARD, frameAnchors, THEN_Y, type GraphDensity, type Point } from "./cardGeometry";
import { absoluteOrigins, edgeRoutes } from "./edgeRoutes";
import { layoutWorkflowGraph } from "./graphLayout";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow, GUIDELINE_ITEM } from "./processFixtures";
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

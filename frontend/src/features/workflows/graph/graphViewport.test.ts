import { describe, expect, it } from "vitest";
import { cardGeometry } from "../model/cardGeometry";
import { GRAPH_LAYOUT, layoutWorkflowGraph } from "../model/graphLayout";
import { THEN_Y } from "../model/cardGeometry";
import { edgeRoutes } from "../model/edgeRoutes";
import { ANNOTATE_AND_MODEL, denseWorkflow, fixtureCatalogue, fixtureWorkflow } from "../model/processFixtures";
import type { WorkflowDefinition } from "../../../api/content/processDefinitions";
import { workflowGraph } from "../model/workflowGraph";
import {
  canvasSize,
  graphBounds,
  GRAPH_VIEWPORT,
  keepInView,
  openingViewport,
  fitsAt,
  pageCanvasHeight,
} from "./graphViewport";

describe("graphBounds", () => {
  it("is the box around all boxes, and null without any", () => {
    expect(
      graphBounds([
        { x: 10, y: 20, width: 100, height: 50 },
        { x: -40, y: 90, width: 20, height: 30 },
      ]),
    ).toEqual({ x: -40, y: 20, width: 150, height: 100 });
    expect(graphBounds([])).toBeNull();
  });
});

const { padding, readableZoom, maxZoom, minHeight } = GRAPH_VIEWPORT;

describe("openingViewport", () => {
  const wide = { x: 0, y: 0, width: 1400, height: 88 };

  it("never opens below the readable zoom: a wide graph starts at its first step", () => {
    const viewport = openingViewport(wide, { width: 900, height: 300 });
    expect(viewport.zoom).toBe(readableZoom);
    expect(viewport.x).toBe(padding);
    // fits a graph that is a little too wide, down to the readable zoom.
    {
      const viewport = openingViewport({ x: 0, y: 0, width: 1100, height: 300 }, { width: 1000, height: 600 });
      expect(viewport.zoom).toBeCloseTo((1000 - 2 * padding) / 1100);
      expect(viewport.zoom).toBeGreaterThan(readableZoom);
    }
    // shows the top of a graph taller than the canvas.
    {
      const tall = { x: 0, y: -200, width: 400, height: 900 };
      const viewport = openingViewport(tall, { width: 1000, height: 300 });
      expect(viewport.zoom).toBe(readableZoom);
      expect(viewport.y + tall.y * viewport.zoom).toBe(padding);
    }
  });

  it("centres a graph that fits across, at the top, at most at the maximum zoom", () => {
    const small = { x: 100, y: 50, width: 300, height: 88 };
    const viewport = openingViewport(small, { width: 1000, height: 400 });
    expect(viewport.zoom).toBe(maxZoom);
    expect(viewport.x + (small.x + small.width / 2) * viewport.zoom).toBeCloseTo(500);
    expect(viewport.y + small.y * viewport.zoom).toBeCloseTo(padding);
  });
});

describe("pageCanvasHeight", () => {
  it("fills the window below the canvas, at least the minimum", () => {
    expect(pageCanvasHeight(300, 1000)).toBe(1000 - 300 - GRAPH_VIEWPORT.pageBottomGap);
    expect(pageCanvasHeight(900, 1000)).toBe(GRAPH_VIEWPORT.pageMinHeight);
  });
});

/** The cards' and the drawn graph's bounds, as the canvas computes them. */
function drawnBounds(workflow: WorkflowDefinition) {
  const graph = workflowGraph(workflow, fixtureCatalogue(), new Set());
  const sizes = new Map(graph.nodes.map((node) => [node.id, cardGeometry(node, { density: "standard", open: false })]));
  const boxes = layoutWorkflowGraph(graph, (node) => sizes.get(node.id) ?? { width: 0, height: 0 });
  const routes = edgeRoutes(graph, boxes, (node) => sizes.get(node.id) ?? { anchors: new Map(), thenY: THEN_Y });
  const cardBoxes = graph.nodes.flatMap((node) => boxes.get(node.id) ?? []);
  return {
    graph,
    sizes,
    cards: graphBounds(cardBoxes),
    drawn: graphBounds([...cardBoxes, ...[...routes.values()].map((route) => route.extent)]),
  };
}

describe("canvasSize", () => {
  it("is the cards' height at their opening zoom plus padding, at least the minimum", () => {
    const cards = { x: 0, y: 0, width: 1400, height: 400 };
    expect(canvasSize("content", cards, cards, 900, 700)).toEqual({
      height: 400 * readableZoom + 2 * padding,
      maxHeight: GRAPH_VIEWPORT.maxHeight,
    });
    const flat = { x: 0, y: 0, width: 1400, height: 40 };
    expect(canvasSize("content", flat, flat, 900, 700).height).toBe(minHeight);
    expect(canvasSize("content", null, null, 900, 700).height).toBe(minHeight);
    expect(canvasSize("page", cards, cards, 900, 700).height).toBe(700);
  });

  it("fits the demo pipeline with its inputs closed without empty canvas", () => {
    const { graph, sizes, cards, drawn } = drawnBounds(fixtureWorkflow(ANNOTATE_AND_MODEL));
    const { height } = canvasSize("content", cards, drawn, 1100, 800);
    const tallest = (band: string) =>
      Math.max(...graph.nodes.filter((node) => node.band === band).map((node) => sizes.get(node.id)?.height ?? 0));
    const lanes = (drawn?.y ?? 0) + (drawn?.height ?? 0) - ((cards?.y ?? 0) + (cards?.height ?? 0));
    expect(height).toBeLessThan(tallest("input") + tallest("main") + GRAPH_LAYOUT.bandGap + lanes + 2 * padding + 1);
  });

  it("grows past its maximum by the lanes under a dense pipeline, at the readable zoom", () => {
    const { cards, drawn } = drawnBounds(denseWorkflow(32));
    if (cards === null || drawn === null) {
      throw new Error("no graph");
    }
    const lanes = Math.ceil((drawn.y + drawn.height - (cards.y + cards.height)) * readableZoom);
    const content = canvasSize("content", cards, drawn, 1750, 1080);
    // Sixty edges skip steps: with their lanes the graph is taller than the content canvas's
    // maximum at 1080 px (min(70vh, 44rem) = 704 px), so the maximum grows by the lanes.
    expect(content.height).toBeGreaterThan(704);
    expect(content.height).toBeGreaterThanOrEqual(Math.ceil(drawn.height * readableZoom + 2 * padding) - 1);
    expect(content.maxHeight).toBe(`calc(${GRAPH_VIEWPORT.maxHeight} + ${String(lanes)}px)`);
    // On the page, the canvas grows below the window instead of cutting the lanes off.
    const page = canvasSize("page", cards, drawn, 1750, 760);
    expect(page.height).toBeGreaterThan(760);
    expect(openingViewport(drawn, { width: 1750, height: content.height }).zoom).toBe(readableZoom);
  });
});

describe("keepInView", () => {
  const canvas = { width: 1000, height: 600 };

  it("moves just enough, at the same zoom, to show a box that grew past the edge", () => {
    expect(keepInView({ x: 0, y: 0, zoom: 1 }, { x: 800, y: 100, width: 380, height: 300 }, canvas)).toEqual({
      x: 1000 - padding - 1180,
      y: 0,
      zoom: 1,
    });
    // leaves the viewport alone when the box is in view.
    expect(keepInView({ x: 0, y: 0, zoom: 1 }, { x: 100, y: 100, width: 300, height: 200 }, canvas)).toBeNull();
    // shows the top left of a box bigger than the canvas.
    expect(keepInView({ x: 0, y: 0, zoom: 1 }, { x: 100, y: 100, width: 2000, height: 1000 }, canvas)).toEqual({
      x: padding - 100,
      y: padding - 100,
      zoom: 1,
    });
  });
});

describe("fitsAt", () => {
  it("says whether the whole graph is in view at a zoom", () => {
    expect(fitsAt({ x: 0, y: 0, width: 900, height: 400 }, 1, { width: 1000, height: 600 })).toBe(true);
    expect(fitsAt({ x: 0, y: 0, width: 990, height: 400 }, 1, { width: 1000, height: 600 })).toBe(false);
    expect(fitsAt({ x: 0, y: 0, width: 990, height: 400 }, 0.8, { width: 1000, height: 600 })).toBe(true);
  });
});

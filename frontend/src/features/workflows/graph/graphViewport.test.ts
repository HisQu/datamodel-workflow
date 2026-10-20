import { describe, expect, it } from "vitest";
import { GRAPH_LAYOUT, layoutWorkflowGraph } from "../model/graphLayout";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow } from "../model/processFixtures";
import { workflowGraph } from "../model/workflowGraph";
import { fittedCanvasHeight, graphBounds, GRAPH_VIEWPORT, openingViewport, pageCanvasHeight } from "./graphViewport";

const { padding, readableZoom, maxZoom, minHeight } = GRAPH_VIEWPORT;

describe("graphBounds", () => {
  it("is the box around all boxes, and null without any", () => {
    expect(graphBounds([{ x: 10, y: 20, width: 100, height: 50 }, { x: -40, y: 90, width: 20, height: 30 }])).toEqual({ x: -40, y: 20, width: 150, height: 100 });
    expect(graphBounds([])).toBeNull();
  });
});

describe("openingViewport", () => {
  const wide = { x: 0, y: 0, width: 1400, height: 88 };

  it("never opens below the readable zoom: a wide graph starts at its first step", () => {
    const viewport = openingViewport(wide, { width: 900, height: 300 });
    expect(viewport.zoom).toBe(readableZoom);
    expect(viewport.x).toBe(padding);
  });

  it("centres a graph that fits across, at the top, at most at the maximum zoom", () => {
    const small = { x: 100, y: 50, width: 300, height: 88 };
    const viewport = openingViewport(small, { width: 1000, height: 400 });
    expect(viewport.zoom).toBe(maxZoom);
    expect(viewport.x + (small.x + small.width / 2) * viewport.zoom).toBeCloseTo(500);
    expect(viewport.y + small.y * viewport.zoom).toBeCloseTo(padding);
  });

  it("fits a graph that is a little too wide, down to the readable zoom", () => {
    const viewport = openingViewport({ x: 0, y: 0, width: 1100, height: 300 }, { width: 1000, height: 600 });
    expect(viewport.zoom).toBeCloseTo((1000 - 2 * padding) / 1100);
    expect(viewport.zoom).toBeGreaterThan(readableZoom);
  });

  it("shows the top of a graph taller than the canvas", () => {
    const tall = { x: 0, y: -200, width: 400, height: 900 };
    const viewport = openingViewport(tall, { width: 1000, height: 300 });
    expect(viewport.zoom).toBe(readableZoom);
    expect(viewport.y + tall.y * viewport.zoom).toBe(padding);
  });
});

describe("pageCanvasHeight", () => {
  it("fills the window below the canvas, at least the minimum", () => {
    expect(pageCanvasHeight(300, 1000)).toBe(1000 - 300 - GRAPH_VIEWPORT.pageBottomGap);
    expect(pageCanvasHeight(900, 1000)).toBe(GRAPH_VIEWPORT.pageMinHeight);
  });
});

describe("fittedCanvasHeight", () => {
  it("is the graph's height at its opening zoom plus padding, at least the minimum", () => {
    expect(fittedCanvasHeight({ x: 0, y: 0, width: 1400, height: 400 }, 900)).toBe(400 * readableZoom + 2 * padding);
    expect(fittedCanvasHeight({ x: 0, y: 0, width: 1400, height: 40 }, 900)).toBe(minHeight);
    expect(fittedCanvasHeight(null, 900)).toBe(minHeight);
  });

  it("fits the demo pipeline with its inputs closed without empty canvas", () => {
    const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue(), new Set());
    const boxes = layoutWorkflowGraph(graph);
    const bounds = graphBounds(graph.nodes.flatMap((node) => boxes.get(node.id) ?? []));
    expect(bounds).not.toBeNull();
    const height = fittedCanvasHeight(bounds, 1100);
    expect(height).toBeLessThan(2 * GRAPH_LAYOUT.nodeHeight + GRAPH_LAYOUT.bandGap + 2 * padding + 1);
  });
});

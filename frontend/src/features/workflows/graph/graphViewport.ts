import type { NodeBox } from "../model/graphLayout";

/**
 * Where the read-only graph opens, and how tall its canvas is. The graph opens at a zoom
 * where the node text reads at its own size (about 12 px and more), not shrunk until all of
 * it fits: a wide Workflow starts at its first step and pans sideways. The canvas is as tall
 * as the graph at that zoom, within bounds, so a short pipeline leaves no empty canvas.
 */
export const GRAPH_VIEWPORT = {
  /** Around the graph, in screen pixels. */
  padding: 24,
  /** The node text is sized for 100 %; the graph never opens smaller than this. */
  readableZoom: 1,
  maxZoom: 1.1,
  /** The canvas height, in screen pixels; the upper bound is the CSS `maxHeight` below. */
  minHeight: 176,
  maxHeight: "min(70vh, 44rem)",
} as const;

/** The zoom controls' "Show the whole Workflow": everything at once, however small. */
export const SHOW_ALL_OPTIONS = { padding: 0.12, maxZoom: GRAPH_VIEWPORT.maxZoom } as const;

export interface Bounds {
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
}

export interface Size {
  readonly width: number;
  readonly height: number;
}

export interface Viewport {
  readonly x: number;
  readonly y: number;
  readonly zoom: number;
}

/** The box around the given top-level nodes; `null` for a graph without nodes. */
export function graphBounds(boxes: Iterable<NodeBox>): Bounds | null {
  let left = Number.POSITIVE_INFINITY;
  let top = Number.POSITIVE_INFINITY;
  let right = Number.NEGATIVE_INFINITY;
  let bottom = Number.NEGATIVE_INFINITY;
  for (const box of boxes) {
    left = Math.min(left, box.x);
    top = Math.min(top, box.y);
    right = Math.max(right, box.x + box.width);
    bottom = Math.max(bottom, box.y + box.height);
  }
  return left === Number.POSITIVE_INFINITY ? null : { x: left, y: top, width: right - left, height: bottom - top };
}

/** The zoom that fits the graph's width, kept between readable and the maximum. */
function widthZoom(bounds: Bounds, canvasWidth: number): number {
  const fit = (canvasWidth - 2 * GRAPH_VIEWPORT.padding) / Math.max(bounds.width, 1);
  return clamp(fit, GRAPH_VIEWPORT.readableZoom, GRAPH_VIEWPORT.maxZoom);
}

/** The canvas height in pixels that shows the whole graph's height at its opening zoom. */
export function fittedCanvasHeight(bounds: Bounds | null, canvasWidth: number): number {
  if (bounds === null || canvasWidth <= 0) {
    return GRAPH_VIEWPORT.minHeight;
  }
  return Math.max(GRAPH_VIEWPORT.minHeight, Math.ceil(bounds.height * widthZoom(bounds, canvasWidth) + 2 * GRAPH_VIEWPORT.padding));
}

/**
 * The opening viewport for a canvas of `canvas` size: the graph centred where it fits,
 * its first step at the left edge where it is wider, and its top at the top where taller.
 */
export function openingViewport(bounds: Bounds, canvas: Size): Viewport {
  const { padding, readableZoom, maxZoom } = GRAPH_VIEWPORT;
  const heightFit = (canvas.height - 2 * padding) / Math.max(bounds.height, 1);
  const zoom = clamp(Math.min(widthZoom(bounds, canvas.width), heightFit), readableZoom, maxZoom);
  return {
    x: axisOffset(bounds.x, bounds.width, canvas.width, zoom),
    y: axisOffset(bounds.y, bounds.height, canvas.height, zoom),
    zoom,
  };
}

function axisOffset(start: number, length: number, canvasLength: number, zoom: number): number {
  const free = canvasLength - length * zoom;
  return (free >= 2 * GRAPH_VIEWPORT.padding ? free / 2 : GRAPH_VIEWPORT.padding) - start * zoom;
}

function clamp(value: number, low: number, high: number): number {
  return Math.min(Math.max(value, low), high);
}

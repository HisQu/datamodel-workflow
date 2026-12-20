import type { NodeBox } from "../model/graphLayout";

/**
 * Where the read-only graph opens, and how tall its canvas is. The graph opens fitted to
 * the canvas, but never smaller than a zoom where the node text still reads (about 10 px
 * and more): a graph too big for that starts at its first step, top left, and the user pans
 * or zooms out from there. On the Workflow page the canvas fills the window below it; in a
 * Thread it is as tall as the graph at its opening zoom, within bounds, so a short pipeline
 * leaves no empty canvas.
 */
export const GRAPH_VIEWPORT = {
  /** Around the graph, in screen pixels. */
  padding: 24,
  /** The node text is sized for 100 %; the graph never opens smaller than this. */
  readableZoom: 0.8,
  maxZoom: 1.1,
  /** The canvas height, in screen pixels; the upper bound is the CSS `maxHeight` below. */
  minHeight: 176,
  maxHeight: "min(70vh, 44rem)",
  /** A page-sized canvas: at least this tall, and this far from the window's bottom edge. */
  pageMinHeight: 384,
  pageBottomGap: 24,
} as const;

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

/**
 * How tall the canvas is, so that edges routed under the pipeline stay in view (R1). The
 * cards decide the height as before: a page-sized canvas fills the window, a content-sized
 * one is as tall as the cards at their opening zoom, within its maximum. Where the cards
 * fit, the canvas then grows by the lanes under them, at the same zoom, beyond the
 * maximum or the window; the page scrolls. Where the cards do not fit, the user pans.
 *
 * `cards`: the cards' bounds; `drawn`: the cards' and the edges' bounds.
 */
export function canvasSize(
  sizing: "page" | "content",
  cards: Bounds | null,
  drawn: Bounds | null,
  canvasWidth: number,
  pageHeight: number,
): { readonly height: number; readonly maxHeight: string | undefined } {
  if (cards === null || drawn === null || canvasWidth <= 0) {
    return {
      height: sizing === "page" ? pageHeight : GRAPH_VIEWPORT.minHeight,
      maxHeight: sizing === "page" ? undefined : GRAPH_VIEWPORT.maxHeight,
    };
  }
  const zoom = widthZoom(drawn, canvasWidth);
  const lanes = Math.ceil(Math.max(0, drawn.y + drawn.height - (cards.y + cards.height)) * zoom);
  const cardsHeight = Math.max(GRAPH_VIEWPORT.minHeight, Math.ceil(cards.height * zoom + 2 * GRAPH_VIEWPORT.padding));
  if (sizing === "content") {
    return {
      height: cardsHeight + lanes,
      maxHeight: lanes === 0 ? GRAPH_VIEWPORT.maxHeight : `calc(${GRAPH_VIEWPORT.maxHeight} + ${String(lanes)}px)`,
    };
  }
  return {
    height: cardsHeight <= pageHeight ? Math.max(pageHeight, cardsHeight + lanes) : pageHeight,
    maxHeight: undefined,
  };
}

/** The height of a canvas that fills the window below `top` (its distance from the window's top). */
export function pageCanvasHeight(top: number, windowHeight: number): number {
  return Math.max(GRAPH_VIEWPORT.pageMinHeight, Math.floor(windowHeight - top - GRAPH_VIEWPORT.pageBottomGap));
}

/**
 * The opening viewport for a canvas of `canvas` size: the graph centred across where it
 * fits and its first step at the left edge where it is wider; its top at the top, where
 * reading starts.
 */
export function openingViewport(bounds: Bounds, canvas: Size): Viewport {
  const { padding, readableZoom, maxZoom } = GRAPH_VIEWPORT;
  const heightFit = (canvas.height - 2 * padding) / Math.max(bounds.height, 1);
  const zoom = clamp(Math.min(widthZoom(bounds, canvas.width), heightFit), readableZoom, maxZoom);
  return {
    x: axisOffset(bounds.x, bounds.width, canvas.width, zoom),
    y: padding - bounds.y * zoom,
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

/** Whether the whole graph is in view at `zoom`, with the padding around it. */
export function fitsAt(bounds: Bounds, zoom: number, canvas: Size): boolean {
  const { padding } = GRAPH_VIEWPORT;
  return (
    bounds.width * zoom + 2 * padding <= canvas.width + 0.5 && bounds.height * zoom + 2 * padding <= canvas.height + 0.5
  );
}

/**
 * The viewport that shows `box` (graph coordinates) with the least movement, at the same
 * zoom; `null` when it is in view already. A box bigger than the canvas shows its top left.
 */
export function keepInView(viewport: Viewport, box: Bounds, canvas: Size): Viewport | null {
  const { padding } = GRAPH_VIEWPORT;
  const shift = (start: number, length: number, offset: number, canvasLength: number) => {
    const low = start * viewport.zoom + offset;
    const high = low + length * viewport.zoom;
    if (low < padding) {
      return padding - low;
    }
    return high > canvasLength - padding ? Math.max(canvasLength - padding - high, padding - low) : 0;
  };
  const dx = shift(box.x, box.width, viewport.x, canvas.width);
  const dy = shift(box.y, box.height, viewport.y, canvas.height);
  return dx === 0 && dy === 0 ? null : { x: viewport.x + dx, y: viewport.y + dy, zoom: viewport.zoom };
}

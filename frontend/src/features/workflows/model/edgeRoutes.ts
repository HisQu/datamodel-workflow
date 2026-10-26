import type { Point } from "./cardGeometry";
import type { NodeBox } from "./graphLayout";
import type { GraphEdge, GraphNode, WorkflowGraph } from "./workflowGraph";

/**
 * The path of every edge, in graph coordinates (P-14), from the anchors the cards draw
 * their ports at (`cardGeometry`). Edges never take their ends from measured handles, so
 * they meet their ports whatever the zoom, the page's own scaling, or when the canvas was
 * measured (React Flow measures handles once, divided by its own zoom only). Pure.
 *
 * A pipeline edge to the next step turns once in the gap between the cards; an edge that
 * skips steps runs under the row, each in its own lane; an input's edge curves down into
 * its tab; `then` is a straight line between the cards' sides at header height.
 */

export interface EdgeRoute {
  readonly source: Point;
  readonly target: Point;
  /** An SVG path from `source` to `target`. */
  readonly path: string;
  /** A box the path stays inside, in graph coordinates: the canvas fits it too. */
  readonly extent: { readonly x: number; readonly y: number; readonly width: number; readonly height: number };
}

/** A node's anchors relative to its box: its ports' and its `then` height. */
export interface NodeAnchors {
  readonly anchors: ReadonlyMap<string, Point>;
  readonly thenY: number;
}

export const EDGE_ROUTING = {
  cornerRadius: 8,
  /** Under the lowest card of the row: the first lane. */
  laneGap: 22,
  /** Between lanes. */
  laneSpacing: 10,
  /** The vertical runs of a skip edge stand this far beside the cards, plus its lane's share. */
  skipOffset: 12,
  skipOffsetPerLane: 5,
  /** Under the lowest lane, so its line and arrow are not at the level's edge. */
  laneMargin: 12,
} as const;

/** The edges that skip steps, by the level they run under (their target's parent). */
export function skipEdgesByLevel(graph: WorkflowGraph): ReadonlyMap<string | null, readonly GraphEdge[]> {
  const parentOf = new Map(graph.nodes.map((node) => [node.id, node.parentId]));
  const byLevel = new Map<string | null, GraphEdge[]>();
  for (const edge of graph.edges) {
    if (edge.route === "skip") {
      const level = parentOf.get(edge.target) ?? null;
      byLevel.set(level, [...(byLevel.get(level) ?? []), edge]);
    }
  }
  return byLevel;
}

/** The depth the lanes of `count` skip edges take under their row; 0 without any. */
export function skipLanesDepth(count: number): number {
  return count === 0 ? 0 : EDGE_ROUTING.laneGap + (count - 1) * EDGE_ROUTING.laneSpacing + EDGE_ROUTING.laneMargin;
}

export function edgeRoutes(graph: WorkflowGraph, boxes: ReadonlyMap<string, NodeBox>, anchorsOf: (node: GraphNode) => NodeAnchors): ReadonlyMap<string, EdgeRoute> {
  const nodes = new Map(graph.nodes.map((node) => [node.id, node]));
  const origin = absoluteOrigins(graph, boxes);
  const anchors = new Map(graph.nodes.map((node) => [node.id, anchorsOf(node)]));
  const lanes = skipLanes(graph, boxes, origin);
  const routes = new Map<string, EdgeRoute>();
  for (const edge of graph.edges) {
    const source = nodes.get(edge.source);
    const target = nodes.get(edge.target);
    const sourceBox = boxes.get(edge.source);
    const targetBox = boxes.get(edge.target);
    const sourceOrigin = origin.get(edge.source);
    const targetOrigin = origin.get(edge.target);
    if (source === undefined || target === undefined || sourceBox === undefined || targetBox === undefined || sourceOrigin === undefined || targetOrigin === undefined) {
      continue;
    }
    const sourceAnchors = anchors.get(source.id);
    const targetAnchors = anchors.get(target.id);
    const start = edge.kind === "then" ? { x: sourceBox.width, y: sourceAnchors?.thenY ?? 0 } : edge.sourcePort === null ? undefined : sourceAnchors?.anchors.get(edge.sourcePort);
    const end = edge.kind === "then" ? { x: 0, y: targetAnchors?.thenY ?? 0 } : edge.targetPort === null ? undefined : targetAnchors?.anchors.get(edge.targetPort);
    if (start === undefined || end === undefined) {
      continue;
    }
    const from = { x: sourceOrigin.x + start.x, y: sourceOrigin.y + start.y };
    const to = { x: targetOrigin.x + end.x, y: targetOrigin.y + end.y };
    const leavesRight = start.x >= sourceBox.width;
    const points = pointsOf(edge, from, to, leavesRight, lanes.get(edge.id) ?? null);
    routes.set(edge.id, { source: from, target: to, path: points.curve ? curvePath(points.points) : roundedPath(points.points), extent: extentOf(points.points) });
  }
  return routes;
}

/**
 * The points of an edge's route: the corners of a polyline, or for an input's curve its
 * start, two control points and its end. The path stays inside their box.
 */
function pointsOf(edge: GraphEdge, from: Point, to: Point, leavesRight: boolean, lane: SkipLane | null): { readonly points: readonly Point[]; readonly curve: boolean } {
  if (edge.route === "feed") {
    // Down from an input's bottom (or out of a step's right side inside an open input) into a tab.
    const drop = Math.max(24, (to.y - from.y) / 2);
    const first = leavesRight ? { x: from.x + drop, y: from.y } : { x: from.x, y: from.y + drop };
    return { points: [from, first, { x: to.x, y: to.y - drop }, to], curve: true };
  }
  if (edge.route === "skip" && lane !== null) {
    const out = from.x + EDGE_ROUTING.skipOffset + lane.index * EDGE_ROUTING.skipOffsetPerLane;
    const back = to.x - EDGE_ROUTING.skipOffset - lane.index * EDGE_ROUTING.skipOffsetPerLane;
    return { points: [from, { x: out, y: from.y }, { x: out, y: lane.y }, { x: back, y: lane.y }, { x: back, y: to.y }, to], curve: false };
  }
  return { points: oneTurn(from, to), curve: false };
}

/** A plain route between two points, for an edge whose card is being dragged: one turn in the middle. */
export function pathBetween(from: Point, to: Point): string {
  return roundedPath(oneTurn(from, to));
}

function oneTurn(from: Point, to: Point): Point[] {
  if (Math.abs(from.y - to.y) < 0.5) {
    return [from, to];
  }
  const middle = from.x + (to.x - from.x) / 2;
  return [from, { x: middle, y: from.y }, { x: middle, y: to.y }, to];
}

/** A cubic curve through a start, two control points and an end. */
function curvePath([from, first, second, to]: readonly Point[]): string {
  const at = (point: Point | undefined) => (point === undefined ? "0 0" : `${n(point.x)} ${n(point.y)}`);
  return `M ${at(from)} C ${at(first)} ${at(second)} ${at(to)}`;
}

function extentOf(points: readonly Point[]): EdgeRoute["extent"] {
  const x = Math.min(...points.map((point) => point.x));
  const y = Math.min(...points.map((point) => point.y));
  return { x, y, width: Math.max(...points.map((point) => point.x)) - x, height: Math.max(...points.map((point) => point.y)) - y };
}

/** A polyline of horizontal and vertical runs, its corners rounded. */
export function roundedPath(points: readonly Point[]): string {
  const [first, ...rest] = points;
  if (first === undefined) {
    return "";
  }
  let path = `M ${n(first.x)} ${n(first.y)}`;
  rest.forEach((corner, index) => {
    const before = points[index] ?? first;
    const after = rest[index + 1];
    if (after === undefined) {
      path += ` L ${n(corner.x)} ${n(corner.y)}`;
      return;
    }
    const radius = Math.min(EDGE_ROUTING.cornerRadius, distance(before, corner) / 2, distance(corner, after) / 2);
    const entry = towards(corner, before, radius);
    const exit = towards(corner, after, radius);
    path += ` L ${n(entry.x)} ${n(entry.y)} Q ${n(corner.x)} ${n(corner.y)} ${n(exit.x)} ${n(exit.y)}`;
  });
  return path;
}

interface SkipLane {
  readonly index: number;
  readonly y: number;
}

/** Each skip edge's lane under its level's row: shorter spans nearer the row. */
function skipLanes(graph: WorkflowGraph, boxes: ReadonlyMap<string, NodeBox>, origin: ReadonlyMap<string, Point>): ReadonlyMap<string, SkipLane> {
  const rowBottom = new Map<string | null, number>();
  for (const node of graph.nodes) {
    const box = boxes.get(node.id);
    const at = origin.get(node.id);
    if (node.band === "main" && box !== undefined && at !== undefined) {
      rowBottom.set(node.parentId, Math.max(rowBottom.get(node.parentId) ?? Number.NEGATIVE_INFINITY, at.y + box.height));
    }
  }
  const byLevel = skipEdgesByLevel(graph);
  const lanes = new Map<string, SkipLane>();
  for (const [level, edges] of byLevel) {
    const span = (edge: GraphEdge) => Math.abs((origin.get(edge.target)?.x ?? 0) - (origin.get(edge.source)?.x ?? 0));
    [...edges]
      .sort((left, right) => span(left) - span(right))
      .forEach((edge, index) => {
        lanes.set(edge.id, { index, y: (rowBottom.get(level) ?? 0) + EDGE_ROUTING.laneGap + index * EDGE_ROUTING.laneSpacing });
      });
  }
  return lanes;
}

/** Each node's top left in graph coordinates: boxes are relative to their frame. */
export function absoluteOrigins(graph: WorkflowGraph, boxes: ReadonlyMap<string, NodeBox>): ReadonlyMap<string, Point> {
  const origins = new Map<string, Point>();
  // Parents come before their children (`workflowGraph`).
  for (const node of graph.nodes) {
    const box = boxes.get(node.id);
    if (box === undefined) {
      continue;
    }
    const parent = node.parentId === null ? { x: 0, y: 0 } : origins.get(node.parentId);
    if (parent !== undefined) {
      origins.set(node.id, { x: parent.x + box.x, y: parent.y + box.y });
    }
  }
  return origins;
}

function distance(a: Point, b: Point): number {
  return Math.hypot(b.x - a.x, b.y - a.y);
}

function towards(from: Point, to: Point, length: number): Point {
  const total = distance(from, to);
  return total === 0 ? from : { x: from.x + ((to.x - from.x) * length) / total, y: from.y + ((to.y - from.y) * length) / total };
}

function n(value: number): string {
  return String(Math.round(value * 10) / 10);
}

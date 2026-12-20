import dagre from "@dagrejs/dagre";
import type { WorkflowGraphLayout } from "../../../api/userPreferencesApi";
import { placeColumn } from "./columnLayout";
import { channelGap, skipLanesDepth, skipPlan } from "./skipChannels";
import { graphLevels, type GraphLevels } from "./graphLevels";
import { isExpandable, type GraphNode, type WorkflowGraph } from "./workflowGraph";

/**
 * Where each node of a `WorkflowGraph` goes (P-14). The main pipeline is one straight
 * row, left to right, its cards aligned at the top so that their port rows line up; the
 * inputs of each level sit in a band above it, each cluster of
 * inputs over the first pipeline step it feeds. Vertical (F59, the user's setting), the
 * pipeline is a column on the left and each cluster sits to its right (`columnLayout`). Clusters are laid out by dagre from top to
 * bottom, so independent inputs stand side by side and a chain of inputs flows down into
 * the pipeline. An expanded node is a frame around its own
 * level's layout, which follows the same rules, so every depth looks alike.
 *
 * Positions are relative to the parent frame, as React Flow's `parentId` expects.
 */

export interface NodeBox {
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
}

export const GRAPH_LAYOUT = {
  /** The narrowest open frame. */
  nodeWidth: 224,
  /** Inside an expanded frame, around its content. */
  framePadding: 20,
  /** Above an expanded frame's content: its kind, a title of up to two lines, the collapse button. */
  frameHeader: 84,
  /** Between pipeline steps: room for an edge's turn and for routing under the row. */
  stepGap: 44,
  /** Between the input band and the pipeline. */
  bandGap: 72,
  /** Between input clusters, and between nodes within one. */
  clusterGap: 24,
} as const;

export interface Size {
  readonly width: number;
  readonly height: number;
}

/** The size of a node drawn as a card; an open frame is sized by what it holds. */
export type CardSize = (node: GraphNode) => Size;

/** Which way the pipeline runs: the user's setting (F59). */
export type GraphOrientation = WorkflowGraphLayout;

/** A level's inputs that lead first to `anchor`, laid out together from (0, 0). */
export interface InputCluster {
  /** The first pipeline step they lead to; `null` for none. */
  readonly anchor: string | null;
  readonly members: readonly string[];
  readonly size: Size;
}

/** A node's box while its level is laid out, before the level is moved to start at (0, 0). */
export interface PlacedBox extends Size {
  x: number;
  y: number;
}

/** `cardSize` sizes the cards: the view's from their ports and density, the editor's fixed. */
export function layoutWorkflowGraph(
  graph: WorkflowGraph,
  cardSize: CardSize,
  orientation: GraphOrientation = "horizontal",
): ReadonlyMap<string, NodeBox> {
  const boxes = new Map<string, NodeBox>();
  const plan = skipPlan(graph);
  layoutLevel(null, {
    orientation,
    levels: graphLevels(graph),
    boxes,
    cardSize,
    skipsAt: (level) => plan.lanes.get(level) ?? 0,
    gapAfter: (left, right) => channelGap(plan, left, right, GRAPH_LAYOUT.stepGap),
  });
  return boxes;
}

interface LayoutContext {
  readonly orientation: GraphOrientation;
  readonly levels: GraphLevels;
  readonly boxes: Map<string, NodeBox>;
  readonly cardSize: CardSize;
  /** How many edges skip steps at a level: each takes a lane under its row (`skipChannels`). */
  readonly skipsAt: (parentId: string | null) => number;
  /** The gap between two neighbouring pipeline cards: room for the channels beside (vertical: between) them. */
  readonly gapAfter: (left: string, right: string) => number;
}

/** Lays out one level's nodes from (0, 0) and returns the size they take. */
function layoutLevel(parentId: string | null, context: LayoutContext): Size {
  const nodes = context.levels.childrenOf(parentId);
  const placed = new Map<string, PlacedBox>(nodes.map((node) => [node.id, { x: 0, y: 0, ...nodeSize(node, context) }]));
  const main = nodes.filter((node) => node.band === "main");
  const inputs = nodes.filter((node) => node.band === "input");
  const levelEdges = context.levels.edgesAt(parentId);
  const clusters = inputClusters(inputs, main, levelEdges).map(({ anchor, members }): InputCluster => ({
    anchor,
    members,
    size: layoutCluster(members, levelEdges, placed),
  }));
  const lanes = context.skipsAt(parentId);
  if (context.orientation === "vertical") {
    const inputIds = new Set(inputs.map((node) => node.id));
    const mainIds = new Set(main.map((node) => node.id));
    const feeds = levelEdges.filter(([source, target]) => inputIds.has(source) && mainIds.has(target));
    const { channelsRight } = placeColumn(main, clusters, placed, { gapAfter: context.gapAfter, lanes, feeds });
    const size = normalise(nodes, placed, context);
    // The channels right of the column belong to the level, with inputs beside it or not.
    return { width: Math.max(size.width, channelsRight), height: size.height };
  }
  const rowBottom = placeRow(main, inputs.length > 0, clusters, placed, context);
  const size = normalise(nodes, placed, context);
  // The lanes of edges that skip steps run under the row: the level holds them too.
  return { width: size.width, height: Math.max(size.height, rowBottom + skipLanesDepth(lanes)) };
}

/** The pipeline left to right, each cluster in the band above the first step it feeds; returns the row's bottom. */
function placeRow(
  main: readonly GraphNode[],
  hasInputs: boolean,
  clusters: readonly InputCluster[],
  placed: ReadonlyMap<string, PlacedBox>,
  context: LayoutContext,
): number {
  let x = 0;
  main.forEach((node, index) => {
    const box = mustGet(placed, node.id);
    box.x = x;
    const next = main[index + 1];
    x += box.width + (next === undefined ? GRAPH_LAYOUT.stepGap : context.gapAfter(node.id, next.id));
  });

  let clusterLeft = Number.NEGATIVE_INFINITY;
  let bandHeight = 0;
  const lefts: number[] = [];
  for (const { anchor, size } of clusters) {
    const anchorBox = anchor === null ? null : mustGet(placed, anchor);
    const wanted = anchorBox === null ? x : anchorBox.x + anchorBox.width / 2 - size.width / 2;
    const left = Math.max(wanted, clusterLeft);
    lefts.push(left);
    clusterLeft = left + size.width + GRAPH_LAYOUT.clusterGap;
    bandHeight = Math.max(bandHeight, size.height);
  }
  // Inputs sit on the band's floor, right above the pipeline.
  clusters.forEach(({ members, size }, index) => {
    for (const id of members) {
      const box = mustGet(placed, id);
      box.x += lefts[index] ?? 0;
      box.y += bandHeight - size.height;
    }
  });

  const rowTop = hasInputs ? bandHeight + GRAPH_LAYOUT.bandGap : 0;
  for (const node of main) {
    mustGet(placed, node.id).y = rowTop;
  }
  return Math.max(0, ...main.map((node) => rowTop + mustGet(placed, node.id).height));
}

function nodeSize(node: GraphNode, context: LayoutContext): Size {
  if (!isExpandable(node) || !node.expanded) {
    return context.cardSize(node);
  }
  const content = layoutLevel(node.id, context);
  for (const child of context.levels.childrenOf(node.id)) {
    const box = mustGet(context.boxes, child.id);
    context.boxes.set(child.id, { ...box, x: box.x + GRAPH_LAYOUT.framePadding, y: box.y + GRAPH_LAYOUT.frameHeader });
  }
  return {
    width: Math.max(GRAPH_LAYOUT.nodeWidth, content.width + 2 * GRAPH_LAYOUT.framePadding),
    height: content.height + GRAPH_LAYOUT.frameHeader + GRAPH_LAYOUT.framePadding,
  };
}

/**
 * Inputs grouped by the first pipeline step they lead to, in pipeline order; inputs that
 * lead to none come last.
 */
function inputClusters(
  inputs: readonly GraphNode[],
  main: readonly GraphNode[],
  edges: readonly (readonly [string, string])[],
) {
  const mainOrder = new Map(main.map((node, index) => [node.id, index]));
  const anchorOf = (start: string): string | null => {
    const seen = new Set([start]);
    const queue = [start];
    let best: string | null = null;
    while (queue.length > 0) {
      const current = queue.shift() ?? start;
      for (const [source, target] of edges) {
        if (source !== current || seen.has(target)) {
          continue;
        }
        seen.add(target);
        const order = mainOrder.get(target);
        if (order === undefined) {
          queue.push(target);
        } else if (best === null || order < (mainOrder.get(best) ?? Infinity)) {
          best = target;
        }
      }
    }
    return best;
  };
  const byAnchor = new Map<string | null, string[]>();
  for (const input of inputs) {
    const anchor = anchorOf(input.id);
    byAnchor.set(anchor, [...(byAnchor.get(anchor) ?? []), input.id]);
  }
  const order = (anchor: string | null) => (anchor === null ? Infinity : (mainOrder.get(anchor) ?? Infinity));
  return [...byAnchor.entries()]
    .sort(([a], [b]) => order(a) - order(b))
    .map(([anchor, members]) => ({ anchor, members }));
}

/** Lays out one cluster with dagre, top to bottom, from (0, 0). */
function layoutCluster(
  members: readonly string[],
  edges: readonly (readonly [string, string])[],
  placed: ReadonlyMap<string, PlacedBox>,
): Size {
  const graph = new dagre.graphlib.Graph();
  graph.setGraph({
    rankdir: "TB",
    nodesep: GRAPH_LAYOUT.clusterGap,
    ranksep: GRAPH_LAYOUT.bandGap,
    marginx: 0,
    marginy: 0,
  });
  graph.setDefaultEdgeLabel(() => ({}));
  const inCluster = new Set(members);
  for (const id of members) {
    const box = mustGet(placed, id);
    graph.setNode(id, { width: box.width, height: box.height });
  }
  for (const [source, target] of edges) {
    if (inCluster.has(source) && inCluster.has(target)) {
      graph.setEdge(source, target);
    }
  }
  dagre.layout(graph);
  let right = 0;
  let bottom = 0;
  let left = Infinity;
  let top = Infinity;
  for (const id of members) {
    const box = mustGet(placed, id);
    const centre = graph.node(id) as { x: number; y: number };
    box.x = centre.x - box.width / 2;
    box.y = centre.y - box.height / 2;
    left = Math.min(left, box.x);
    top = Math.min(top, box.y);
  }
  for (const id of members) {
    const box = mustGet(placed, id);
    box.x -= left;
    box.y -= top;
    right = Math.max(right, box.x + box.width);
    bottom = Math.max(bottom, box.y + box.height);
  }
  return { width: right, height: bottom };
}

/** Moves the level to start at (0, 0), records its boxes and returns its size. */
function normalise(nodes: readonly GraphNode[], placed: ReadonlyMap<string, PlacedBox>, context: LayoutContext): Size {
  const boxes = nodes.map((node) => ({ id: node.id, box: mustGet(placed, node.id) }));
  const left = Math.min(0, ...boxes.map(({ box }) => box.x));
  // Only a column puts inputs above its first card's top.
  const top = Math.min(0, ...boxes.map(({ box }) => box.y));
  let width = 0;
  let height = 0;
  for (const { id, box } of boxes) {
    const shifted = { x: box.x - left, y: box.y - top, width: box.width, height: box.height };
    // Children are relative to their frame: moving a frame moves nothing inside it.
    context.boxes.set(id, shifted);
    width = Math.max(width, shifted.x + shifted.width);
    height = Math.max(height, shifted.y + shifted.height);
  }
  return { width, height };
}

export function mustGet<V>(map: ReadonlyMap<string, V>, key: string): V {
  const value = map.get(key);
  if (value === undefined) {
    throw new Error(`graph layout: no node ${key}`);
  }
  return value;
}

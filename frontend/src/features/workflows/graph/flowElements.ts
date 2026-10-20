import { MarkerType, type Edge, type Node } from "@xyflow/react";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import type { NodeBox } from "../model/graphLayout";
import type { GraphEdge, GraphNode, WorkflowGraph } from "../model/workflowGraph";
import type { NodeText } from "./nodeText";

/**
 * The graph model and its layout as React Flow nodes and edges. Nothing here decides what
 * is shown or where; it only translates (P-14: React Flow only renders).
 */

export interface ProcessNodeData extends Record<string, unknown> {
  readonly node: GraphNode;
  readonly state: StepProgressState | null;
  readonly text: NodeText;
}

export type ProcessFlowNode = Node<ProcessNodeData, "processStep" | "processExpandable">;

/** Handle IDs: the pipeline flows left to right; inputs feed in from above; skips run below. */
export const HANDLES = { flowIn: "left", flowOut: "right", feedIn: "top", bottomOut: "bottom", skipIn: "bottom-in" } as const;

const EDGE_HANDLES: Readonly<Record<GraphEdge["route"], { readonly sourceHandle: string; readonly targetHandle: string }>> = {
  flow: { sourceHandle: HANDLES.flowOut, targetHandle: HANDLES.flowIn },
  feed: { sourceHandle: HANDLES.bottomOut, targetHandle: HANDLES.feedIn },
  skip: { sourceHandle: HANDLES.bottomOut, targetHandle: HANDLES.skipIn },
};

export function flowElements(
  graph: WorkflowGraph,
  boxes: ReadonlyMap<string, NodeBox>,
  states: ReadonlyMap<string, StepProgressState>,
  describe: (node: GraphNode, state: StepProgressState | null) => NodeText,
): { nodes: ProcessFlowNode[]; edges: Edge[] } {
  const depthOf = new Map(graph.nodes.map((node) => [node.id, node.depth]));
  const optional = new Set(graph.nodes.filter((node) => node.kind === "step" && node.start === "on_request").map((node) => node.id));
  const nodes = graph.nodes.flatMap((node): ProcessFlowNode[] => {
    const box = boxes.get(node.id);
    if (box === undefined) {
      return [];
    }
    const state = states.get(node.id) ?? null;
    const text = describe(node, state);
    return [
      {
        id: node.id,
        type: node.kind === "step" ? "processStep" : "processExpandable",
        position: { x: box.x, y: box.y },
        width: box.width,
        height: box.height,
        style: { width: box.width, height: box.height },
        ...(node.parentId === null ? {} : { parentId: node.parentId, extent: "parent" as const }),
        data: { node, state, text },
        ariaLabel: text.label,
        draggable: false,
        connectable: false,
        selectable: false,
        // The node's buttons and links take the focus; the node itself is a labelled group.
        focusable: false,
      },
    ];
  });
  const edges = graph.edges.map((edge) => flowEdge(edge, Math.max(depthOf.get(edge.source) ?? 0, depthOf.get(edge.target) ?? 0), optional.has(edge.target)));
  return { nodes, edges };
}

/** `toOptional`: the edge leads to a step that runs only on request. */
function flowEdge(edge: GraphEdge, depth: number, toOptional: boolean): Edge {
  return {
    id: edge.id,
    source: edge.source,
    target: edge.target,
    ...EDGE_HANDLES[edge.route],
    type: "smoothstep",
    className: `app-flow-edge app-flow-edge-${edge.kind}${toOptional && edge.kind === "sequence" ? " app-flow-edge-optional" : ""}`,
    markerEnd: { type: MarkerType.ArrowClosed, width: 16, height: 16 },
    ...(edge.inputs.length === 0 ? {} : { label: edge.inputs.join(", "), labelBgPadding: [4, 2] as [number, number], labelBgBorderRadius: 4 }),
    // Edges between steps inside an open frame are drawn above the frame.
    zIndex: depth,
    focusable: false,
    selectable: false,
  };
}

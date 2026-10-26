import { MarkerType, type Edge, type Node } from "@xyflow/react";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import type { CardGeometry, Point } from "../model/cardGeometry";
import { absoluteOrigins, type EdgeRoute } from "../model/edgeRoutes";
import type { NodeBox } from "../model/graphLayout";
import { isExpandable, stepKeyOf, type GraphEdge, type GraphNode, type WorkflowGraph } from "../model/workflowGraph";
import type { EditMarks } from "./canvasEditing";
import type { DetailContext } from "./detailLines";
import type { NodeText } from "./nodeText";

/**
 * The graph model and its layout as React Flow nodes and edges, for the read view and the
 * editor alike. Nothing here decides what is shown or where; it only translates (P-14:
 * React Flow only renders). Each port is a handle, so React Flow knows which edge belongs
 * where; the edge's path comes from the layout's anchors (`edgeRoutes`), never from where
 * React Flow measured the handle.
 */

/** What the view knows about each node beyond the graph model. */
export interface NodeDescription {
  readonly state: StepProgressState | null;
  readonly text: NodeText;
  /** A card's geometry; `null` for an open frame, which holds other nodes. */
  readonly geometry: CardGeometry | null;
  /** An open frame's port anchors; `null` for a card. */
  readonly frameAnchors: ReadonlyMap<string, Point> | null;
  /** Its card is open: it shows its settings. */
  readonly open: boolean;
  /** What an open card's settings need beyond the node; `null` while closed. */
  readonly details: Omit<DetailContext, "promptSections"> | null;
  /** In the editor: its marks; `null` in the read view. */
  readonly edit: EditMarks | null;
}

export interface ProcessNodeData extends NodeDescription, Record<string, unknown> {
  readonly node: GraphNode;
  /** Drawn in the editor. */
  readonly editing: boolean;
  /** In the editor: its bindable ports take a binding dragged from one to another. */
  readonly connectable: boolean;
}

export type ProcessFlowNode = Node<ProcessNodeData, "processCard" | "processFrame">;

export interface PortEdgeData extends Record<string, unknown> {
  readonly route: EdgeRoute;
  readonly kind: GraphEdge["kind"];
  /** Where the layout put both cards: a card dragged away from it takes the edge's end along. */
  readonly sourceOrigin: Point;
  readonly targetOrigin: Point;
}

export type PortFlowEdge = Edge<PortEdgeData, "port">;

/** The handles a `then` arrow runs between: the cards' sides at header height. */
export const THEN_HANDLES = { in: "then:in", out: "then:out" } as const;

const MARKERS: Readonly<Record<GraphEdge["kind"], { readonly size: number; readonly color: string }>> = {
  step_result: { size: 16, color: "var(--app-flow-edge-step)" },
  read: { size: 14, color: "var(--app-flow-edge-read)" },
  then: { size: 12, color: "var(--app-flow-edge-then)" },
};

/** The key of one of the Workflow's own steps, the ones the editor edits; `null` for any other node. */
export function ownStepKey(node: GraphNode): string | null {
  return node.parentId === null ? stepKeyOf(node) : null;
}

/** `editing`: the editor's canvas, where main steps move along the row and ports bind. */
export function flowElements(
  graph: WorkflowGraph,
  boxes: ReadonlyMap<string, NodeBox>,
  routes: ReadonlyMap<string, EdgeRoute>,
  describe: (node: GraphNode) => NodeDescription,
  editing: boolean,
): { nodes: ProcessFlowNode[]; edges: PortFlowEdge[] } {
  const depthOf = new Map(graph.nodes.map((node) => [node.id, node.depth]));
  const origins = absoluteOrigins(graph, boxes);
  const onRequest = new Set(graph.nodes.filter((node) => node.kind === "step" && node.start === "on_request").map((node) => node.id));
  const nodes = graph.nodes.flatMap((node): ProcessFlowNode[] => {
    const box = boxes.get(node.id);
    if (box === undefined) {
      return [];
    }
    const described = describe(node);
    // The editor edits the Workflow's own level: its steps bind and its pipeline moves.
    const ownStep = editing && ownStepKey(node) !== null;
    return [
      {
        id: node.id,
        type: isExpandable(node) && node.expanded ? "processFrame" : "processCard",
        position: { x: box.x, y: box.y },
        width: box.width,
        height: box.height,
        style: { width: box.width, height: box.height },
        ...(node.parentId === null ? {} : { parentId: node.parentId, extent: "parent" as const }),
        data: { node, ...described, editing, connectable: ownStep },
        ariaLabel: described.text.label,
        // The order is the draft's; where a step is dropped along the row says where it goes.
        draggable: ownStep && node.band === "main",
        connectable: ownStep,
        selectable: false,
        // The node's buttons and links take the focus; the node itself is a labelled group.
        focusable: false,
        // An open card stands above its neighbours.
        ...(described.open ? { zIndex: 10 + node.depth } : {}),
      },
    ];
  });
  const edges = graph.edges.flatMap((edge): PortFlowEdge[] => {
    const route = routes.get(edge.id);
    const sourceOrigin = origins.get(edge.source);
    const targetOrigin = origins.get(edge.target);
    if (route === undefined || sourceOrigin === undefined || targetOrigin === undefined) {
      return [];
    }
    const dotted = edge.kind === "then" && onRequest.has(edge.target);
    return [
      {
        id: edge.id,
        type: "port",
        source: edge.source,
        target: edge.target,
        sourceHandle: edge.sourcePort ?? THEN_HANDLES.out,
        targetHandle: edge.targetPort ?? THEN_HANDLES.in,
        className: `app-flow-edge app-flow-edge-${edge.kind}${dotted ? " app-flow-edge-optional" : ""}`,
        markerEnd: { type: MarkerType.ArrowClosed, width: MARKERS[edge.kind].size, height: MARKERS[edge.kind].size, color: MARKERS[edge.kind].color },
        data: { route, kind: edge.kind, sourceOrigin, targetOrigin },
        // Edges between steps inside an open frame are drawn above the frame.
        zIndex: Math.max(depthOf.get(edge.source) ?? 0, depthOf.get(edge.target) ?? 0),
        focusable: false,
        selectable: false,
      },
    ];
  });
  return { nodes, edges };
}

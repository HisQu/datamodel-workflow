import { MarkerType, type Edge, type Node } from "@xyflow/react";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { WorkflowDefinition } from "../../../api/content/processDefinitions";
import type { NodeBox } from "../model/graphLayout";
import type { GraphNode, WorkflowGraph } from "../model/workflowGraph";
import { isStepUse } from "../model/workflowDraft";
import type { StepPorts } from "../model/workflowPorts";
import { HANDLES } from "../graph/flowElements";
import type { NodeText } from "../graph/nodeText";

/**
 * The editor's draft as React Flow nodes and edges (AU-6). Only the Workflow's own level is
 * drawn, sub-workflows and artifacts collapsed: the editor never edits inside them. Each
 * card has a port per input slot above and per output part below; a binding is an edge
 * from a part to a slot. The pipeline's order is the solid edge along the row.
 */

/** An editable card's handle for an input slot or an output part. */
export const portHandle = {
  input: (slot: string) => `in:${slot}`,
  output: (part: string) => `out:${part}`,
} as const;

export function portOfHandle(handle: string | null | undefined, side: "in" | "out"): string | null {
  return handle?.startsWith(`${side}:`) === true ? handle.slice(side.length + 1) : null;
}

export interface EditNodeData extends Record<string, unknown> {
  readonly node: GraphNode;
  readonly text: NodeText;
  /** `null` while the version's ports are read, or if it cannot be read. */
  readonly ports: StepPorts | null;
  /** Its input slots that a binding fills. */
  readonly bound: ReadonlySet<string>;
  /** Problems the server or the editor found on it. */
  readonly problemCount: number;
  readonly selected: boolean;
  /** New in this draft, or pinned to another version than the base. */
  readonly changed: boolean;
}

export type EditFlowNode = Node<EditNodeData, "editCard">;

/** The height of an editable card: kind, title, and a row of ports above and below. */
export const EDIT_CARD_HEIGHT = 128;

/** A Workflow draft as the view model reads it. */
export function definitionOfDraft(draft: WorkflowContent, reference: string): WorkflowDefinition {
  return {
    reference,
    name: draft.name,
    description: draft.description,
    exports: Object.fromEntries(Object.entries(draft.exports).map(([name, binding]) => [name, { fromStep: binding.from_step, part: binding.part }])),
    steps: draft.steps.map((step) =>
      isStepUse(step)
        ? {
            kind: "step" as const,
            key: step.key,
            role: step.role,
            step: step.step,
            start: step.start,
            inputBindings: Object.fromEntries(Object.entries(step.input_bindings).map(([slot, binding]) => [slot, { fromStep: binding.from_step, part: binding.part }])),
          }
        : { kind: "workflow" as const, key: step.key, role: step.role, workflow: step.workflow },
    ),
  };
}

export function editFlowElements(
  graph: WorkflowGraph,
  boxes: ReadonlyMap<string, NodeBox>,
  draft: WorkflowContent,
  describe: (node: GraphNode) => { readonly text: NodeText; readonly ports: StepPorts | null; readonly problemCount: number; readonly changed: boolean },
  selectedKey: string | null,
): { nodes: EditFlowNode[]; edges: Edge[] } {
  const bindings = new Map(draft.steps.map((step) => [step.key, isStepUse(step) ? step.input_bindings : {}]));
  const nodes = graph.nodes.flatMap((node): EditFlowNode[] => {
    const box = boxes.get(node.id);
    if (box === undefined || node.parentId !== null) {
      return [];
    }
    const described = describe(node);
    const key = node.kind === "artifact" ? null : node.stepKey;
    return [
      {
        id: node.id,
        type: "editCard",
        position: { x: box.x, y: box.y },
        width: box.width,
        height: box.height,
        style: { width: box.width, height: box.height },
        data: { node, ...described, bound: new Set(Object.keys(key === null ? {} : (bindings.get(key) ?? {}))), selected: key !== null && key === selectedKey },
        ariaLabel: described.text.label,
        // Main steps move along the row; the order is the draft's, not the position.
        draggable: node.kind !== "artifact" && node.band === "main",
        connectable: node.kind !== "artifact",
        selectable: false,
        focusable: false,
      },
    ];
  });
  const shown = new Set(nodes.map((node) => node.id));
  const edges: Edge[] = [];
  for (const edge of graph.edges) {
    if ((edge.kind === "sequence" || edge.kind === "artifact") && shown.has(edge.source) && shown.has(edge.target)) {
      edges.push({
        id: edge.id,
        source: edge.source,
        target: edge.target,
        sourceHandle: edge.kind === "sequence" ? HANDLES.flowOut : HANDLES.bottomOut,
        targetHandle: edge.kind === "sequence" ? HANDLES.flowIn : HANDLES.feedIn,
        type: "smoothstep",
        className: `app-flow-edge app-flow-edge-${edge.kind}`,
        markerEnd: { type: MarkerType.ArrowClosed, width: 14, height: 14 },
        focusable: false,
        selectable: false,
      });
    }
  }
  for (const [key, slots] of bindings) {
    for (const [slot, binding] of Object.entries(slots)) {
      if (!shown.has(key) || !shown.has(binding.from_step)) {
        continue;
      }
      edges.push({
        id: `binding:${binding.from_step}.${binding.part}->${key}.${slot}`,
        source: binding.from_step,
        target: key,
        sourceHandle: portHandle.output(binding.part),
        targetHandle: portHandle.input(slot),
        type: "smoothstep",
        className: "app-flow-edge app-flow-edge-data",
        markerEnd: { type: MarkerType.ArrowClosed, width: 14, height: 14 },
        // The ports at both ends name the part and the slot; a label would repeat them.
        focusable: false,
        selectable: false,
      });
    }
  }
  return { nodes, edges };
}

import { Background, Controls, ReactFlow, ReactFlowProvider, useNodesState, useReactFlow, type Connection } from "@xyflow/react";
import "@xyflow/react/dist/base.css";
import { useEffect, useMemo, type DragEvent } from "react";
import { useTranslation } from "react-i18next";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { ProcessCatalogue } from "../../../api/content/processDefinitions";
import { nodeText } from "../graph/nodeText";
import { GRAPH_LAYOUT, layoutWorkflowGraph } from "../model/graphLayout";
import { portOfHandle } from "../model/graphPorts";
import { stepKeyOf, workflowGraph, type GraphNode } from "../model/workflowGraph";
import { referenceOf, type Binding, type WorkflowRole } from "../model/workflowDraft";
import type { PortCatalogue } from "../model/workflowPorts";
import { EditCard } from "./EditCard";
import { EditCardContext } from "./editCardContext";
import { definitionOfDraft, EDIT_CARD_HEIGHT, editFlowElements, type EditFlowNode } from "./editFlowElements";
import { readPaletteDrag, type PaletteItem } from "./paletteDrag";

const NODE_TYPES = { editCard: EditCard };
const NO_EXPANSION = new Set<string>();
/** Every editable card is the same size: its ports sit in rows above and below its title. */
const EDIT_CARD_SIZE = { width: GRAPH_LAYOUT.nodeWidth, height: EDIT_CARD_HEIGHT };

interface EditGraphProps {
  draft: WorkflowContent;
  /** The base version's reference: the graph's own nodes are named by it. */
  reference: string;
  catalogue: ProcessCatalogue;
  ports: PortCatalogue;
  selectedKey: string | null;
  problemsByKey: ReadonlyMap<string, number>;
  changedKeys: ReadonlySet<string>;
  onSelect: (key: string) => void;
  onBind: (key: string, slot: string, from: Binding) => void;
  onMove: (key: string, before: string | null) => void;
  onDropItem: (item: PaletteItem, role: WorkflowRole) => void;
}

/** The Workflow draft as an editable graph (AU-6). Every gesture becomes one draft action. */
export default function EditGraph(props: EditGraphProps) {
  return (
    <ReactFlowProvider>
      <EditCanvas {...props} />
    </ReactFlowProvider>
  );
}

function EditCanvas({ draft, reference, catalogue, ports, selectedKey, problemsByKey, changedKeys, onSelect, onBind, onMove, onDropItem }: EditGraphProps) {
  const { t } = useTranslation();
  const { screenToFlowPosition, fitView } = useReactFlow();
  const graph = useMemo(() => workflowGraph(definitionOfDraft(draft, reference), catalogue, NO_EXPANSION), [draft, reference, catalogue]);
  const boxes = useMemo(() => layoutWorkflowGraph(graph, () => EDIT_CARD_SIZE), [graph]);
  const referenceByKey = useMemo(() => new Map(draft.steps.map((step) => [step.key, referenceOf(step)])), [draft]);
  const elements = useMemo(
    () =>
      editFlowElements(
        graph,
        boxes,
        draft,
        (node: GraphNode) => {
          const key = stepKeyOf(node);
          const pinned = key === null ? undefined : referenceByKey.get(key);
          return {
            text: nodeText(node, null, t),
            ports: pinned === undefined ? null : (ports.get(pinned) ?? null),
            problemCount: key === null ? 0 : (problemsByKey.get(key) ?? 0),
            changed: key !== null && changedKeys.has(key),
          };
        },
        selectedKey,
      ),
    [graph, boxes, draft, referenceByKey, ports, problemsByKey, changedKeys, selectedKey, t],
  );
  const [nodes, setNodes, onNodesChange] = useNodesState<EditFlowNode>(elements.nodes);
  useEffect(() => {
    setNodes(elements.nodes);
  }, [elements.nodes, setNodes]);
  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      void fitView({ padding: 0.15, maxZoom: 1.1, duration: 0 });
    });
    return () => {
      window.cancelAnimationFrame(frame);
    };
  }, [graph.nodes.length, fitView]);

  const mainTop = Math.min(...graph.nodes.filter((node) => node.band === "main").map((node) => boxes.get(node.id)?.y ?? Number.POSITIVE_INFINITY));
  const select = useMemo(() => ({ select: onSelect }), [onSelect]);

  const connect = (connection: Connection) => {
    const part = portOfHandle(connection.sourceHandle, "out");
    const slot = portOfHandle(connection.targetHandle, "in");
    if (part !== null && slot !== null) {
      onBind(connection.target, slot, { from_step: connection.source, part });
    }
  };

  const dragStop = (_event: unknown, moved: EditFlowNode) => {
    // The main step it now stands before, by position along the row.
    const row = nodes.filter((node) => node.data.node.band === "main" && node.id !== moved.id).sort((left, right) => left.position.x - right.position.x);
    const next = row.find((node) => node.position.x > moved.position.x);
    onMove(moved.id, next === undefined ? null : next.id);
  };

  const drop = (event: DragEvent<HTMLDivElement>) => {
    const item = readPaletteDrag(event.dataTransfer);
    if (item === null) {
      return;
    }
    event.preventDefault();
    const position = screenToFlowPosition({ x: event.clientX, y: event.clientY });
    onDropItem(item, Number.isFinite(mainTop) && position.y < mainTop ? "input" : "main");
  };

  return (
    <EditCardContext.Provider value={select}>
      <div
        className="app-card h-[min(70vh,44rem)] overflow-hidden"
        role="region"
        aria-label={t("workflows.edit.graphLabel")}
        onDragOver={(event) => {
          event.preventDefault();
          event.dataTransfer.dropEffect = "copy";
        }}
        onDrop={drop}
      >
        <ReactFlow
          nodes={nodes}
          edges={elements.edges}
          nodeTypes={NODE_TYPES}
          onNodesChange={onNodesChange}
          onNodeDragStop={dragStop}
          onConnect={connect}
          fitView={true}
          minZoom={0.2}
          nodesConnectable={true}
          nodesFocusable={false}
          edgesFocusable={false}
          elementsSelectable={false}
          zoomOnDoubleClick={false}
          className="app-flow"
        >
          <Background gap={24} size={1} />
          <Controls showInteractive={false} />
        </ReactFlow>
      </div>
    </EditCardContext.Provider>
  );
}

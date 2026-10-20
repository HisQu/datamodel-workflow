import { Background, Controls, ReactFlow, ReactFlowProvider, useReactFlow, useStore, type AriaLabelConfig } from "@xyflow/react";
import "@xyflow/react/dist/base.css";
import { useEffect, useMemo, useRef } from "react";
import { useTranslation } from "react-i18next";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import { layoutWorkflowGraph, type NodeBox } from "../model/graphLayout";
import type { WorkflowGraph } from "../model/workflowGraph";
import { flowElements } from "./flowElements";
import { fittedCanvasHeight, graphBounds, GRAPH_VIEWPORT, openingViewport, SHOW_ALL_OPTIONS } from "./graphViewport";
import { nodeText } from "./nodeText";
import { ExpandableNode, StepNode } from "./ProcessNodes";

const NODE_TYPES = { processStep: StepNode, processExpandable: ExpandableNode };

interface WorkflowGraphViewProps {
  graph: WorkflowGraph;
  states: ReadonlyMap<string, StepProgressState>;
  className?: string;
  /** The canvas is as tall as the graph (see `graphViewport`); otherwise `className` sizes it. */
  fitHeight?: boolean;
}

/**
 * The Workflow as a graph (P-14): read-only, with the zoom controls of React Flow. It opens
 * at a readable zoom (`graphViewport`). The nodes' own buttons and links are the keyboard
 * path; the list view says the same in text.
 */
export default function WorkflowGraphView(props: WorkflowGraphViewProps) {
  return (
    <ReactFlowProvider>
      <GraphCanvas {...props} />
    </ReactFlowProvider>
  );
}

function GraphCanvas({ graph, states, className, fitHeight = false }: WorkflowGraphViewProps) {
  const { t } = useTranslation();
  const { setViewport } = useReactFlow();
  const canvasWidth = useStore((store) => store.width);
  const canvasHeight = useStore((store) => store.height);
  const boxes = useMemo(() => layoutWorkflowGraph(graph), [graph]);
  const bounds = useMemo(() => graphBounds(topLevelBoxes(graph, boxes)), [graph, boxes]);
  const { nodes, edges } = useMemo(() => flowElements(graph, boxes, states, (node, state) => nodeText(node, state, t)), [graph, boxes, states, t]);
  const opened = useRef(false);
  const ariaLabelConfig = useMemo<Partial<AriaLabelConfig>>(
    () => ({
      "controls.ariaLabel": t("workflows.graph.controls"),
      "controls.zoomIn.ariaLabel": t("workflows.graph.zoomIn"),
      "controls.zoomOut.ariaLabel": t("workflows.graph.zoomOut"),
      "controls.fitView.ariaLabel": t("workflows.graph.fitView"),
      "controls.interactive.ariaLabel": t("workflows.graph.interactive"),
      "node.a11yDescription.default": t("workflows.graph.nodeHint"),
      "node.a11yDescription.keyboardDisabled": t("workflows.graph.nodeHint"),
      "edge.a11yDescription.default": t("workflows.graph.edgeHint"),
    }),
    [t],
  );

  // Opening or closing a node, or resizing the canvas, changes what fits: open it again,
  // moving there smoothly after the first time.
  useEffect(() => {
    if (bounds === null || canvasWidth === 0 || canvasHeight === 0) {
      return undefined;
    }
    const animate = opened.current && !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const frame = window.requestAnimationFrame(() => {
      opened.current = true;
      void setViewport(openingViewport(bounds, { width: canvasWidth, height: canvasHeight }), { duration: animate ? 200 : 0 });
    });
    return () => {
      window.cancelAnimationFrame(frame);
    };
  }, [bounds, canvasWidth, canvasHeight, setViewport]);

  const style = fitHeight ? { height: fittedCanvasHeight(bounds, canvasWidth), maxHeight: GRAPH_VIEWPORT.maxHeight } : undefined;
  return (
    <div className={className} style={style} role="region" aria-label={t("workflows.graph.label")}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        fitViewOptions={SHOW_ALL_OPTIONS}
        minZoom={0.2}
        nodesDraggable={false}
        nodesConnectable={false}
        nodesFocusable={false}
        edgesFocusable={false}
        elementsSelectable={false}
        zoomOnDoubleClick={false}
        ariaLabelConfig={ariaLabelConfig}
        className="app-flow"
      >
        <Background gap={24} size={1} />
        {/* Top right: in view whenever the canvas is, however tall it is. */}
        <Controls position="top-right" showInteractive={false} />
      </ReactFlow>
    </div>
  );
}

/** The boxes of the nodes outside any frame: together they are the whole graph. */
function topLevelBoxes(graph: WorkflowGraph, boxes: ReadonlyMap<string, NodeBox>): NodeBox[] {
  return graph.nodes.flatMap((node) => {
    const box = node.parentId === null ? boxes.get(node.id) : undefined;
    return box === undefined ? [] : [box];
  });
}

import { Background, Controls, ReactFlow, ReactFlowProvider, useReactFlow, type AriaLabelConfig } from "@xyflow/react";
import "@xyflow/react/dist/base.css";
import { useEffect, useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import { layoutWorkflowGraph } from "../model/graphLayout";
import type { WorkflowGraph } from "../model/workflowGraph";
import { flowElements } from "./flowElements";
import { nodeText } from "./nodeText";
import { ExpandableNode, StepNode } from "./ProcessNodes";

const NODE_TYPES = { processStep: StepNode, processExpandable: ExpandableNode };
const FIT_VIEW_OPTIONS = { padding: 0.12, maxZoom: 1.1 };

interface WorkflowGraphViewProps {
  graph: WorkflowGraph;
  states: ReadonlyMap<string, StepProgressState>;
  className?: string;
}

/**
 * The Workflow as a graph (P-14): read-only, with the zoom controls of React Flow. The
 * nodes' own buttons and links are the keyboard path; the list view says the same in text.
 */
export default function WorkflowGraphView(props: WorkflowGraphViewProps) {
  return (
    <ReactFlowProvider>
      <GraphCanvas {...props} />
    </ReactFlowProvider>
  );
}

function GraphCanvas({ graph, states, className }: WorkflowGraphViewProps) {
  const { t } = useTranslation();
  const { fitView } = useReactFlow();
  const { nodes, edges } = useMemo(
    () => flowElements(graph, layoutWorkflowGraph(graph), states, (node, state) => nodeText(node, state, t)),
    [graph, states, t],
  );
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

  // Opening or closing a node changes the graph's size: show all of it again.
  useEffect(() => {
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const frame = window.requestAnimationFrame(() => {
      void fitView({ ...FIT_VIEW_OPTIONS, duration: reduceMotion ? 0 : 200 });
    });
    return () => {
      window.cancelAnimationFrame(frame);
    };
  }, [graph, fitView]);

  return (
    <div className={className} role="region" aria-label={t("workflows.graph.label")}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        fitView={true}
        fitViewOptions={FIT_VIEW_OPTIONS}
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
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}

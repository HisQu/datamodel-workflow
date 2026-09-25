import React, { useMemo } from "react";
import { Background, Edge, MarkerType, Node, Position, ReactFlow } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useTranslation } from "react-i18next";
import { RecipeSet } from "../../threads/recipes";

const defaultEdgeOptions = {
  type: "straight",
  markerEnd: { type: MarkerType.ArrowClosed, color: "var(--app-accent)" },
  style: { stroke: "var(--app-accent)", strokeWidth: 1.5 },
  labelStyle: { fill: "var(--app-text-muted)", fontSize: 10 },
  labelBgStyle: { fill: "var(--app-surface)" },
  labelBgPadding: [3, 2] as [number, number],
};

interface Props {
  recipe: RecipeSet;
  selectedId: string;
  onSelect: (id: string) => void;
}

export default function WorkflowOverview({ recipe, selectedId, onSelect }: Props) {
  const { t } = useTranslation();
  const { nodes, edges } = useMemo(() => {
    const nodes: Node[] = recipe.stages.map((stage, index) => ({
      id: stage.id,
      position: { x: index * 300, y: 50 },
      sourcePosition: Position.Right,
      targetPosition: Position.Left,
      data: { label: `${index + 1}. ${t(`threads.recipeStageType.${stage.parser}`)} · ${stage.id}` },
      selected: stage.id === selectedId,
      draggable: false,
    }));
    const edges: Edge[] = recipe.stages.flatMap(stage =>
      Object.entries(stage.inputs ?? {}).map(([port, source]) => ({
        id: `${source}-${stage.id}-${port}`, source, target: stage.id, label: t(`threads.recipePort.${port}`),
      })));
    if (recipe.schema_version === 1) recipe.stages.forEach(stage => (stage.depends_on ?? []).forEach(source =>
      edges.push({ id: `${source}-${stage.id}`, source, target: stage.id })));
    return { nodes, edges };
  }, [recipe, selectedId, t]);
  return <div className="threads-workflow-overview" aria-label={t("threads.recipeFlowOverview")}>
    <ReactFlow nodes={nodes} edges={edges} defaultEdgeOptions={defaultEdgeOptions}
      onNodeClick={(_event, node) => onSelect(node.id)}
      nodesDraggable={false} nodesConnectable={false} edgesFocusable={false} fitView fitViewOptions={{ padding: 0.2 }}
      panOnDrag={false} zoomOnScroll={false} zoomOnPinch={false} zoomOnDoubleClick={false}>
      <Background gap={20} size={1} />
    </ReactFlow>
  </div>;
}

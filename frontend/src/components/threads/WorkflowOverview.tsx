import React, { useEffect, useMemo, useRef } from "react";
import { Background, Edge, MarkerType, Node, Position, ReactFlow, ReactFlowInstance } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useTranslation } from "react-i18next";
import { RecipeSet, RecipeStageType } from "../../threads/recipes";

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
  types?: RecipeStageType[];
}

const emptyTypes: RecipeStageType[] = [];

export default function WorkflowOverview({ recipe, selectedId, onSelect, types = emptyTypes }: Props) {
  const { t } = useTranslation();
  const flow = useRef<ReactFlowInstance | null>(null);
  const { nodes, edges } = useMemo(() => {
    const stageIds = new Set(recipe.stages.map(stage => stage.id));
    const external = new Map<string, string>();
    for (const stage of recipe.stages) {
      const ports = types.find(type => type.type === stage.parser)?.inputs ?? [];
      for (const [portName, sourceId] of Object.entries(stage.inputs ?? {})) {
        if (stageIds.has(sourceId)) continue;
        const source = ports.find(port => port.name === portName)?.external_sources?.find(item => item.id === sourceId);
        if (source) external.set(sourceId, source.label);
        else if (sourceId.startsWith("external.") && recipe.external_inputs?.[sourceId.slice(9)])
          external.set(sourceId, t("threads.recipeSavedInputAlias", { alias: sourceId.slice(9) }));
      }
    }
    const offset = external.size ? 300 : 0;
    const nodes: Node[] = [
      ...Array.from(external.entries()).map(([id, label], index) => ({
        id, position: { x: 0, y: index * 90 + 50 }, sourcePosition: Position.Right,
        targetPosition: Position.Left, data: { label }, draggable: false, selectable: false,
      })),
      ...recipe.stages.map((stage, index) => ({
        id: stage.id, position: { x: offset + index * 300, y: 50 },
        sourcePosition: Position.Right, targetPosition: Position.Left,
        data: { label: `${index + 1}. ${t(`threads.recipeStageType.${stage.parser}`)} · ${stage.id}${stage.review_after ? ` · ${t("threads.recipeReviewMarker")}` : ""}` },
        selected: stage.id === selectedId, draggable: false,
      })),
    ];
    const edges: Edge[] = recipe.stages.flatMap(stage =>
      Object.entries(stage.inputs ?? {}).filter(([, source]) => stageIds.has(source) || external.has(source))
        .map(([port, source]) => ({
          id: `${source}-${stage.id}-${port}`, source, target: stage.id, label: t(`threads.recipePort.${port}`),
        })));
    return { nodes, edges };
  }, [recipe, selectedId, t, types]);
  const previousCount = useRef(nodes.length);
  useEffect(() => {
    if (previousCount.current === nodes.length) return;
    previousCount.current = nodes.length;
    const frame = requestAnimationFrame(() => {
      void flow.current?.fitView({ padding: 0.2, duration: 0 });
    });
    return () => cancelAnimationFrame(frame);
  }, [nodes.length]);
  return <div className="threads-workflow-overview" aria-label={t("threads.recipeFlowOverview")}>
    <ReactFlow nodes={nodes} edges={edges} defaultEdgeOptions={defaultEdgeOptions}
      onInit={instance => { flow.current = instance; }}
      onNodesChange={changes => {
        for (const change of changes) if (change.type === "select" && change.selected &&
          change.id !== selectedId && recipe.stages.some(stage => stage.id === change.id)) onSelect(change.id);
      }}
      onNodeClick={(_event, node) => { if (recipe.stages.some(stage => stage.id === node.id)) onSelect(node.id); }}
      nodesDraggable={false} nodesConnectable={false} edgesFocusable={false} fitView fitViewOptions={{ padding: 0.2 }}
      panOnDrag={false} zoomOnScroll={false} zoomOnPinch={false} zoomOnDoubleClick={false}>
      <Background gap={20} size={1} />
    </ReactFlow>
  </div>;
}

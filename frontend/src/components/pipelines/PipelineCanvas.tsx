import React, { useMemo } from "react";
import { Background, Controls, Handle, Position, ReactFlow, type Connection, type NodeProps, type Viewport, type XYPosition } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { canvasGraph, type CanvasNode, type RecipeGraph, type RunNodes, type Schema } from "../../pipeline/graph";

function PipelineNode({ data, selected }: NodeProps<CanvasNode>) {
  const input = "config" in data.definition;
  return <div className={`pipeline-node ${input ? "pipeline-input" : ""} ${selected ? "pipeline-selected" : ""}`} data-status={data.status}>
    {data.ports.map((port, ordinal) => <Handle key={port} type="target" position={Position.Left} id={port}
      style={{ top: `${(ordinal + 1) * 100 / (data.ports.length + 1)}%` }} />)}
    <span className="app-help-text">{input ? "Input" : data.mode === "ai" ? "AI" : data.mode === "human" ? "Person" : "Computed"}</span>
    <strong>{data.label}</strong><span>{data.status.replaceAll("_", " ")}</span>
    {data.actor && <small>{data.actor}</small>}
    <Handle type="source" position={Position.Right} id="output" />
  </div>;
}
const nodeTypes = { pipeline: PipelineNode };

export default function PipelineCanvas({ graph, layout, selectedId, readOnly, onSelect, onMove, onViewport, onConnect }: {
  graph: RecipeGraph | RunNodes; layout: Schema["RecipeLayout"]; selectedId?: string; readOnly: boolean;
  onSelect: (id: string) => void; onMove: (id: string, position: XYPosition) => void;
  onViewport: (viewport: Viewport) => void; onConnect: (connection: Connection) => void;
}) {
  const view = useMemo(() => canvasGraph(graph, layout), [graph, layout]);
  const nodes = useMemo(() => view.nodes.map(node => ({ ...node, selected: node.id === selectedId })), [view.nodes, selectedId]);
  return <div className="pipeline-canvas" aria-label={readOnly ? "Frozen run graph" : "Recipe graph"}>
    <ReactFlow<CanvasNode> nodes={nodes} edges={view.edges} nodeTypes={nodeTypes}
      nodesDraggable={!readOnly} nodesConnectable={!readOnly} edgesReconnectable={false}
      onNodeClick={(_event, node) => onSelect(node.id)}
      onNodesChange={changes => changes.forEach(change => {
        if (change.type === "select" && change.selected) onSelect(change.id);
        if (change.type === "position" && change.position && !readOnly) onMove(change.id, change.position);
      })}
      onNodeDragStop={(_event, node) => { if (!readOnly) onMove(node.id, node.position); }}
      onMoveEnd={(event, viewport) => { if (event && !readOnly) onViewport(viewport); }}
      onConnect={onConnect} defaultViewport={layout.viewport ?? undefined} fitView={!layout.viewport}
      deleteKeyCode={null}>
      <Background /><Controls showInteractive={false} />
    </ReactFlow>
  </div>;
}

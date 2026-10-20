import { Handle, Position, type NodeProps } from "@xyflow/react";
import { classNames } from "../../../ui/styles/classNames";
import { HANDLES, type ProcessFlowNode } from "./flowElements";
import { NodeControls, NodeTitle, OptionalChip, StepNumber, StepStateChip } from "./NodeControls";

/**
 * The two node types of the Workflow graph: a step card, and a node that opens in place
 * (a sub-workflow or an artifact source). Open, the second becomes a frame whose own
 * steps React Flow draws inside it. Inputs have a dashed border, as in P-14's sketch;
 * optional steps (started on request) a dotted one and a chip. A card is one link to what
 * it names; a frame's title is.
 */

function NodeHandles() {
  return (
    <>
      <Handle type="target" id={HANDLES.flowIn} position={Position.Left} isConnectable={false} className="app-flow-handle" />
      <Handle type="target" id={HANDLES.feedIn} position={Position.Top} isConnectable={false} className="app-flow-handle" />
      <Handle type="source" id={HANDLES.flowOut} position={Position.Right} isConnectable={false} className="app-flow-handle" />
      <Handle type="source" id={HANDLES.bottomOut} position={Position.Bottom} isConnectable={false} className="app-flow-handle" />
      <Handle type="target" id={HANDLES.skipIn} position={Position.Bottom} isConnectable={false} className="app-flow-handle" />
    </>
  );
}

function CardBody({ data }: { data: ProcessFlowNode["data"] }) {
  const { node, state, text } = data;
  return (
    <>
      <span className="flex items-start gap-2">
        {text.number === null ? null : <StepNumber number={text.number} />}
        <span className="app-text-muted min-w-0 flex-1 truncate text-xs">{text.kind}</span>
        {text.optional === null ? null : <OptionalChip text={text.optional} />}
        {state === null ? null : <StepStateChip state={state} />}
      </span>
      <NodeTitle node={node} title={text.title} stretched={true} className="line-clamp-2 shrink-0 text-sm leading-snug" />
      {/* One row, so that a long title keeps its two lines on the fixed-height card. */}
      <span className="mt-auto flex min-w-0 items-baseline gap-2">
        {text.detail === null ? null : <span className="app-text-muted min-w-0 flex-1 truncate text-xs" title={text.detail}>{text.detail}</span>}
        <NodeControls node={node} title={text.title} />
      </span>
    </>
  );
}

export function StepNode({ data }: NodeProps<ProcessFlowNode>) {
  return (
    <div
      className={classNames(
        "app-card app-flow-card relative flex h-full flex-col gap-0.5 px-3 py-2",
        data.node.band === "input" ? "app-flow-input" : "",
        data.text.optional === null ? "" : "app-flow-optional",
        data.state === "in_progress" ? "app-flow-running" : "",
      )}
    >
      <NodeHandles />
      <CardBody data={data} />
    </div>
  );
}

export function ExpandableNode({ data }: NodeProps<ProcessFlowNode>) {
  const { node } = data;
  const expanded = node.kind !== "step" && node.expanded;
  if (!expanded) {
    return (
      <div className={classNames("app-card app-flow-card app-flow-collapsed relative flex h-full flex-col gap-0.5 px-3 py-2", node.band === "input" ? "app-flow-input" : "")}>
        <NodeHandles />
        <CardBody data={data} />
      </div>
    );
  }
  return (
    <div className={classNames("app-flow-frame flex h-full flex-col gap-0.5 px-3 py-2", node.band === "input" ? "app-flow-input" : "")}>
      <NodeHandles />
      {/* Kind and state above, so the title has the frame's full width (frameHeader). */}
      <span className="flex items-start gap-2">
        {data.text.number === null ? null : <StepNumber number={data.text.number} />}
        <span className="app-text-muted min-w-0 flex-1 truncate text-xs">{data.text.kind}</span>
        {data.state === null ? null : <StepStateChip state={data.state} />}
      </span>
      <NodeTitle node={node} title={data.text.title} className="line-clamp-2 text-sm leading-snug" />
      {/* An open artifact names the Workflow drawn inside it. */}
      <span className="flex min-w-0 items-baseline gap-2">
        {node.kind === "artifact" && data.text.detail !== null ? (
          <span className="app-text-muted min-w-0 flex-1 truncate text-xs" title={data.text.detail}>{data.text.detail}</span>
        ) : null}
        <NodeControls node={node} title={data.text.title} />
      </span>
    </div>
  );
}

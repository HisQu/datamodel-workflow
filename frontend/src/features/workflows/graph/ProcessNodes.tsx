import type { NodeProps } from "@xyflow/react";
import { lazy, Suspense } from "react";
import { classNames } from "../../../ui/styles/classNames";
import { CARD, THEN_Y } from "../model/cardGeometry";
import type { ProcessFlowNode } from "./flowElements";
import { useGraphActions } from "./graphActions";
import { ArtifactLinksOf, CardChevron, NodeTitle, OptionalChip, StepNumber, StepStateChip } from "./NodeControls";
import { FramePorts, NodePorts, ThenHandles } from "./NodePorts";

// The settings block loads with the first card or frame opened.
const CardDetails = lazy(() => import("./CardDetails"));
const FrameActions = lazy(() => import("./CardDetails").then((module) => ({ default: module.FrameActions })));

/**
 * The two node types of the Workflow graph (P-14): a card, and an open frame. A card shows
 * its number, kind, name and one key fact, with its named ports around it; its chevron
 * opens its settings in place, or opens an input that holds steps into a frame whose own
 * steps React Flow draws inside it. Inputs have a dashed border; optional steps (started
 * on request) a dotted one and a chip. Collapsed, a card is one link to what it names.
 */

function CardHeader({ data }: { data: ProcessFlowNode["data"] }) {
  const { node, state, text, open } = data;
  const { stepLinkInThread } = useGraphActions();
  const threadLink = node.kind === "step" && node.progressKey !== null && stepLinkInThread !== null ? stepLinkInThread(node.progressKey) : null;
  return (
    <span className="flex h-5 items-center gap-1.5">
      {text.number === null ? null : <StepNumber number={text.number} />}
      <span className="app-text-muted min-w-0 flex-1 truncate text-xs" title={text.kind}>{text.kind}</span>
      {text.optional === null ? null : <OptionalChip text={text.optional} />}
      {state === null ? null : <StepStateChip state={state} link={threadLink} title={text.title} />}
      <CardChevron node={node} title={text.title} open={open} />
    </span>
  );
}

export function ProcessCard({ data }: NodeProps<ProcessFlowNode>) {
  const { node, text, geometry, open, details } = data;
  if (geometry === null) {
    return null;
  }
  const factLines = Math.min(geometry.factLines, 2);
  const doesLines = geometry.factLines - factLines;
  return (
    <>
      <div
        className={classNames(
          "app-card app-flow-card h-full w-full",
          node.band === "input" ? "app-flow-input" : "",
          text.optional === null ? "" : "app-flow-optional",
          data.state === "in_progress" ? "app-flow-running" : "",
          open ? "app-flow-open" : "",
        )}
      >
        <div className="app-flow-card-body">
          <CardHeader data={data} />
          <NodeTitle node={node} title={text.title} stretched={!open} className="app-flow-card-title line-clamp-2" />
          {factLines === 0 || text.fact === null ? null : (
            <p className="app-flow-card-fact" style={{ height: factLines * CARD.factLine, WebkitLineClamp: factLines }} title={text.fact}>
              {text.fact}
            </p>
          )}
          {doesLines === 0 || text.does === null ? null : (
            <p className="app-flow-card-fact app-flow-card-does" style={{ height: doesLines * CARD.factLine, WebkitLineClamp: doesLines }} title={text.does}>
              {text.does}
            </p>
          )}
        </div>
        {geometry.portsTop === null ? null : <span className="app-flow-ports-rule" style={{ top: geometry.portsTop }} aria-hidden="true" />}
        {geometry.details === null || details === null ? null : (
          <Suspense fallback={null}>
            <CardDetails node={node} title={text.title} context={details} style={{ top: geometry.details.top, height: geometry.details.height + CARD.actions }} />
          </Suspense>
        )}
      </div>
      <NodePorts node={node} geometry={geometry} />
    </>
  );
}

export function ProcessFrame({ data, width }: NodeProps<ProcessFlowNode>) {
  const { node, text, state, frameAnchors } = data;
  return (
    <>
      <div className={classNames("app-flow-frame flex h-full flex-col gap-0.5 px-3 py-2", node.band === "input" ? "app-flow-input" : "")}>
        {/* Kind and state above, so the title has the frame's full width (frameHeader). */}
        <span className="flex h-5 items-center gap-1.5">
          {text.number === null ? null : <StepNumber number={text.number} />}
          <span className="app-text-muted min-w-0 flex-1 truncate text-xs">{text.kind}</span>
          {node.kind === "artifact" ? <ArtifactLinksOf node={node} title={text.title} /> : null}
          <Suspense fallback={null}>
            <FrameActions node={node} title={text.title} />
          </Suspense>
          {state === null ? null : <StepStateChip state={state} />}
          <CardChevron node={node} title={text.title} open={true} />
        </span>
        <NodeTitle node={node} title={text.title} className="line-clamp-2 text-sm leading-snug" />
        {text.fact === null ? null : (
          <span className="app-text-muted min-w-0 truncate text-xs" title={text.fact}>
            {text.fact}
          </span>
        )}
      </div>
      <ThenHandles width={width ?? 0} y={THEN_Y} />
      {frameAnchors === null ? null : <FramePorts node={node} anchors={frameAnchors} />}
    </>
  );
}

import type { NodeProps } from "@xyflow/react";
import { lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import Chip from "../../../ui/feedback/Chip";
import { classNames } from "../../../ui/styles/classNames";
import { CARD, THEN_Y } from "../model/cardGeometry";
import type { GraphNode } from "../model/workflowGraph";
import type { CardNameAction } from "./cardInteraction";
import type { ProcessFlowNode } from "./flowElements";
import {
  ArtifactLinksOf,
  CardChevron,
  EditButton,
  NodeTitle,
  OptionalChip,
  StepNumber,
  StepStateChip,
} from "./NodeControls";
import { FramePorts, NodePorts, ThenHandles } from "./NodePorts";
import { stepKindOf } from "./stepKind";
import StepKindMark from "./StepKindMark";
import { CardMetaLine, CardTypeLabel } from "../inputCards/CardParts";

// The settings block loads with the first card opened.
const CardDetails = lazy(() => import("./CardDetails"));

/**
 * The two node types of the Workflow graph (P-14), in the read view and the editor alike
 * (component audit G10): a card, and an open frame. A card shows its number, kind, name
 * and one key fact, with its named ports around it; its chevron opens its settings in
 * place, or opens an input that holds steps into a frame whose own steps React Flow draws
 * inside it. Inputs have a dashed border; optional steps (started on request) a dotted one
 * and a chip. Viewing comes first (F51): clicked anywhere, a closed card opens in place; an
 * open card's name links to what it names; Edit, on every card that names an item, opens
 * the edit Thread on it. In the editor its name
 * selects the step for the inspector, and it carries the editor's marks: selected,
 * changed, and how many problems it has.
 */

/** Number, kind, chips, Edit and chevron; when they don't fit the card (`headerLines`), the chips go on a second line. */
function CardHeader({ data, lines }: { data: ProcessFlowNode["data"]; lines: 1 | 2 }) {
  const { t } = useTranslation();
  const { node, run, axes, text, open, interaction } = data;
  const { marks } = interaction;
  const definitionKind = node.kind === "step" && node.step !== null ? node.step.definition.kind : null;
  const kind = (
    <>
      {text.number === null ? null : <StepNumber number={text.number} />}
      {definitionKind === null ? (
        <CardTypeLabel type={text.kind} className="app-flow-card-kind app-text-muted min-w-0 flex-1 truncate text-xs" />
      ) : (
        <StepKindMark
          kind={definitionKind}
          needsPerson={axes?.needsPerson === true}
          className="app-flow-card-kind min-w-0 flex-1"
        />
      )}
    </>
  );
  const chips = (
    <>
      {text.optional === null ? null : <OptionalChip text={text.optional} />}
      {run === null ? null : <StepStateChip state={run.state} link={interaction.stateLink} title={text.title} />}
      {marks?.changed === true ? (
        <Chip size="compact" className="shrink-0">
          {t("workflows.edit.changedChip")}
        </Chip>
      ) : null}
      {marks !== null && marks.problemCount > 0 ? (
        <span className="app-error-text shrink-0 text-[11px] font-semibold">
          {t("workflows.edit.problemChip", { count: marks.problemCount })}
        </span>
      ) : null}
    </>
  );
  const chevron = (
    <>
      {interaction.edit === null ? null : <EditButton item={interaction.edit} title={text.title} />}
      {interaction.canOpen ? (
        <CardChevron node={node} title={text.title} open={open} stretched={!open && interaction.name.kind === "open"} />
      ) : null}
    </>
  );
  if (lines === 2) {
    return (
      <>
        <span className="flex h-5 items-center gap-1.5">
          {kind}
          {chevron}
        </span>
        <span className="flex h-5 items-center gap-1.5">{chips}</span>
      </>
    );
  }
  return (
    <span className="flex h-5 items-center gap-1.5">
      {kind}
      {chips}
      {chevron}
    </span>
  );
}

/** The card's name, as its action says: open, it links to what the card names; it selects the step, or is plain. */
function CardName({
  node,
  title,
  open,
  action,
}: {
  node: GraphNode;
  title: string;
  open: boolean;
  action: CardNameAction;
}) {
  const { t } = useTranslation();
  switch (action.kind) {
    case "open":
      // Closed, the whole card opens it in place (its chevron, stretched); open, its name leads on.
      return open ? (
        <NodeTitle node={node} title={title} className="app-flow-card-title line-clamp-2" />
      ) : (
        <span className="app-title app-flow-card-title line-clamp-2 block font-semibold" title={title}>
          {title}
        </span>
      );
    case "label":
      return (
        <span className="app-title app-flow-card-title line-clamp-2 block font-semibold" title={title}>
          {title}
        </span>
      );
    case "select":
      return (
        <button
          type="button"
          className="app-title app-flow-card-title nodrag line-clamp-2 block w-full text-left font-semibold underline-offset-2 hover:underline"
          title={title}
          aria-pressed={action.selected}
          aria-label={t("workflows.edit.selectNamed", { name: title })}
          onClick={action.select}
        >
          {title}
        </button>
      );
  }
}

export function ProcessCard({ data }: NodeProps<ProcessFlowNode>) {
  const { node, text, geometry, open, details } = data;
  if (geometry === null) {
    return null;
  }
  const factLines = geometry.factShown;
  const stepKind = stepKindOf(node);
  const doesLines = geometry.factLines - factLines;
  return (
    <>
      <div
        className={classNames(
          "app-card app-flow-card h-full w-full",
          node.band === "input" ? "app-flow-input" : "",
          stepKind === null ? "" : `app-flow-step-${stepKind}`,
          text.optional === null ? "" : "app-flow-optional",
          data.run?.state === "running" ? "app-flow-running" : "",
          open ? "app-flow-open" : "",
          data.interaction.marks?.selected === true ? "app-flow-selected" : "",
          data.interaction.marks !== null && data.interaction.marks.problemCount > 0 ? "app-flow-problem" : "",
        )}
      >
        <div className="app-flow-card-body">
          <CardHeader data={data} lines={geometry.headerLines} />
          <CardName node={node} title={text.title} open={open} action={data.interaction.name} />
          {factLines === 0 || text.fact === null ? null : (
            <CardMetaLine
              text={text.fact}
              className="app-flow-card-fact"
              style={{ height: factLines * CARD.factLine, WebkitLineClamp: factLines }}
            />
          )}
          {doesLines === 0 || text.does === null ? null : (
            <p
              className="app-flow-card-fact app-flow-card-does"
              style={{ height: doesLines * CARD.factLine, WebkitLineClamp: doesLines }}
              title={text.does}
            >
              {text.does}
            </p>
          )}
        </div>
        {geometry.portsTop === null ? null : (
          <span className="app-flow-ports-rule" style={{ top: geometry.portsTop }} aria-hidden="true" />
        )}
        {geometry.details === null || details === null ? null : (
          <Suspense fallback={null}>
            <CardDetails
              node={node}
              title={text.title}
              context={details}
              style={{ top: geometry.details.top, height: geometry.details.height }}
            />
          </Suspense>
        )}
      </div>
      <NodePorts node={node} geometry={geometry} connectable={data.interaction.connectable} />
    </>
  );
}

export function ProcessFrame({ data, width }: NodeProps<ProcessFlowNode>) {
  const { node, text, run, frameAnchors } = data;
  return (
    <>
      <div
        className={classNames(
          "app-flow-frame flex h-full flex-col gap-0.5 px-3 py-2",
          node.band === "input" ? "app-flow-input" : "",
        )}
      >
        {/* Kind and state above, so the title has the frame's full width (frameHeader). */}
        <span className="flex h-5 items-center gap-1.5">
          {text.number === null ? null : <StepNumber number={text.number} />}
          <CardTypeLabel type={text.kind} className="app-text-muted min-w-0 flex-1 truncate text-xs" />
          {node.kind === "artifact" ? <ArtifactLinksOf node={node} title={text.title} /> : null}
          {data.interaction.edit === null ? null : <EditButton item={data.interaction.edit} title={text.title} />}
          {run === null ? null : <StepStateChip state={run.state} />}
          <CardChevron node={node} title={text.title} open={true} />
        </span>
        <NodeTitle node={node} title={text.title} className="line-clamp-2 text-sm leading-snug" />
        {text.fact === null ? null : (
          <CardMetaLine text={text.fact} className="app-text-muted min-w-0 truncate text-xs" />
        )}
      </div>
      <ThenHandles width={width ?? 0} y={THEN_Y} />
      {frameAnchors === null ? null : <FramePorts node={node} anchors={frameAnchors} />}
    </>
  );
}

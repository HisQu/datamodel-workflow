import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import { appPaths } from "../../../app/appPaths";
import { classNames } from "../../../ui/styles/classNames";
import { STEP_PROGRESS_CHIP } from "../../threads/status/stepProgressChip";
import type { GraphNode } from "../model/workflowGraph";
import { useGraphActions } from "./graphActions";

/**
 * A node's own controls, the same in the graph and in the list: open or close it in
 * place, and the links to what it names. Each control names the node it acts on, because
 * a screen reader reaches it without the node's card around it.
 */
export function NodeControls({ node, title }: { node: GraphNode; title: string }) {
  const { t } = useTranslation();
  const { toggle, stepLinkInThread } = useGraphActions();
  const linkClass = "app-link text-[11px] underline";
  const threadLink = node.kind === "step" && node.progressKey !== null && stepLinkInThread !== null ? stepLinkInThread(node.progressKey) : null;
  return (
    <span className="nodrag nopan flex flex-wrap items-center gap-x-2 gap-y-0.5">
      {node.kind !== "step" && node.expandable ? (
        <button
          type="button"
          className="app-link text-[11px] font-semibold"
          aria-expanded={node.expanded}
          aria-label={t(node.expanded ? "workflows.node.collapseNamed" : "workflows.node.expandNamed", { name: title })}
          onClick={() => {
            toggle(node.id);
          }}
        >
          {t(node.expanded ? "workflows.node.collapse" : "workflows.node.expand")}
        </button>
      ) : null}
      {node.kind === "step" ? (
        <Link to={appPaths.item(node.reference)} className={linkClass} aria-label={t("workflows.node.openStepNamed", { name: title })}>
          {t("workflows.node.openStep")}
        </Link>
      ) : null}
      {threadLink === null ? null : (
        <Link to={threadLink} className={linkClass} aria-label={t("workflows.node.showInThreadNamed", { name: title })}>
          {t("workflows.node.showInThread")}
        </Link>
      )}
      {node.kind === "sub_workflow" && node.workflow !== null ? (
        <Link to={appPaths.workflow(node.reference)} className={linkClass} aria-label={t("workflows.node.openWorkflowNamed", { name: title })}>
          {t("workflows.node.openWorkflow")}
        </Link>
      ) : null}
      {node.kind === "artifact" ? <ArtifactLinks node={node} title={title} className={linkClass} /> : null}
    </span>
  );
}

function ArtifactLinks({ node, title, className }: { node: Extract<GraphNode, { kind: "artifact" }>; title: string; className: string }) {
  const { t } = useTranslation();
  const madeBy = node.artifact.madeBy;
  return (
    <>
      <Link to={appPaths.item(node.artifact.reference)} className={className} aria-label={t("workflows.node.openArtifactNamed", { name: title })}>
        {t("workflows.node.openArtifact")}
      </Link>
      {madeBy === null ? null : (
        <Link to={appPaths.workflow(madeBy.workflow)} className={className} aria-label={t("workflows.node.openProducerNamed", { name: title })}>
          {t("workflows.node.openProducer")}
        </Link>
      )}
      {madeBy === null || madeBy.thread === null ? null : (
        <Link to={appPaths.thread(madeBy.thread)} className={className} aria-label={t("workflows.node.openProducerThreadNamed", { name: title })}>
          {t("workflows.node.openProducerThread")}
        </Link>
      )}
    </>
  );
}

/** A step's progress in a Thread, as a labelled chip. */
export function StepStateChip({ state }: { state: StepProgressState }) {
  const { t } = useTranslation();
  return <span className={classNames("app-chip shrink-0 px-1.5 py-0 text-[10px]", STEP_PROGRESS_CHIP[state])}>{t(`threads.workflow.states.${state}`)}</span>;
}

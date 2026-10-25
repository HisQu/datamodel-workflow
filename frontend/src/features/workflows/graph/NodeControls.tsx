import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import { classNames } from "../../../ui/styles/classNames";
import { STEP_PROGRESS_CHIP } from "../../threads/status/stepProgressChip";
import type { GraphNode } from "../model/workflowGraph";
import { useGraphActions } from "./graphActions";
import { nodeAddress } from "./nodeAddress";

/**
 * A node's title, as the link to what it names. `stretched` makes the whole card the link:
 * the link's box covers the card, and the card's other controls sit above it.
 */
export function NodeTitle({ node, title, stretched = false, className }: { node: GraphNode; title: string; stretched?: boolean; className?: string }) {
  const address = nodeAddress(node);
  const titleClass = classNames("app-title font-semibold", className);
  if (address === null) {
    return <span className={titleClass} title={title}>{title}</span>;
  }
  return (
    <Link
      to={address}
      title={title}
      className={classNames(
        titleClass,
        "underline-offset-2 hover:underline",
        stretched ? "after:absolute after:inset-0 after:rounded-[inherit] focus-visible:outline-none focus-visible:after:[outline:2px_solid_var(--app-focus-ring)]" : "",
      )}
    >
      {title}
    </Link>
  );
}

/**
 * A node's other controls, the same in the graph and in the list: open or close it in
 * place, and the links to where it is used or was made. Each control names the node it
 * acts on, because a screen reader reaches it without the node's card around it. They sit
 * above a stretched title link.
 */
export function NodeControls({ node, title }: { node: GraphNode; title: string }) {
  const { t } = useTranslation();
  const { toggle, stepLinkInThread } = useGraphActions();
  const linkClass = "app-link text-xs underline";
  const threadLink = node.kind === "step" && node.progressKey !== null && stepLinkInThread !== null ? stepLinkInThread(node.progressKey) : null;
  const hasControls = (node.kind !== "step" && node.expandable) || threadLink !== null || (node.kind === "artifact" && producerOf(node) !== null);
  if (!hasControls) {
    return null;
  }
  return (
    <span className="nodrag nopan relative z-10 flex shrink-0 flex-wrap items-center gap-x-2 gap-y-0.5">
      {node.kind !== "step" && node.expandable ? (
        <button
          type="button"
          className="app-link text-xs font-semibold"
          aria-expanded={node.expanded}
          aria-label={t(node.expanded ? "workflows.node.collapseNamed" : "workflows.node.expandNamed", { name: title })}
          onClick={() => {
            toggle(node.id);
          }}
        >
          {t(node.expanded ? "workflows.node.collapse" : "workflows.node.expand")}
        </button>
      ) : null}
      {threadLink === null ? null : (
        <Link to={threadLink} className={linkClass} aria-label={t("workflows.node.showInThreadNamed", { name: title })}>
          {t("workflows.node.showInThread")}
        </Link>
      )}
      {node.kind === "artifact" ? <ArtifactLinks node={node} title={title} className={linkClass} /> : null}
    </span>
  );
}

function ArtifactLinks({ node, title, className }: { node: Extract<GraphNode, { kind: "artifact" }>; title: string; className: string }) {
  const { t } = useTranslation();
  const producer = producerOf(node);
  const thread = node.artifact.madeBy?.thread ?? null;
  return (
    <>
      {producer === null ? null : (
        <Link to={appPaths.workflow(producer)} className={className} aria-label={t("workflows.node.openProducerNamed", { name: title })}>
          {t("workflows.node.openProducer")}
        </Link>
      )}
      {thread === null ? null : (
        <Link to={appPaths.thread(thread)} className={className} aria-label={t("workflows.node.openProducerThreadNamed", { name: title })}>
          {t("workflows.node.openProducerThread")}
        </Link>
      )}
    </>
  );
}

/** The Workflow that made the artifact, or that builds it; `null` if none is known. */
function producerOf(node: Extract<GraphNode, { kind: "artifact" }>): string | null {
  return node.producer?.reference ?? node.artifact.madeBy?.workflow ?? null;
}

/** A step's number in its Workflow, the same in the graph, the list and a Thread. */
export function StepNumber({ number }: { number: string }) {
  return <span className="app-flow-number shrink-0 font-mono text-xs font-semibold">{number}</span>;
}

/** Marks a step that runs only when someone starts it. */
export function OptionalChip({ text }: { text: string }) {
  return <span className="app-chip app-flow-optional-chip shrink-0 px-1.5 py-0 text-[11px]">{text}</span>;
}

/** A step's progress in a Thread, as a labelled chip. */
export function StepStateChip({ state }: { state: StepProgressState }) {
  const { t } = useTranslation();
  return <span className={classNames("app-chip shrink-0 px-1.5 py-0 text-[11px]", STEP_PROGRESS_CHIP[state])}>{t(`threads.workflow.states.${state}`)}</span>;
}

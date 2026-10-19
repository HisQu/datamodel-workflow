import { Fragment, useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import { classNames } from "../../../ui/styles/classNames";
import ItemReferenceName from "../../items/ItemReferenceName";
import { workflowGraphDiff, type DiffStatus, type GraphDiffNode } from "../../workflows/model/workflowChanges";

const NODE_CLASS: Readonly<Record<DiffStatus, string>> = {
  added: "app-diff-existing",
  removed: "app-diff-new line-through",
  changed: "app-diff-changed",
  same: "app-surface-muted",
};
const SIGN: Readonly<Record<DiffStatus, string>> = { added: "+ ", removed: "− ", changed: "~ ", same: "" };

/**
 * A Workflow change as a small graph (AU-8): the inputs above, the pipeline in order with
 * arrows, each step marked added (green), removed (red, struck through) or changed
 * (outlined); then the bindings that were added or removed. Written as lists, so a screen
 * reader reads the same.
 */
export default function WorkflowGraphDiff({ before, after }: { before: WorkflowContent; after: WorkflowContent }) {
  const { t } = useTranslation();
  const diff = useMemo(() => workflowGraphDiff(before, after), [before, after]);
  const inputs = diff.nodes.filter((node) => node.role === "input");
  const main = diff.nodes.filter((node) => node.role === "main");
  const changedEdges = diff.edges.filter((edge) => edge.status !== "same");
  return (
    <div className="space-y-2 text-xs">
      {inputs.length === 0 ? null : (
        <div className="flex flex-wrap items-center gap-2">
          <span className="app-label">{t("reviews.graphDiff.inputs")}</span>
          <ul className="flex flex-wrap gap-2">
            {inputs.map((node) => <DiffNode key={node.key} node={node} />)}
          </ul>
        </div>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <span className="app-label">{t("reviews.graphDiff.pipeline")}</span>
        <ol className="flex flex-wrap items-center gap-1">
          {main.map((node, index) => (
            <Fragment key={node.key}>
              {index === 0 ? null : <li aria-hidden={true} className="app-text-muted">→</li>}
              <DiffNode node={node} />
            </Fragment>
          ))}
        </ol>
      </div>
      {changedEdges.length === 0 ? null : (
        <ul className="space-y-0.5" aria-label={t("reviews.graphDiff.bindings")}>
          {changedEdges.map((edge) => (
            <li key={`${edge.status} ${edge.key}.${edge.slot} ${edge.from.from_step}.${edge.from.part}`} className={classNames("rounded px-2 py-0.5 font-mono", NODE_CLASS[edge.status])}>
              {SIGN[edge.status]}
              {t("reviews.graphDiff.binding", { target: `${edge.key}.${edge.slot}`, source: `${edge.from.from_step}.${edge.from.part}` })}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function DiffNode({ node }: { node: GraphDiffNode }) {
  const { t } = useTranslation();
  return (
    <li className={classNames("rounded border px-2 py-1", NODE_CLASS[node.status], node.status === "changed" ? "border-current" : "border-transparent")}>
      <span className="sr-only">{t(`reviews.graphDiff.status.${node.status}`)} </span>
      <span aria-hidden={true}>{SIGN[node.status]}</span>
      <ItemReferenceName reference={node.reference} link={false} />
      {node.subWorkflow ? <span className="app-text-muted"> · {t("reviews.graphDiff.subWorkflow")}</span> : null}
    </li>
  );
}

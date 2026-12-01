import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { itemIdOf } from "../../../api/content/processDefinitions";
import { listWorkflows } from "../../../api/content/workflowsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { ItemHomeMark, ItemReferenceName, itemHomeOf } from "../../items";
import { labelOf, useVersionLabels } from "../../versions";

interface WorkflowHomeProps {
  projectId: string;
  /** The Workflow version shown: `<item id>@<version>`. */
  reference: string;
  /** The Workflow versions it was derived from (P-16). */
  derivedFrom: readonly string[];
}

/**
 * Where the Workflow shown lives (Johannes, 1 Dec 08:41: "I can't grasp from this view which projet this schema
 * belongs to"; F63): its home with the project's name, as the project's listing says it, the version shown, and
 * what it was derived from, linked. Each part shows once known; the reference stays in the copy button.
 */
export default function WorkflowHome({ projectId, reference, derivedFrom }: WorkflowHomeProps) {
  const { t } = useTranslation();
  // The home is the item's, so any listed version of it says it.
  const load = useCallback((signal: AbortSignal) => listWorkflows(projectId, null, signal), [projectId]);
  const listing = useLoad(load).state;
  const listed = listing.status === "loaded" ? listing.value.workflows.find((workflow) => itemIdOf(workflow.reference) === itemIdOf(reference)) : undefined;
  const label = labelOf(useVersionLabels(projectId, { itemVersions: [reference], collectionVersions: [] }), reference);
  if (listed === undefined && label === null && derivedFrom.length === 0) return null;
  return (
    <p className="app-text-muted flex flex-wrap items-center gap-1 text-xs" data-workflow-home="">
      {listed === undefined ? null : <ItemHomeMark home={itemHomeOf(listed)} projectId={projectId} />}
      {label === null ? null : <span>{t("authoring.item.version", { version: label.version })}</span>}
      {derivedFrom.map((source) => (
        <span key={source} className="flex items-center gap-1">
          {t("authoring.item.derivedFrom")}
          <ItemReferenceName reference={source} />
        </span>
      ))}
    </p>
  );
}

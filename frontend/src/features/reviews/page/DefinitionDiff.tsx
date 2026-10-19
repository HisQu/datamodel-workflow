import { useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { decodeWorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import { getItemVersion, type ItemVersion } from "../../../api/content/itemsApi";
import type { ItemChange } from "../../../api/content/reviewDecoders";
import type { JsonObject } from "../../../api/http/jsonDecoding";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import FieldChangeList from "../diff/FieldChangeList";
import { fieldDiff } from "../diff/fieldDiff";
import WorkflowGraphDiff from "./WorkflowGraphDiff";

/**
 * A process definition's changes as `path: old → new`, pinned references by name and short
 * version; a Workflow also as a small graph diff above it.
 */
export default function DefinitionDiff({ item }: { item: ItemChange }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => Promise.all([readVersion(item.oldReference, signal), readVersion(item.newReference, signal)]), [item.oldReference, item.newReference]);
  const { state, reload } = useLoad(load);
  const versions = state.status === "loaded" ? state.value : null;
  const before = versions?.[0]?.definition ?? null;
  const after = versions?.[1]?.definition ?? null;
  const changes = useMemo(() => fieldDiff(before ?? undefined, after ?? undefined), [before, after]);
  const workflows = useMemo(() => (item.kind === "workflow" ? workflowPair(before, after) : null), [item.kind, before, after]);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("reviews.item.loadingDefinition")} />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} compact={true} />;
  }
  return (
    <div className="space-y-2">
      {workflows === null ? null : (
        <div>
          <h4 className="app-subsection-title text-sm">{t("reviews.item.graphDiff")}</h4>
          <WorkflowGraphDiff before={workflows.before} after={workflows.after} />
        </div>
      )}
      <div>
        <h4 className="app-subsection-title text-sm">{t("reviews.item.fieldDiff")}</h4>
        {/* An added or removed item is shown whole, as one change, by the item link instead. */}
        {before === null || after === null ? <p className="app-text-muted text-xs">{t(before === null ? "reviews.item.wholeAdded" : "reviews.item.wholeRemoved")}</p> : <FieldChangeList changes={changes} />}
      </div>
    </div>
  );
}

function readVersion(reference: string | null, signal: AbortSignal): Promise<ItemVersion | null> {
  return reference === null ? Promise.resolve(null) : getItemVersion(reference, signal);
}

/** Both versions as Workflows; an added Workflow diffs against an empty one. */
function workflowPair(before: JsonObject | null, after: JsonObject | null) {
  if (after === null) {
    return null;
  }
  const next = decodeWorkflowContent(after);
  return { before: before === null ? { ...next, steps: [], exports: {} } : decodeWorkflowContent(before), after: next };
}

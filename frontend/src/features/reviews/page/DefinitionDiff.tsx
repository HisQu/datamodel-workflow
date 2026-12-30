import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { decodeWorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { ItemChange } from "../../../api/content/reviewDecoders";
import { comparedVersions } from "../diff/comparedVersions";
import type { JsonObject } from "../../../api/http/jsonDecoding";
import { useItemVersionPair } from "../../items/changes/useItemVersionPair";
import FieldChangeList from "../../items/changes/FieldChangeList";
import { fieldDiff } from "../../../shared/diff/fieldDiff";
import { defaultFieldChanges } from "../../workflows";
import WorkflowGraphDiff from "./WorkflowGraphDiff";
import LoadStatus from "../../../ui/feedback/LoadStatus";

/**
 * A process definition's changes as `path: old → new`, pinned references by name and short
 * version; a Workflow also as a small graph diff above it and its changed defaults whole; `defaultsOnly`: these alone.
 */
export default function DefinitionDiff({ item, defaultsOnly = false }: { item: ItemChange; defaultsOnly?: boolean }) {
  const { t, i18n } = useTranslation();
  const { state, reload } = useItemVersionPair(comparedVersions(item));
  const versions = state.status === "loaded" ? state.value : null;
  const before = versions?.before?.definition ?? null;
  const after = versions?.after?.definition ?? null;
  // A library copy records its source: that is what makes it a copy, not part of the change (D7).
  const copy = item.librarySource !== null;
  const changes = useMemo(
    () =>
      fieldDiff(before ?? undefined, after ?? undefined).filter(
        ({ path }) => !(copy && LINEAGE.test(path)) && !(item.kind === "workflow" && DEFAULT.test(path)),
      ),
    [before, after, copy, item.kind],
  );
  const workflows = useMemo(
    () => (item.kind === "workflow" ? workflowPair(before, after) : null),
    [item.kind, before, after],
  );
  const defaults =
    workflows === null ? [] : defaultFieldChanges(workflows.before, workflows.after, i18n.resolvedLanguage);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("reviews.item.loadingDefinition")} onRetry={reload} compact />;
  const defaultsBlock =
    defaults.length === 0 ? null : (
      <div>
        <h4 className="app-subsection-title text-sm">{t("reviews.item.defaults")}</h4>
        <FieldChangeList changes={defaults} named />
      </div>
    );
  if (defaultsOnly) return defaultsBlock;
  return (
    <div className="space-y-2">
      {workflows === null ? null : (
        <div>
          <h4 className="app-subsection-title text-sm">{t("reviews.item.graphDiff")}</h4>
          <WorkflowGraphDiff before={workflows.before} after={workflows.after} />
        </div>
      )}
      {defaultsBlock}
      {before !== null && after !== null && changes.length === 0 && defaults.length > 0 ? null : (
        <div>
          <h4 className="app-subsection-title text-sm">{t("reviews.item.fieldDiff")}</h4>
          {/* An added or removed item is shown whole, as one change, by the item link instead. */}
          {before === null || after === null ? (
            <p className="app-text-muted text-xs">
              {t(before === null ? "reviews.item.wholeAdded" : "reviews.item.wholeRemoved")}
            </p>
          ) : (
            <FieldChangeList changes={changes} />
          )}
        </div>
      )}
    </div>
  );
}

const LINEAGE = /(^|\.)derived_from(\[|$)/;
/** A Workflow input's default, which its own block shows. */
const DEFAULT = /^declared_inputs\[\d+\]\.default(\.|\[|$)/;

/** Both versions as Workflows; an added Workflow diffs against an empty one. */
function workflowPair(before: JsonObject | null, after: JsonObject | null) {
  if (after === null) {
    return null;
  }
  const next = decodeWorkflowContent(after);
  return {
    before:
      before === null ? { ...next, steps: [], exports: {}, declared_inputs: null } : decodeWorkflowContent(before),
    after: next,
  };
}

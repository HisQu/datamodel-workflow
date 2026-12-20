import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import { getReview } from "../../../api/content/reviewsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { WorkspaceLink } from "../../../shell/workspace";
import { appPaths } from "../../../shared/routing/appPaths";
import EmptyState from "../../../ui/feedback/EmptyState";
import Section from "../../../ui/forms/Section";
import { labelOf, reasonsText, useContentVersionName, useVersionLabels } from "../../versions";
import ConflictRowView from "../conflicts/ConflictRowView";
import { conflictRows } from "../conflicts/conflictRows";
import { useReviewTermNames } from "../conflicts/conflictTermNames";

const NO_ITEMS: ReadonlySet<string> = new Set();

interface MergedModule {
  readonly module: string;
  readonly name: string;
  /** The version before the merge; `null` for a new module or a pin alone. */
  readonly before: string | null;
  readonly version: string | null;
  readonly release: string | null;
}

/** The modules the merge changed: those whose file it changed, and those whose pin alone moved (an import of an unchanged
 * file still follows another commit), each once. */
function changedModules(review: Review): readonly MergedModule[] {
  const imported = new Map(review.moduleUpdates.map((update) => [update.module, update]));
  const edited = review.items.flatMap((item): MergedModule[] =>
    item.kind === "ontology_module" && item.newReference !== null
      ? [
          {
            module: item.itemId,
            name: item.name,
            before: item.oldReference,
            version: item.newReference,
            release: imported.get(item.itemId)?.newRelease ?? null,
          },
        ]
      : [],
  );
  const edits = new Set(edited.map((module) => module.module));
  const pinned = review.moduleUpdates
    .filter((update) => !edits.has(update.module))
    .map((update) => ({
      module: update.module,
      name: update.name,
      before: null,
      version: update.itemVersion,
      release: update.newRelease,
    }));
  return [...edited, ...pinned];
}

/**
 * What a merged change made, where its Run shows it (3 Dec, IM-DATA-MODEL; Johannes, 11:21: "why does my version not
 * update", "And where to update dependant artefacts"): the content version the merge made and each changed module's new
 * version label, with the release its upstream file names; that new Runs read it; and what was made from what changed,
 * from the merged change's conflict check: the accepted results and built artifacts to check or make again.
 */
/** A merged change set's `MergedVersion`, where its Run's merge line says it was merged: where the Run ends, so a reader
 * sees the version without opening the review step. Nothing while it isn't merged. */
export function MergedChangeSet({ changeSetId }: { changeSetId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => getReview(changeSetId, signal), [changeSetId]);
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  const merge = state.value.changeSet.state === "merged" ? state.value.changeSet.merge : null;
  return merge === null ? null : <MergedVersion review={state.value} mergeCommit={merge.mergeCommit} />;
}

export default function MergedVersion({ review, mergeCommit }: { review: Review; mergeCommit: string }) {
  const { t, i18n } = useTranslation();
  const projectId = review.changeSet.projectId;
  const content = useContentVersionName(projectId, mergeCommit);
  const modules = changedModules(review);
  const labels = useVersionLabels(projectId, {
    itemVersions: modules.flatMap((module) =>
      [module.before, module.version].filter((reference) => reference !== null),
    ),
    collectionVersions: [],
  });
  const termNames = useReviewTermNames(review);
  const check = review.conflictCheck;
  const redo =
    check === null
      ? []
      : conflictRows(
          check.findings.filter((finding) => finding.kind === "derived_source_changed"),
          check.dependents,
        );
  return (
    <Section
      title={t("reviews.merged.version", { version: content.name })}
      actions={
        <WorkspaceLink route={appPaths.ontologyVersionOverview(mergeCommit)} className="app-link text-sm underline">
          {t("reviews.merged.open")}
        </WorkspaceLink>
      }
      className="text-sm"
    >
      {modules.length === 0 ? null : (
        <ul className="space-y-0.5">
          {modules.map((module) => {
            // The step the merge took and why, apart from the name, which may hold a release of its own (14 Dec: "DMW
            // process ontology 2.0.0 is now 3.1.1" read as a jump from 2.0.0).
            const after = labelOf(labels, module.version);
            const before = labelOf(labels, module.before)?.version;
            const version = after?.version ?? t("versions.unlabelled");
            const why =
              after === null || after.reasons.length === 0
                ? null
                : reasonsText(t, after.reasons, i18n.resolvedLanguage);
            return (
              <li key={module.module} className="[overflow-wrap:anywhere]">
                <span className="font-medium">{module.name}</span>
                {": "}
                {before === undefined
                  ? t("reviews.merged.moduleVersion", { version })
                  : t("reviews.merged.moduleStep", { before, after: version })}
                {why === null ? null : ` · ${why}`}
                {module.release === null ? null : (
                  <span className="app-text-muted">
                    {" "}
                    · {t("ontologyViewer.overview.release", { release: module.release })}
                  </span>
                )}
              </li>
            );
          })}
        </ul>
      )}
      <p>{t("reviews.merged.newRuns")}</p>
      {check === null ? null : redo.length === 0 ? (
        <EmptyState>{t("reviews.merged.nothingToRedo")}</EmptyState>
      ) : (
        <div className="space-y-1">
          <p>{t("reviews.merged.redo")}</p>
          <ul className="space-y-1">
            {redo.map((row, index) => (
              <ConflictRowView
                key={
                  row.kind === "item_relies_on"
                    ? row.item.itemId
                    : row.kind === "dependent_relies_on"
                      ? row.identifier
                      : `single-${String(index)}`
                }
                row={row}
                labels={termNames}
                changedItemIds={NO_ITEMS}
                onFocusItem={() => undefined}
              />
            ))}
          </ul>
        </div>
      )}
    </Section>
  );
}

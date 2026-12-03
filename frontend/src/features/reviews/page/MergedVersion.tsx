import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import { WorkspaceLink } from "../../../shell/workspace";
import { appPaths } from "../../../shared/routing/appPaths";
import EmptyState from "../../../ui/feedback/EmptyState";
import Section from "../../../ui/forms/Section";
import { labelOf, useContentVersionName, useVersionLabels } from "../../versions";
import ConflictRowView from "../conflicts/ConflictRowView";
import { conflictRows } from "../conflicts/conflictRows";
import { useReviewTermNames } from "../conflicts/conflictTermNames";

const NO_ITEMS: ReadonlySet<string> = new Set();

/**
 * What a merged change made, where its Run shows it (3 Dec, IM-DATA-MODEL; Johannes, 11:21: "why does my version not
 * update", "And where to update dependant artefacts"): the content version the merge made and each changed module's new
 * version label, with the release its upstream file names; that new Runs read it; and what was made from what changed,
 * from the merged change's conflict check: the accepted results and built artifacts to check or make again.
 */
export default function MergedVersion({ review, mergeCommit }: { review: Review; mergeCommit: string }) {
  const { t } = useTranslation();
  const projectId = review.changeSet.projectId;
  const content = useContentVersionName(projectId, mergeCommit);
  const modules = review.items.filter((item) => item.kind === "ontology_module" && item.newReference !== null);
  const labels = useVersionLabels(projectId, { itemVersions: modules.flatMap((item) => (item.newReference === null ? [] : [item.newReference])), collectionVersions: [] });
  const releases = new Map(review.moduleUpdates.map((update) => [update.module, update.newRelease]));
  const termNames = useReviewTermNames(review);
  const check = review.conflictCheck;
  const redo = check === null ? [] : conflictRows(check.findings.filter((finding) => finding.kind === "derived_source_changed"), check.dependents);
  return (
    <Section
      title={t("reviews.merged.version", { version: content.name })}
      actions={<WorkspaceLink route={appPaths.ontologyVersionOverview(mergeCommit)} className="app-link text-sm underline">{t("reviews.merged.open")}</WorkspaceLink>}
      className="text-sm"
    >
      {modules.length === 0 ? null : (
        <ul className="space-y-0.5">
          {modules.map((item) => {
            const version = item.newReference === null ? undefined : labelOf(labels, item.newReference)?.version;
            const release = releases.get(item.itemId) ?? null;
            return (
              <li key={item.itemId} className="[overflow-wrap:anywhere]">
                {t("reviews.merged.module", { name: item.name, version: version ?? t("versions.unlabelled") })}
                {release === null ? null : <span className="app-text-muted"> · {t("ontologyViewer.overview.release", { release })}</span>}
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
                key={row.kind === "item_relies_on" ? row.item.itemId : row.kind === "dependent_relies_on" ? row.identifier : `single-${String(index)}`}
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

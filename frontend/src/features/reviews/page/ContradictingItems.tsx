import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import { decideOnReview } from "../../../api/content/reviewsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { appPaths } from "../../../shared/routing/appPaths";
import { useSubmission } from "../../../shared/state/useSubmission";
import { WorkspaceLink } from "../../../shell/workspace";
import AppButton from "../../../ui/buttons/AppButton";
import Chip from "../../../ui/feedback/Chip";
import { useHerePath, useShippedWorkflow, useThreadPreparation } from "../../threads";
import { itemKindText } from "../../workflows";
import { allows } from "../state/decisionRules";
import { retiringImport } from "./retiringImport";

/**
 * R-3: what an inconsistency blocking the merge comes from: the items this change leaves as they are that state the
 * individuals in contradiction, each with its count, as module B maps them (`merge_blocks.contradicting_items`). On an
 * upstream import's review, the way out (Johannes, 16 Dec 18:50: "He would want to archive all that conflicts or just
 * "start from scratch" at a new version"): the import prepared again with those items to retire, through the import's own
 * input (`retire`), where files to pin in their place go too; this change set, which can never merge as it is, is
 * scrapped with that reason first, where the person may scrap it.
 */
export default function ContradictingItems({ review, onChanged }: { review: Review; onChanged: () => void }) {
  const { t } = useTranslation();
  const items = review.mergeBlocks.contradictingItems;
  if (items.length === 0) return null;
  return (
    <div className="space-y-1">
      <p>{t("reviews.mergeBlocks.contradicting")}</p>
      <ul className="list-disc pl-5">
        {items.map((entry) => (
          <li key={entry.item.itemId} className="[overflow-wrap:anywhere]">
            <Chip className="mr-1.5">{itemKindText(entry.item.kind, t)}</Chip>
            <WorkspaceLink route={appPaths.item(entry.item.reference)} className="app-link font-medium underline">{entry.item.name}</WorkspaceLink>
            {" · "}
            {t("reviews.mergeBlocks.contradictions", { count: entry.contradictions })}
          </li>
        ))}
      </ul>
      {review.moduleUpdates.length > 0 ? <RetireWithImport review={review} onChanged={onChanged} /> : null}
    </div>
  );
}

function RetireWithImport({ review, onChanged }: { review: Review; onChanged: () => void }) {
  const { t } = useTranslation();
  const projectId = review.changeSet.projectId;
  const shipped = useShippedWorkflow(projectId, "import_upstream");
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const action = useSubmission();
  const plan = retiringImport(review);
  const listing = shipped.state.status === "loaded" ? shipped.state.value : null;
  if (plan === null || listing?.workflow === null) return null;
  const scraps = allows(review, "scrap");
  const start = () => {
    if (listing === null || listing.workflow === null) return;
    const workflow = listing.workflow.reference;
    // Scrapped first, so a refusal prepares nothing; the review reloads last, as a scrapped one shows this offer no more.
    action.submit(async () => {
      if (scraps) {
        await decideOnReview(review.changeSet.changeSetId, { kind: "scrap", reviewedHead: review.head, comment: t("reviews.mergeBlocks.retireReason", { names: plan.names.join(", ") }) });
      }
      preparation.prepare(
        { kind: "run", projectId, returnTo: here, workflow, contentVersion: listing.contentVersion, entries: [], corpusVersion: null, inputValues: plan.inputs },
        { placement: "newTab" },
      );
      if (scraps) onChanged();
    });
  };
  return (
    <div className="space-y-1">
      <AppButton size="xs" disabled={listing === null || action.state.status === "submitting"} onClick={start}>
        {t("reviews.mergeBlocks.retire", { count: plan.names.length })}
      </AppButton>
      <p className="app-text-muted text-xs">{t(scraps ? "reviews.mergeBlocks.retireScraps" : "reviews.mergeBlocks.retireKeeps")}</p>
      {shipped.state.status === "failed" ? <ErrorNotice error={shipped.state.error} compact={true} onRetry={shipped.reload} /> : null}
      {action.state.status === "failed" ? <ErrorNotice error={action.state.error} compact={true} /> : null}
    </div>
  );
}

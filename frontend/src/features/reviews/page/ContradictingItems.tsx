import { useTranslation } from "react-i18next";
import { commitItemEdits } from "../../../api/content/changeSetsApi";
import type { ContradictingItem } from "../../../api/content/mergeBlockDecoders";
import type { Review } from "../../../api/content/reviewDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import { appPaths } from "../../../shared/routing/appPaths";
import { useSubmission } from "../../../shared/state/useSubmission";
import { WorkspaceLink } from "../../../shell/workspace";
import AppButton from "../../../ui/buttons/AppButton";
import Chip from "../../../ui/feedback/Chip";
import { itemKindText } from "../../workflows";
import CheckFindingView from "../checks/CheckFindingView";
import { useReviewTermNames } from "../conflicts/conflictTermNames";
import { allows } from "../state/decisionRules";

/** The findings an item lists at most; the rest are counted. */
const LISTED_FINDINGS = 3;

/**
 * R-3: why an inconsistency blocks the merge, then what can be done about each item that causes it (Johannes, 16 Dec
 * 19:27: "THen this needs to be guided on the correct page after the checker ran i guess?"; 19:28: "We need to inform
 * the user first why it works", "Can't let him randomly find IDs"). First the items this change leaves as they are
 * whose statements the new version rules out, by name, each with what in it contradicts (module B's
 * `merge_blocks.contradicting_items`). Then, for each, by name: retire it in this change set, where it may be removed
 * as it stands, through the change set's own commit; else revise it. The change set keeps its key and its review, and
 * its new head is checked again as every write's is.
 */
export default function ContradictingItems({
  review,
  technical,
  onChanged,
}: {
  review: Review;
  technical: boolean;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const labels = useReviewTermNames(review);
  const action = useSubmission();
  const entries = review.mergeBlocks.contradictingItems;
  if (entries.length === 0) return null;
  const editable = allows(review, "edit");
  const retirable = editable ? entries.filter((entry) => entry.retirable) : [];
  const retire = (chosen: readonly ContradictingItem[]) => {
    action.submit(async () => {
      await commitItemEdits(
        review.changeSet.changeSetId,
        review.head,
        chosen.map(({ item }) => ({
          operation: "remove" as const,
          kind: item.kind,
          item_id: item.itemId,
          based_on: parseDocumentVersionRef(item.reference)?.version ?? null,
        })),
      );
      onChanged();
    });
  };
  const busy = action.state.status === "submitting";
  return (
    <div className="space-y-2">
      <p>{t("reviews.mergeBlocks.contradicting")}</p>
      <ul className="space-y-2">
        {entries.map((entry) => (
          <li
            key={entry.item.itemId}
            className="app-surface space-y-1 rounded border px-3 py-2 [overflow-wrap:anywhere]"
          >
            <p>
              <Chip className="mr-1.5">{itemKindText(entry.item.kind, t)}</Chip>
              <WorkspaceLink route={appPaths.item(entry.item.reference)} className="app-link font-medium underline">
                {entry.item.name}
              </WorkspaceLink>
            </p>
            <ul className="list-disc pl-5">
              {entry.findings.slice(0, LISTED_FINDINGS).map((finding, index) => (
                <li key={index}>
                  <CheckFindingView finding={finding} labels={labels} technical={technical} />
                </li>
              ))}
            </ul>
            {entry.findings.length > LISTED_FINDINGS ? (
              <p>{t("reviews.mergeBlocks.more", { count: entry.findings.length - LISTED_FINDINGS })}</p>
            ) : null}
            {retirable.includes(entry) ? (
              <AppButton
                size="xs"
                disabled={busy}
                onClick={() => {
                  retire([entry]);
                }}
              >
                {t("reviews.mergeBlocks.retire", { name: entry.item.name })}
              </AppButton>
            ) : entry.retirable && !editable ? null : (
              <p className="app-text-muted text-xs">{t("reviews.mergeBlocks.revise")}</p>
            )}
          </li>
        ))}
      </ul>
      {retirable.length > 1 ? (
        <AppButton
          size="xs"
          disabled={busy}
          onClick={() => {
            retire(retirable);
          }}
        >
          {t("reviews.mergeBlocks.retireAll")}
        </AppButton>
      ) : null}
      {retirable.length > 0 ? (
        <p className="app-text-muted text-xs">{t("reviews.mergeBlocks.retireExplained")}</p>
      ) : null}
      {action.state.status === "failed" ? <ErrorNotice error={action.state.error} compact={true} /> : null}
    </div>
  );
}

import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import EmptyState from "../../../ui/feedback/EmptyState";
import ConflictRowView from "../conflicts/ConflictRowView";
import { conflictRows, type ConflictRow } from "../conflicts/conflictRows";
import { useReviewTermNames } from "../conflicts/conflictTermNames";

const NO_ITEMS: ReadonlySet<string> = new Set();

/**
 * What depends on an import's modules, and how each gets updated (3 Dec; Johannes, 12:09: "does this import process
 * chagne the changes artefacts with it and why io don'T see that"), from facts the review already holds: items the change
 * keeps up to date and still rebuilds (ADR-0044, the merge blocks), the other items this change set updates itself, and
 * the connected items and accepted results the conflict check found reading a changed term, which the import leaves
 * alone. Nothing is stored for it.
 */
export default function ChangeDependents({ review }: { review: Review }) {
  const { t } = useTranslation();
  const termNames = useReviewTermNames(review);
  const modules = new Set(review.moduleUpdates.map((update) => update.module));
  const changed = new Set(review.items.map((item) => item.itemId));
  // Only a rebuild happens in this change by itself; the other fixes wait for the reviewer (ADR-0044).
  const maintained = (rebuild: boolean) =>
    review.mergeBlocks.maintainedItems.filter((item) => (item.fix === "rebuild") === rebuild).map((item) => item.name ?? t("reviews.unnamedTerm"));
  const rebuilt = maintained(true);
  const blocking = maintained(false);
  const updatedHere = review.items.filter((item) => !modules.has(item.itemId)).map((item) => item.name);
  const check = review.conflictCheck;
  const readers = (check === null ? [] : conflictRows(check.findings.filter((finding) => finding.kind === "term_used" || finding.kind === "derived_source_changed"), check.dependents)).filter(
    (row) => !changed.has(rowItemId(row) ?? ""),
  );
  return (
    <div className="space-y-1">
      <h4 className="app-subsection-title text-sm">{t("reviews.firstLines.dependents.title")}</h4>
      {rebuilt.length === 0 ? null : <p>{t("reviews.firstLines.dependents.rebuilt", { names: rebuilt.join(", ") })}</p>}
      {blocking.length === 0 ? null : <p>{t("reviews.firstLines.dependents.blocking", { names: blocking.join(", ") })}</p>}
      {updatedHere.length === 0 ? null : <p>{t("reviews.firstLines.dependents.updatedHere", { names: updatedHere.join(", ") })}</p>}
      {readers.length === 0 ? null : (
        <>
          <p>{t("reviews.firstLines.dependents.readers")}</p>
          <ul className="space-y-1">
            {readers.map((row, index) => (
              <ConflictRowView key={rowItemId(row) ?? `single-${String(index)}`} row={row} labels={termNames} changedItemIds={NO_ITEMS} onFocusItem={() => undefined} />
            ))}
          </ul>
        </>
      )}
      {rebuilt.length + blocking.length + updatedHere.length + readers.length === 0 ? <EmptyState>{t("reviews.firstLines.dependents.none")}</EmptyState> : null}
    </div>
  );
}

function rowItemId(row: ConflictRow): string | null {
  switch (row.kind) {
    case "item_relies_on":
      return row.item.itemId;
    case "dependent_relies_on":
      return row.identifier;
    case "single":
      return row.finding.item?.itemId ?? null;
  }
}

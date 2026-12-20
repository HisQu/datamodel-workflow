import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import EmptyState from "../../../ui/feedback/EmptyState";
import ConflictRowView from "../conflicts/ConflictRowView";
import { conflictRows, type ConflictRow } from "../conflicts/conflictRows";
import { useReviewTermNames } from "../conflicts/conflictTermNames";

const NO_ITEMS: ReadonlySet<string> = new Set();

/**
 * What depends on an import's modules, and how each gets updated (3 Dec; Johannes, 12:09: "does this import process
 * chagne the changes artefacts with it and why io don'T see that"), from dependency facts the review already holds: items
 * the change keeps up to date, rebuilt here or waiting for the reviewer (ADR-0044, the merge blocks); accepted results
 * that read a changed term, made by a Run that can run again; and other items that read one, to look at. What the change
 * set edits itself is not a dependent. Nothing is stored for it.
 */
export default function ChangeDependents({ review }: { review: Review }) {
  const { t } = useTranslation();
  const termNames = useReviewTermNames(review);
  const changed = new Set(review.items.map((item) => item.itemId));
  // Only a rebuild happens in this change by itself; the other fixes wait for the reviewer (ADR-0044).
  const maintained = (rebuild: boolean) =>
    review.mergeBlocks.maintainedItems
      .filter((item) => (item.fix === "rebuild") === rebuild)
      .map((item) => item.name ?? t("reviews.unnamedTerm"));
  const rebuilt = maintained(true);
  const blocking = maintained(false);
  const check = review.conflictCheck;
  const readers = (
    check === null
      ? []
      : conflictRows(
          check.findings.filter((finding) => finding.kind === "term_used" || finding.kind === "derived_source_changed"),
          check.dependents,
        )
  ).filter((row) => !changed.has(rowItemId(row) ?? ""));
  // An accepted result names the Run that made it (`<thread>#<entry>`), so it can run again; other readers have no producer here.
  const results = readers.filter((row) => row.kind === "dependent_relies_on");
  const others = readers.filter((row) => row.kind !== "dependent_relies_on");
  return (
    <div className="space-y-1">
      <h4 className="app-subsection-title text-sm">{t("reviews.firstLines.dependents.title")}</h4>
      {rebuilt.length === 0 ? null : <p>{t("reviews.firstLines.dependents.rebuilt", { names: rebuilt.join(", ") })}</p>}
      {blocking.length === 0 ? null : (
        <p>{t("reviews.firstLines.dependents.blocking", { names: blocking.join(", ") })}</p>
      )}
      <Readers rows={results} text={t("reviews.firstLines.dependents.readersRerun")} labels={termNames} />
      <Readers rows={others} text={t("reviews.firstLines.dependents.readersLook")} labels={termNames} />
      {rebuilt.length + blocking.length + readers.length === 0 ? (
        <EmptyState>{t("reviews.firstLines.dependents.none")}</EmptyState>
      ) : null}
    </div>
  );
}

function Readers({
  rows,
  text,
  labels,
}: {
  rows: readonly ConflictRow[];
  text: string;
  labels: Readonly<Record<string, string>>;
}) {
  if (rows.length === 0) return null;
  return (
    <>
      <p>{text}</p>
      <ul className="space-y-1">
        {rows.map((row, index) => (
          <ConflictRowView
            key={rowItemId(row) ?? `single-${String(index)}`}
            row={row}
            labels={labels}
            changedItemIds={NO_ITEMS}
            onFocusItem={() => undefined}
          />
        ))}
      </ul>
    </>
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

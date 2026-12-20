import { useId, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { MaintainOffer } from "../../../api/content/conflictCheckDecoders";
import { CONFLICT_LEVELS, type Review } from "../../../api/content/reviewDecoders";
import ConflictLevelBadge from "../page/ConflictLevelBadge";
import CheckVersionButton from "../checks/CheckVersionButton";
import ConflictRowView from "./ConflictRowView";
import KeepUpToDate from "./KeepUpToDate";
import LevelMeanings from "./LevelMeanings";
import { useReviewTermNames } from "./conflictTermNames";
import { conflictRows, type ConflictRow } from "./conflictRows";

/**
 * What the change conflicts with (FR-VERSION-5, requirements §6.10), grouped by level,
 * examples first, then the accepted results that use a changed term (#247). Each row names
 * one connected item or result and the changed terms it relies on, with what changed in them
 * on a quiet second line.
 */
export default function ConflictsPanel({
  review,
  onFocusItem,
  onChanged,
  inFold = false,
}: {
  review: Review;
  onFocusItem: (itemId: string) => void;
  onChanged: () => void;
  /** Inside a fold that carries its title. */
  inFold?: boolean;
}) {
  const { t } = useTranslation();
  const headingId = useId();
  const check = review.conflictCheck;
  const termNames = useReviewTermNames(review);
  const changedIds = new Set(review.items.map((item) => item.itemId));
  const offers = new Map((check?.maintainOffers ?? []).map((offer) => [offer.itemId, offer]));
  return (
    <section
      className={inFold ? "space-y-3" : "app-card space-y-3 p-3"}
      aria-labelledby={inFold ? undefined : headingId}
    >
      <div className="flex flex-wrap items-center gap-2">
        {inFold ? (
          <span className="flex-1" />
        ) : (
          <h3 id={headingId} className="app-title flex-1 text-base font-semibold">
            {t("reviews.conflicts.title")}
          </h3>
        )}
        {/* While the block offers it, the version is checked from there: one control on screen (R-3). */}
        {review.mergeBlocks.unchecked ? null : (
          <CheckVersionButton
            review={review}
            onChanged={onChanged}
            quiet={true}
            title={check !== null ? t("reviews.conflicts.rules", { version: check.rulesVersion }) : undefined}
          />
        )}
      </div>
      <LevelMeanings />
      {check === null ? <p className="app-text-muted text-sm">{t("reviews.conflicts.notRun")}</p> : null}
      {check !== null && check.findings.length === 0 && check.dependents.length === 0 ? (
        <p className="app-text-muted text-sm">{t("reviews.conflicts.none")}</p>
      ) : null}
      {check !== null
        ? CONFLICT_LEVELS.map((level) => {
            const rows = conflictRows(
              check.findings.filter((finding) => finding.level === level),
              check.dependents.filter((dependent) => dependent.level === level),
            );
            return rows.length === 0 ? null : (
              <div key={level} className="space-y-1">
                <h4 className="flex items-center gap-2 text-sm font-semibold">
                  <ConflictLevelBadge level={level} />
                  {t(`reviews.levels.${level}Explained`, { count: rows.length })}
                </h4>
                <ul className="space-y-1">
                  {rows.map((row, index) => (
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
                      changedItemIds={changedIds}
                      onFocusItem={onFocusItem}
                      action={offerFor(row, offers, (offer) => (
                        <KeepUpToDate review={review} offer={offer} onChanged={onChanged} />
                      ))}
                    />
                  ))}
                </ul>
              </div>
            );
          })
        : null}
    </section>
  );
}

/** The offer for a single "built from what this change changes" finding's artifact, rendered; `undefined` without one. */
function offerFor(
  row: ConflictRow,
  offers: ReadonlyMap<string, MaintainOffer>,
  render: (offer: MaintainOffer) => ReactNode,
): ReactNode {
  if (row.kind !== "single" || row.finding.kind !== "derived_source_changed" || row.finding.item === null)
    return undefined;
  const offer = offers.get(row.finding.item.itemId);
  return offer === undefined ? undefined : render(offer);
}

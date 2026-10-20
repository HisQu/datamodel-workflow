import type { Dispatch } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { Discussion } from "../../../api/content/discussionsApi";
import type { ItemChange, Review } from "../../../api/content/reviewDecoders";
import { appPaths } from "../../../app/appPaths";
import { classNames } from "../../../ui/styles/classNames";
import DiscussionPanel from "../../discussion/DiscussionPanel";
import { useMemberNames } from "../../threads/data/useMemberNames";
import { changedTextFields } from "../diff/textFields";
import { itemCardElementId, itemLevel, type ReviewPageEvent, type ReviewPageState } from "../state/reviewPageState";
import ConflictLevelBadge from "./ConflictLevelBadge";
import { FIELD_DIFF_KINDS } from "../diff/definitionKinds";
import DefinitionDiff from "./DefinitionDiff";
import TextFieldDiffs from "./TextFieldDiffs";
import TripleList from "./TripleList";

/**
 * One changed item, as a card after v1's merge-review entity cards: what changed in plain
 * language, the conflict level the check gives it, who approved it on this head, a "looked
 * at" mark, and its own discussion (FR-VERSION-6).
 */
export default function ItemCard({
  item,
  review,
  state,
  dispatch,
  discussion,
  onDiscussionChanged,
}: {
  item: ItemChange;
  review: Review;
  state: ReviewPageState;
  dispatch: Dispatch<ReviewPageEvent>;
  discussion: Discussion | null;
  onDiscussionChanged: () => void;
}) {
  const { t } = useTranslation();
  const people = useMemberNames(review.changeSet.projectId);
  const expanded = state.expandedItemId === item.itemId;
  const seen = state.seenItemIds.has(item.itemId);
  const level = itemLevel(review, item.itemId);
  const approvedBy =
    review.summary.coverage.find((coverage) => coverage.item.itemId === item.itemId)?.approvedBy ?? [];
  const approverNames = approvedBy
    .map((userId) => (userId === people.currentUserId ? t("reviews.you") : people.nameOf(userId)))
    .join(", ");
  const labels = review.conflictCheck?.termLabels ?? {};
  const textFields = changedTextFields(item);
  return (
    <article id={itemCardElementId(item.itemId)} className={classNames("app-card", seen ? "opacity-75" : "")}>
      <button
        type="button"
        className="flex w-full flex-wrap items-center gap-2 p-3 text-left"
        aria-expanded={expanded}
        onClick={() => {
          dispatch({ type: "itemToggled", itemId: item.itemId });
        }}
      >
        <span className="app-chip px-1.5 py-0.5 text-xs">{t(`reviews.kinds.${item.kind}`)}</span>
        <span className="app-title min-w-0 flex-1 text-sm font-semibold">{item.name}</span>
        <span className="app-text-muted text-xs">{t(`reviews.changes.${item.change}`)}</span>
        {level !== null ? <ConflictLevelBadge level={level} /> : null}
        {approvedBy.length > 0 ? (
          <span className="app-chip app-chip-success px-1.5 py-0.5 text-xs">
            <span className="sr-only">{t("reviews.item.approvedBy", { names: approverNames })}</span>
            <span aria-hidden="true">✓ {approverNames}</span>
          </span>
        ) : (
          <span className="app-text-muted text-xs">{t("reviews.item.notApproved")}</span>
        )}
      </button>
      {expanded ? (
        <div className="space-y-3 border-t px-3 pb-3 pt-2">
          {item.triples !== null ? (
            <>
              <TripleList title={t("reviews.item.added", { count: item.triples.addedCount })} lines={item.triples.added} labels={labels} tone="added" />
              <TripleList title={t("reviews.item.removed", { count: item.triples.removedCount })} lines={item.triples.removed} labels={labels} tone="removed" />
            </>
          ) : (
            <>
              <p className="text-sm">
                {t("reviews.item.changedFields", { fields: (item.changedFields ?? []).join(", ") || "—" })}
              </p>
              {textFields.length > 0 ? <TextFieldDiffs item={item} fields={textFields} /> : null}
              {FIELD_DIFF_KINDS.has(item.kind) ? <DefinitionDiff item={item} /> : null}
            </>
          )}
          <p className="flex flex-wrap items-center gap-3 text-xs">
            {item.newReference !== null ? (
              <Link to={appPaths.item(item.newReference)} className="app-link underline">
                {t("reviews.item.openNew")}
              </Link>
            ) : null}
            {item.oldReference !== null ? (
              <Link to={appPaths.item(item.oldReference)} className="app-link underline">
                {t("reviews.item.openOld")}
              </Link>
            ) : null}
            <label className="flex items-center gap-1">
              <input
                type="checkbox"
                checked={seen}
                onChange={(event) => {
                  dispatch({ type: "itemSeen", itemId: item.itemId, seen: event.target.checked });
                }}
              />
              {t("reviews.item.lookedAt")}
            </label>
          </p>
          <div>
            <h4 className="app-subsection-title text-sm">{t("reviews.item.discussion")}</h4>
            <DiscussionPanel
              projectId={review.changeSet.projectId}
              subject={{ kind: "item", value: item.itemId }}
              changeSetId={review.changeSet.changeSetId}
              preloaded={discussion}
              onChanged={onDiscussionChanged}
            />
          </div>
        </div>
      ) : null}
    </article>
  );
}

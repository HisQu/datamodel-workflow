import { WorkspaceLink } from "../../../shell/workspace";
import { useId, type Ref } from "react";
import { useTranslation } from "react-i18next";
import type { ReviewMark, ReviewUnit } from "../../../api/content/curationApi";
import type { ReviewRequest } from "../../../api/content/reviewCollaborationApi";
import type { Discussion } from "../../../api/content/discussionsApi";
import type { Review } from "../../../api/content/reviewDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import AppButton from "../../../ui/buttons/AppButton";
import DiscussionPanel from "../../discussion/DiscussionPanel";
import { useMemberNames } from "../../../projects/members/useMemberNames";
import ReviewRequests from "./ReviewRequests";
import { unitSubject } from "./unitSubject";
import Chip from "../../../ui/feedback/Chip";
import { itemKindText } from "../../workflows/inputCards/typeWords";
import { callerPart, type CallerPart } from "../state/callerPart";
import { servedAction } from "../state/decisionRules";

/** Who decides an item, as the caller reads it. */
const PART_KEYS: Readonly<Record<CallerPart, string>> = {
  curates: "reviews.curation.context.youCurate",
  own_change: "reviews.curation.context.yourOwnChange",
  others: "reviews.curation.context.othersCurate",
};

/**
 * The context of the unit in focus (curation-ui.md CU-10): who decides it and who
 * approved it on this head, the others' marks, its items (a curator may edit an RDF item's
 * Turtle here, on someone else's change set too), who was asked to look at it, and its
 * discussion. A unit of no item of its own, such as the review overview, is decided as the
 * change set is: by the curators of its changed items, as the review step says. A section
 * with nothing in it is left out (F145, usability round 4).
 */
export default function ContextPane({
  unit,
  name: unitName,
  review,
  marks,
  discussion,
  canEdit,
  requests,
  canAsk,
  onEdit,
  onDiscussionChanged,
  onRequestsChanged,
  discussionRef,
}: {
  unit: ReviewUnit;
  /** The unit's name, as the outline gives it: units of one module share the rest of their context (#238); `null` for
   * the overview, whose name its heading beside already says. */
  name: string | null;
  review: Review;
  marks: readonly ReviewMark[];
  discussion: Discussion | null;
  canEdit: boolean;
  requests: readonly ReviewRequest[];
  canAsk: boolean;
  onEdit: (itemId: string) => void;
  onDiscussionChanged: () => void;
  onRequestsChanged: () => void;
  /** This review's discussion, so Comment (`c`) moves to it: a review beside this one has its own (ADR-0039). */
  discussionRef: Ref<HTMLElement>;
}) {
  const { t } = useTranslation();
  const decidesHeadingId = useId();
  const marksHeadingId = useId();
  const discussionHeadingId = useId();
  const people = useMemberNames(review.changeSet.projectId);
  const name = (userId: string) => (userId === people.currentUserId ? t("reviews.you") : people.nameOf(userId));
  const unitItems = unit.kind === "item" ? [{ itemId: unit.key.slice(5) }] : unit.items;
  const ownItems = unitItems.flatMap((entry) => review.items.filter((item) => item.itemId === entry.itemId));
  const items = ownItems.length === 0 ? review.items : ownItems;
  const others = marks.filter((mark) => mark.unitKey === unit.key);
  const merged = review.changeSet.state === "merged";
  // A change set one may merge alone, or a merged one, waits for no approval: "not approved yet" beside "You can merge it
  // alone" read as a contradiction (14 Dec image check, F3).
  const waitsForNoApproval = merged || servedAction(review, "merge")?.refusal === null;
  return (
    <aside className="space-y-4" aria-label={t("reviews.curation.context.label")}>
      {unitName === null ? null : <p className="font-medium [overflow-wrap:anywhere]">{unitName}</p>}
      {items.length === 0 ? null : (
        <section className="space-y-1" aria-labelledby={decidesHeadingId}>
          <h4 id={decidesHeadingId} className="app-subsection-title text-sm">
            {t("reviews.curation.context.decides")}
          </h4>
          <ul className="space-y-2 text-sm">
            {items.map((item) => {
              const approvedBy =
                review.summary.coverage.find((coverage) => coverage.item.itemId === item.itemId)?.approvedBy ?? [];
              const part = callerPart(review, item.itemId);
              // One's own change has no Freigabe: whether it is merged yet, in the bar's words.
              const state =
                part === "own_change"
                  ? t(merged ? "reviews.curation.context.ownMerged" : "reviews.curation.context.ownNotMerged")
                  : approvedBy.length > 0
                    ? t("reviews.item.approvedBy", { names: approvedBy.map(name).join(", ") })
                    : waitsForNoApproval
                      ? null
                      : t("reviews.item.notApproved");
              return (
                <li key={item.itemId} className="space-y-0.5">
                  <p>
                    <Chip className="mr-1">{itemKindText(item.kind, t)}</Chip>
                    <span className="font-medium">{item.name}</span>
                  </p>
                  <p className="app-text-muted text-xs">
                    {t(PART_KEYS[part])}
                    {state === null ? null : ` · ${state}`}
                  </p>
                  <p className="flex flex-wrap gap-2 text-xs">
                    {item.newReference !== null ? (
                      <WorkspaceLink route={appPaths.item(item.newReference)} className="app-link underline">
                        {t(merged ? "reviews.item.openMerged" : "reviews.item.openNew")}
                      </WorkspaceLink>
                    ) : null}
                    {canEdit &&
                    item.newReference !== null &&
                    (item.kind === "ontology_module" || item.kind === "shapes") ? (
                      <AppButton
                        size="xs"
                        variant="ghost"
                        onClick={() => {
                          onEdit(item.itemId);
                        }}
                      >
                        {t("reviews.curation.edit.open")}
                      </AppButton>
                    ) : null}
                  </p>
                </li>
              );
            })}
          </ul>
        </section>
      )}
      {others.length === 0 ? null : (
        <section className="space-y-1" aria-labelledby={marksHeadingId}>
          <h4 id={marksHeadingId} className="app-subsection-title text-sm">
            {t("reviews.curation.context.marks")}
          </h4>
          <ul className="space-y-0.5 text-sm">
            {others.map((mark) => (
              <li key={mark.reviewer} className={mark.current ? "" : "app-text-muted line-through"}>
                {name(mark.reviewer)}: {t(`reviews.curation.marks.short.${mark.verdict}`)}
                {mark.current ? null : (
                  <span className="ml-1 text-xs no-underline">({t("reviews.curation.context.outdated")})</span>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
      <ReviewRequests
        changeSetId={review.changeSet.changeSetId}
        projectId={review.changeSet.projectId}
        unit={unit}
        requests={requests}
        people={people}
        itemName={(itemId) => review.items.find((item) => item.itemId === itemId)?.name ?? itemId}
        canAsk={canAsk}
        onChanged={onRequestsChanged}
      />
      <DiscussionPanel
        projectId={review.changeSet.projectId}
        subject={unitSubject(unit, review.changeSet.changeSetId)}
        changeSetId={review.changeSet.changeSetId}
        preloaded={discussion}
        onChanged={onDiscussionChanged}
        frame={(panel) => (
          <section ref={discussionRef} className="space-y-1" aria-labelledby={discussionHeadingId} tabIndex={-1}>
            <h4 id={discussionHeadingId} className="app-subsection-title text-sm">
              {t("reviews.curation.context.discussion")}
            </h4>
            {panel}
          </section>
        )}
      />
    </aside>
  );
}

import { useCallback, useEffect, useReducer } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import { getReviewDiscussion } from "../../../api/content/discussionsApi";
import { getReview } from "../../../api/content/reviewsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import DiscussionPanel from "../../discussion/DiscussionPanel";
import { INITIAL_REVIEW_PAGE_STATE, itemCardElementId, nextOpenItemId, reviewPageReducer } from "../state/reviewPageState";
import ChecksPanel from "./ChecksPanel";
import TermAlignmentsPanel from "../alignment/TermAlignmentsPanel";
import ConflictsPanel from "../conflicts/ConflictsPanel";
import DecisionBar from "./DecisionBar";
import DecisionHistory from "./DecisionHistory";
import ItemCard from "./ItemCard";
import ReviewHeader from "./ReviewHeader";
import TermDiscussionsPanel from "./TermDiscussionsPanel";

/**
 * `/reviews/<change set>`: the full-page review (UX-7, UX-25). The curator sees every
 * changed item with its triples in plain language, the checks, the conflicts with earlier
 * decisions by level, and the discussion. The decision stays in view at the top: they
 * approve, request changes, scrap or merge exactly the head they saw.
 */
export default function ReviewPage() {
  const { t } = useTranslation();
  const { changeSetId = "" } = useParams();
  const loadReview = useCallback((signal: AbortSignal) => getReview(changeSetId, signal), [changeSetId]);
  const loadDiscussion = useCallback((signal: AbortSignal) => getReviewDiscussion(changeSetId, signal), [changeSetId]);
  const review = useLoad(loadReview);
  const discussion = useLoad(loadDiscussion);
  const [page, dispatch] = useReducer(reviewPageReducer, INITIAL_REVIEW_PAGE_STATE);
  const head = review.state.status === "loaded" ? review.state.value.head : null;

  useEffect(() => {
    if (head !== null) {
      dispatch({ type: "headLoaded", head });
    }
  }, [head]);

  if (review.state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} className="py-10" />;
  }
  if (review.state.status === "failed") {
    return <ErrorNotice error={review.state.error} onRetry={review.reload} />;
  }
  const value = review.state.value;
  const projectId = value.changeSet.projectId;
  const preloaded = discussion.state.status === "loaded" ? discussion.state.value : null;
  const reloadAll = () => {
    review.refresh();
    discussion.refresh();
  };
  const focus = (itemId: string) => {
    if (page.expandedItemId !== itemId) {
      dispatch({ type: "itemToggled", itemId });
    }
    document.getElementById(itemCardElementId(itemId))?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <div className="mx-auto max-w-5xl space-y-4 py-4">
      <ReviewHeader review={value} />
      <DecisionBar
        review={value}
        state={page}
        dispatch={dispatch}
        onChanged={reloadAll}
        onNextOpen={() => {
          const next = nextOpenItemId(value, page, page.expandedItemId);
          if (next !== null) {
            focus(next);
          }
        }}
      />
      <section className="space-y-2" aria-labelledby="review-changes">
        <h3 id="review-changes" className="app-title text-base font-semibold">{t("reviews.page.changes", { count: value.items.length })}</h3>
        {value.items.map((item) => (
          <ItemCard
            key={item.itemId}
            item={item}
            review={value}
            state={page}
            dispatch={dispatch}
            discussion={preloaded}
            onDiscussionChanged={discussion.refresh}
          />
        ))}
      </section>
      <TermDiscussionsPanel review={value} discussion={preloaded} onChanged={discussion.refresh} />
      <TermAlignmentsPanel key={value.head} changeSetId={value.changeSet.changeSetId} />
      <ConflictsPanel review={value} onFocusItem={focus} onChanged={reloadAll} />
      <ChecksPanel review={value} />
      <section className="app-card space-y-2 p-3" aria-labelledby="review-discussion">
        <h3 id="review-discussion" className="app-title text-base font-semibold">{t("reviews.page.discussion")}</h3>
        <DiscussionPanel
          projectId={projectId}
          subject={{ kind: "change_set", value: value.changeSet.changeSetId }}
          changeSetId={value.changeSet.changeSetId}
          preloaded={preloaded}
          onChanged={discussion.refresh}
        />
      </section>
      <DecisionHistory review={value} />
    </div>
  );
}

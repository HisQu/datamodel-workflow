import { useTranslation } from "react-i18next";
import type { ItemChange, Review } from "../../../api/content/reviewDecoders";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { QuestionContentView, useItemVersionPair } from "../../items";
import { comparedVersions } from "../diff/comparedVersions";

/** A competency question of a change set as people read it (curation-ui.md CU-3): a new or removed one as it stands, a
 * changed one before and after. */
export default function QuestionUnit({ item, review }: { readonly item: ItemChange; readonly review: Review }) {
  const { t } = useTranslation();
  const { state, reload } = useItemVersionPair(comparedVersions(item));
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("reviews.item.loadingText")} onRetry={reload} compact />;
  return (
    <QuestionContentView
      before={state.value.before?.question ?? null}
      after={state.value.after?.question ?? null}
      projectId={review.changeSet.projectId}
      commits={{ before: review.baseCommit, after: review.head }}
    />
  );
}

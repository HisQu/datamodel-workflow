import { useTranslation } from "react-i18next";
import { appPaths } from "../../../shared/routing/appPaths";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import type { StepSave } from "./changeSetStep";

/**
 * What a save did, after every editor's save (ADR-0031 D2): an edit is reviewed in its step's
 * Thread, the one shown (`shownIn`) or the one its save started; a change set saved outside an
 * edit step, or already in review elsewhere, is opened as its review.
 */
export default function StepSaveNotice({ saved, shownIn }: { saved: StepSave; shownIn: string | null }) {
  const { t } = useTranslation();
  if (saved.kind === "nothingToChange")
    return <StatusMessage tone="info">{t("authoring.changeSet.nothingToChange")}</StatusMessage>;
  if (saved.kind === "savedBefore") {
    return (
      <StatusMessage tone="info" title={t("authoring.changeSet.savedBefore")}>
        <ButtonLink to={appPaths.thread(saved.threadId)} variant="primary">
          {t("authoring.changeSet.openThread")}
        </ButtonLink>
      </StatusMessage>
    );
  }
  return (
    <StatusMessage tone="success" title={t("authoring.changeSet.added")}>
      {/* Its review is the next step, as a button; asking a second person stays named there (E3 visual review). */}
      {saved.kind === "committed" || saved.kind === "joined" ? (
        <ButtonLink to={appPaths.review(saved.changeSetId)} variant="primary">
          {t("authoring.changeSet.openReview")}
        </ButtonLink>
      ) : saved.threadId === shownIn ? (
        <p>{t("authoring.changeSet.reviewedHere")}</p>
      ) : (
        <ButtonLink to={appPaths.thread(saved.threadId)} variant="primary">
          {t("authoring.changeSet.openThread")}
        </ButtonLink>
      )}
      <p className="mt-2 text-xs">{t("authoring.changeSet.askReviewer")}</p>
    </StatusMessage>
  );
}

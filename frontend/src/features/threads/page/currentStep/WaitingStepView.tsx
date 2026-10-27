import { useTranslation } from "react-i18next";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../../api/threads/liveMessages";
import { FORM_HELP_TEXT_CLASS } from "../../../../ui/styles/formStyles";
import ReviewWorkspace from "../../../reviews/page/ReviewWorkspace";
import { HumanStepAnswer } from "../../entries/HumanStepEntries";
import { responseDefinition, reviewedChangeSetOf } from "../../entries/humanStepResponse";
import { useThreadContext } from "../threadPageContext";
import EditStepView from "./EditStepView";

interface WaitingStepViewProps {
  readonly entry: ThreadEntry;
  readonly payload: HumanStepRequestedPayload;
}

/**
 * The view of the person step that waits, in the current step's place (F33, ADR-0031): a
 * review step is the change set's review, whose decision is the step's answer (D4); an edit
 * step is the item's form, whose save is its answer (D2); every other step is its answer
 * form. Curators who are not the host answer a review too, also while the Thread is saved
 * (P3), so the review checks its own permissions.
 */
export default function WaitingStepView({ entry, payload }: WaitingStepViewProps) {
  const { t } = useTranslation();
  const { threadId, mayWrite } = useThreadContext();
  const definition = responseDefinition(payload.response);
  if (definition.kind === "review_change_set") {
    const changeSetId = reviewedChangeSetOf(payload);
    return changeSetId === null ? (
      <p className={FORM_HELP_TEXT_CLASS}>{t("reviews.inThread.noChangeSet")}</p>
    ) : (
      <ReviewWorkspace key={changeSetId} changeSetId={changeSetId} place={{ kind: "step", threadId }} />
    );
  }
  if (!mayWrite) return <p className={FORM_HELP_TEXT_CLASS}>{t("threads.humanStep.cannotAnswer")}</p>;
  if (definition.kind === "propose_change") return <EditStepView entry={entry} payload={payload} />;
  return <HumanStepAnswer entry={entry} payload={payload} />;
}

import { StopIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { cancelTurn } from "../../../api/threads/threadsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { isProblemWithCode, toUiError } from "../../../errors/uiError";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import SpinnerIcon from "../../../ui/feedback/SpinnerIcon";
import { useThreadContext } from "../page/threadPageContext";
import { turnActivityKey } from "../status/turnActivity";

/** The open turn: what state it is in, and cancelling it (T-4 turn machine). */
export default function TurnControls() {
  const { t } = useTranslation();
  const { threadId, openTurn, stepName } = useThreadContext();
  const { state, submit } = useSubmission();
  if (openTurn === null) {
    return null;
  }
  const cancelling = openTurn.state === "cancelling" || state.status === "submitting";

  const cancel = () => {
    submit(async () => {
      try {
        await cancelTurn(threadId, openTurn.turnId);
      } catch (caught) {
        // Finished meanwhile: the result is in the log.
        if (!isProblemWithCode(toUiError(caught), "illegal_state_transition")) throw caught;
      }
    });
  };

  return (
    <div className="flex flex-wrap items-center gap-2 text-xs" aria-live="polite">
      <SpinnerIcon className="h-3.5 w-3.5" />
      <span className="app-text min-w-0 flex-1">
        {t(turnActivityKey(openTurn))}
        {openTurn.stepKey === null ? null : `: ${stepName(openTurn.stepKey)}`}
      </span>
      <AppButton variant="danger" size="xs" onClick={cancel} disabled={cancelling}>
        <StopIcon className="h-3.5 w-3.5" aria-hidden="true" />
        {cancelling ? t("threads.composer.cancelling") : t("threads.composer.cancelTurn")}
      </AppButton>
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
    </div>
  );
}

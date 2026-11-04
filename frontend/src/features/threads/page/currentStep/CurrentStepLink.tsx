import { useTranslation } from "react-i18next";
import { useThreadContext } from "../threadPageContext";
import { showCurrentStep } from "./currentStepElement";

/** What the link asks of the reader at the current step: to look at what it shows, or to answer it. */
export type CurrentStepLinkPurpose = "look" | "answer";

/** The log's link to the current step (today's words and jump). */
export default function CurrentStepLink({ purpose }: { purpose: CurrentStepLinkPurpose }) {
  const { t } = useTranslation();
  const { currentStep } = useThreadContext();
  return (
    <button type="button" className="app-link text-xs underline" onClick={() => { showCurrentStep(currentStep); }}>
      {t(purpose === "answer" ? "threads.humanStep.answerInCurrentStep" : "threads.output.inCurrentStep")}
    </button>
  );
}

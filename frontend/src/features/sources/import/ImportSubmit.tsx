import { useId, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { Decision } from "../../../api/access/decisions";
import AppButton from "../../../ui/buttons/AppButton";

/** Why an import can't start yet: shown beside its button, never hidden (F16). */
export type ImportBlocker =
  | "chooseFiles"
  | "enterRemote"
  | "nameCorpus"
  | "workflowsLoading"
  | "workflowsFailed"
  | "libraryInstalling"
  | "libraryFailed"
  | "noContentYet"
  | "noImportWorkflow"
  | "connectRepository"
  | "installApp"
  | "consentPrivate"
  | "corpusTakesRecords"
  | "corpusTakesDocuments";

/**
 * The form's button, with the reason it is greyed out beside it, and what resolves it where the
 * form can. `requires` is a served decision the import needs besides the form's own: refused, the
 * button says why and who can open it before anything is entered (`AppButton`).
 */
export default function ImportSubmit({
  label,
  blocker,
  submitting,
  resolve,
  requires,
}: {
  label: string;
  blocker: ImportBlocker | null;
  submitting: boolean;
  resolve?: ReactNode;
  requires?: Decision;
}) {
  const { t } = useTranslation();
  const reasonId = useId();
  return (
    <div className="flex flex-wrap items-center gap-3">
      <AppButton
        type="submit"
        variant="primary"
        requires={requires}
        disabled={submitting || blocker !== null}
        aria-describedby={blocker === null ? undefined : reasonId}
      >
        {label}
      </AppButton>
      {blocker === null || submitting ? null : (
        <p id={reasonId} className="app-help-text text-sm">
          {t(`sources.import.blockers.${blocker}`)}
        </p>
      )}
      {blocker === null || submitting ? null : resolve}
    </div>
  );
}

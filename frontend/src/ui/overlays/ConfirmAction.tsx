import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../buttons/AppButton";
import ModalShell from "./ModalShell";

interface ConfirmActionProps {
  title: string;
  /** What will happen and what it cannot undo. */
  children: ReactNode;
  confirmLabel: string;
  /** `danger` for what removes or revokes something. */
  tone?: "primary" | "danger";
  /** The action itself; the dialog closes once it succeeds and stays open with the error if not. */
  onConfirm: () => Promise<unknown>;
  onClose: () => void;
}

/**
 * Asks before an action that is hard to undo. The action runs from the dialog, so the
 * dialog shows it pending, keeps a second press from running it twice, and shows a failure
 * where it happened.
 */
export default function ConfirmAction({ title, children, confirmLabel, tone = "primary", onConfirm, onClose }: ConfirmActionProps) {
  const { t } = useTranslation();
  const { state, submit } = useSubmission();
  const pending = state.status === "submitting";
  return (
    <ModalShell
      title={title}
      onClose={onClose}
      closeDisabled={pending}
      size="md"
      zIndexClassName="z-[60]"
      footer={
        <div className="flex justify-end gap-2">
          <AppButton variant="secondary" size="sm" disabled={pending} onClick={onClose}>{t("common.cancel")}</AppButton>
          <AppButton
            variant={tone}
            size="sm"
            disabled={pending}
            onClick={() => {
              submit(async () => {
                await onConfirm();
                onClose();
              });
            }}
          >
            {confirmLabel}
          </AppButton>
        </div>
      }
    >
      <div className="space-y-3 text-sm">
        {children}
        {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
      </div>
    </ModalShell>
  );
}

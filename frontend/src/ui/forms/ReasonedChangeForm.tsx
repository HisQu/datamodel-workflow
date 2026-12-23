import { Fragment, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { Decision } from "../../api/access/decisions";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../buttons/AppButton";
import BlockedState from "../feedback/BlockedState";
import ReasonField from "./ReasonField";

interface ReasonedChangeFormProps<T> {
  value: T;
  /** The served decision on changing it (accounts.md GS-8); none where only those who may see it. Allowed, the fields
   * are editable and a change starts the draft; refused, they are read-only, and BlockedState says what is missing. */
  requires?: Decision;
  /** Draws the fields; without `onChange` they are read-only. */
  children: (value: T, onChange?: (value: T) => void) => ReactNode;
  /** Saves the draft with its reason; the form closes once it succeeds. */
  onSave: (draft: T, reason: string) => Promise<void>;
}

/**
 * Settings that change only with a reason, as the permission history records them
 * (accounts.md ST-1): for whoever may change them the fields are editable as they stand, and
 * the first change starts the draft with its required reason, Save and Cancel (Sol critique C7).
 */
export default function ReasonedChangeForm<T>({ value, requires, children, onSave }: ReasonedChangeFormProps<T>) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState<T | null>(null);
  const [reason, setReason] = useState("");
  // Closing the draft draws the fields afresh: what was typed and never became a value goes too.
  const [drawing, setDrawing] = useState(0);
  const { state, submit, reset } = useSubmission();
  const pending = state.status === "submitting";

  const close = () => {
    setDraft(null);
    setReason("");
    setDrawing((last) => last + 1);
  };
  const cancel = () => {
    close();
    // A failure is forgotten with the draft.
    reset();
  };
  const mayChange = draft !== null || requires === undefined || requires.refusal === null;
  return (
    <div className="space-y-3">
      <form
        className="space-y-3"
        onSubmit={(event) => {
          event.preventDefault();
          if (draft === null) return;
          submit(async () => {
            await onSave(draft, reason.trim());
            close();
          });
        }}
      >
        <Fragment key={drawing}>{children(draft ?? value, mayChange ? setDraft : undefined)}</Fragment>
        {draft === null ? null : (
          <>
            <ReasonField value={reason} hint={t("common.settings.reasonHint")} onChange={setReason} />
            {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
            <div className="flex gap-2">
              <AppButton type="submit" variant="primary" size="sm" disabled={pending || reason.trim() === ""}>
                {t("common.settings.save")}
              </AppButton>
              <AppButton variant="secondary" size="sm" disabled={pending} onClick={cancel}>
                {t("common.cancel")}
              </AppButton>
            </div>
          </>
        )}
      </form>
      {draft === null && requires !== undefined ? <BlockedState decision={requires} /> : null}
    </div>
  );
}

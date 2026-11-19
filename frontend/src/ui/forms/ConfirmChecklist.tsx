import { useState } from "react";
import { useTranslation } from "react-i18next";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../buttons/AppButton";
import { FORM_COMPACT_CONTROL_CLASS } from "../styles/formStyles";
import OptionLabel from "./OptionLabel";
import TextArea from "./TextArea";

export interface ChecklistOption {
  readonly id: string;
  readonly label: string;
}

/**
 * One bulk action (curation-ui.md CU-9; #100): offered with its count, then the exact list, all
 * chosen, to narrow and confirm, with a reason where it needs one. What runs is the confirmed list.
 */
export default function ConfirmChecklist({
  options,
  offer,
  confirm,
  reasonLabel,
  variant = "secondary",
  run,
}: {
  options: readonly ChecklistOption[];
  offer: (count: number) => string;
  confirm: (count: number) => string;
  /** The reason's label, when the action needs one; `null`: it needs none. */
  reasonLabel: string | null;
  variant?: "secondary" | "danger";
  run: (ids: readonly string[], reason: string) => Promise<void>;
}) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [chosen, setChosen] = useState<ReadonlySet<string>>(() => new Set(options.map((option) => option.id)));
  const [reason, setReason] = useState("");
  const running = useSubmission();
  const ids = options.filter((option) => chosen.has(option.id)).map((option) => option.id);
  if (!open) {
    return (
      <AppButton
        size="sm"
        variant={variant}
        onClick={() => {
          setOpen(true);
        }}
      >
        {offer(options.length)}
      </AppButton>
    );
  }
  return (
    <form
      className="app-card space-y-2 p-2 text-sm"
      onSubmit={(event) => {
        event.preventDefault();
        running.submit(async () => {
          await run(ids, reason.trim());
          setOpen(false);
        });
      }}
    >
      <ul className="max-h-60 space-y-1 overflow-y-auto">
        {options.map((option) => (
          <li key={option.id}>
            <OptionLabel>
              <input
                type="checkbox"
                checked={chosen.has(option.id)}
                onChange={(event) => {
                  const next = new Set(chosen);
                  if (event.target.checked) {
                    next.add(option.id);
                  } else {
                    next.delete(option.id);
                  }
                  setChosen(next);
                }}
              />
              <span>{option.label}</span>
            </OptionLabel>
          </li>
        ))}
      </ul>
      {reasonLabel !== null ? (
        <TextArea
          className={FORM_COMPACT_CONTROL_CLASS}
          rows={1}
          singleLine
          aria-label={reasonLabel}
          placeholder={reasonLabel}
          value={reason}
          maxLength={2000}
          onChange={(event) => {
            setReason(event.target.value);
          }}
        />
      ) : null}
      <div className="flex gap-2">
        <AppButton
          size="sm"
          type="submit"
          variant={variant}
          disabled={ids.length === 0 || (reasonLabel !== null && reason.trim() === "") || running.state.status === "submitting"}
        >
          {confirm(ids.length)}
        </AppButton>
        <AppButton
          size="sm"
          variant="ghost"
          onClick={() => {
            setOpen(false);
          }}
        >
          {t("common.cancel")}
        </AppButton>
      </div>
      {running.state.status === "failed" ? <ErrorNotice error={running.state.error} compact={true} /> : null}
    </form>
  );
}

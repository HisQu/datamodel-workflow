import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../buttons/AppButton";
import { FORM_COMPACT_CONTROL_CLASS } from "../styles/formStyles";
import Field from "./Field";

interface RenameInPlaceProps {
  /** The name as it is kept now; the field starts from it. */
  name: string;
  /** The field's label. */
  label: string;
  /** What the button that opens the field says. */
  renameLabel: string;
  /** What the button that keeps the typed name says. */
  saveLabel: string;
  maxLength?: number;
  /** Keeps the name as typed; the field closes once it resolves, and shows why if it fails. */
  save: (typed: string) => Promise<void>;
  /** Further actions beside Save and Cancel: `run` keeps one as Save does. */
  moreActions?: (run: (action: () => Promise<void>) => void, saving: boolean) => ReactNode;
  /** Runs once a kept name closed the field, after Save or a further action. */
  onKept?: () => void;
  /** The label for screen readers only, where the row already names the field. */
  labelHidden?: boolean;
  /** Shown before Rename while the field is closed, such as the name itself. */
  shown?: ReactNode;
}

/**
 * A name renamed where it is shown (F78, F82): Rename opens the field, Save keeps the typed
 * name, Cancel closes it unchanged. The caller's server checks the name and keeps it.
 */
export default function RenameInPlace(props: RenameInPlaceProps) {
  const { name, label, renameLabel, saveLabel, maxLength, save, moreActions, onKept, labelHidden, shown } = props;
  const { t } = useTranslation();
  const [editing, setEditing] = useState(false);
  const [typed, setTyped] = useState(name);
  const { state, submit } = useSubmission();
  const saving = state.status === "submitting";
  const run = (action: () => Promise<void>) => {
    submit(async () => {
      await action();
      setEditing(false);
      onKept?.();
    });
  };
  if (!editing) {
    const rename = (
      <AppButton
        type="button"
        variant="secondary"
        size="xs"
        onClick={() => {
          setTyped(name);
          setEditing(true);
        }}
      >
        {renameLabel}
      </AppButton>
    );
    if (shown === undefined) return rename;
    return (
      <div className="flex flex-wrap items-center gap-2">
        {shown}
        {rename}
      </div>
    );
  }
  return (
    <form
      className="space-y-2"
      onSubmit={(event) => {
        event.preventDefault();
        run(() => save(typed));
      }}
    >
      <Field label={label} labelHidden={labelHidden}>
        {(control) => (
          <input
            {...control}
            className={FORM_COMPACT_CONTROL_CLASS}
            value={typed}
            maxLength={maxLength}
            onChange={(event) => {
              setTyped(event.target.value);
            }}
          />
        )}
      </Field>
      {state.status === "failed" ? <ErrorNotice error={state.error} fieldLabel={label} compact /> : null}
      <div className="flex flex-wrap gap-2">
        <AppButton type="submit" variant="primary" size="xs" disabled={saving}>
          {saveLabel}
        </AppButton>
        <AppButton
          type="button"
          variant="secondary"
          size="xs"
          disabled={saving}
          onClick={() => {
            setEditing(false);
          }}
        >
          {t("common.cancel")}
        </AppButton>
        {moreActions?.(run, saving)}
      </div>
    </form>
  );
}

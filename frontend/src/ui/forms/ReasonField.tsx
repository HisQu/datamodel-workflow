import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { FORM_CONTROL_CLASS } from "../styles/formStyles";
import Field from "./Field";
import TextArea from "./TextArea";

/**
 * The reason a recorded change asks for (accounts.md ST-1, GS-4): the one field for it, in a
 * dialog or a settings form. Required; it grows with what is written.
 */
export default function ReasonField({
  value,
  hint,
  disabled = false,
  onChange,
}: {
  value: string;
  hint?: ReactNode;
  disabled?: boolean;
  onChange: (reason: string) => void;
}) {
  const { t } = useTranslation();
  return (
    <Field label={t("common.settings.reason")} hint={hint}>
      {(control) => (
        <TextArea
          {...control}
          className={FORM_CONTROL_CLASS}
          rows={2}
          value={value}
          required
          disabled={disabled}
          onChange={(event) => {
            onChange(event.target.value);
          }}
        />
      )}
    </Field>
  );
}

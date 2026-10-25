import { useState } from "react";
import { useTranslation } from "react-i18next";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { readableJsonText } from "../../../shared/formatting/readableJson";

/** Content of a schema without a table editor: JSON, taken over only while it parses. */
export default function JsonContentEditor({ value, onChange }: { value: unknown; onChange: (value: unknown) => void }) {
  const { t } = useTranslation();
  const [text, setText] = useState(() => readableJsonText(value));
  const [invalid, setInvalid] = useState(false);
  return (
    <div className="space-y-1">
      <textarea
        className={`${FORM_COMPACT_CONTROL_CLASS} font-mono text-xs`}
        rows={14}
        aria-label={t("authoring.artifact.json")}
        aria-invalid={invalid}
        value={text}
        onChange={(event) => {
          setText(event.target.value);
          try {
            onChange(JSON.parse(event.target.value));
            setInvalid(false);
          } catch {
            setInvalid(true);
          }
        }}
      />
      {invalid ? <p className="app-error-text text-xs">{t("authoring.artifact.jsonInvalid")}</p> : null}
    </div>
  );
}

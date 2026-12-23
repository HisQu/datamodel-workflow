import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import FieldGroup from "../../../ui/forms/FieldGroup";
import TextArea from "../../../ui/forms/TextArea";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";

/** A list of texts, one box each, with its line breaks: a label's examples and linked terms, a question's tags. */
export default function StringValues({
  title,
  values,
  maximum,
  maximumLength,
  onChange,
}: {
  title: string;
  values: readonly string[];
  maximum: number;
  maximumLength?: number;
  onChange: (values: string[]) => void;
}) {
  const { t } = useTranslation();
  return (
    <FieldGroup legend={title} className="space-y-1">
      {values.map((value, index) => (
        <div key={index} className="flex items-start gap-2">
          <TextArea
            className={`${FORM_COMPACT_CONTROL_CLASS} min-w-0 flex-1`}
            aria-label={`${title} ${index + 1}`}
            rows={1}
            maxLength={maximumLength}
            value={value}
            onChange={(event) => {
              onChange(values.map((entry, at) => (at === index ? event.target.value : entry)));
            }}
          />
          <AppButton
            variant="ghost"
            size="xs"
            aria-label={t("authoring.labelList.removeValue", { name: title, position: index + 1 })}
            onClick={() => {
              onChange(values.filter((_, at) => at !== index));
            }}
          >
            {t("authoring.labelList.remove")}
          </AppButton>
        </div>
      ))}
      <AppButton
        variant="secondary"
        size="xs"
        disabled={values.length >= maximum}
        onClick={() => {
          onChange([...values, ""]);
        }}
      >
        {t("authoring.labelList.addValue", { name: title })}
      </AppButton>
    </FieldGroup>
  );
}

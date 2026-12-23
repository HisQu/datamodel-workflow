import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import BilingualColumns from "../draft/BilingualColumns";
import { formLanguages } from "../draft/bilingualTexts";
import FieldProblems from "../draft/FieldProblems";
import type { DefinitionCheck } from "../draft/useDefinitionCheck";
import MarkdownField from "../../../ui/forms/MarkdownField";
import Field from "../../../ui/forms/Field";
import FieldGroup from "../../../ui/forms/FieldGroup";
import TextArea from "../../../ui/forms/TextArea";
import { labelColumn, withLabelColumn, type Label, type LabelRow } from "./labelListDraft";

export default function LabelFields({
  row,
  index,
  count,
  check,
  onChange,
  onMove,
  onRemove,
}: {
  row: LabelRow;
  index: number;
  count: number;
  check: DefinitionCheck;
  onChange: (row: LabelRow) => void;
  onMove: (offset: number) => void;
  onRemove: () => void;
}) {
  const { t, i18n } = useTranslation();
  const { label } = row;
  const languages = formLanguages(i18n.resolvedLanguage);
  const write = (changed: Partial<Label>) => {
    onChange({ ...row, label: { ...label, ...changed } });
  };
  return (
    <FieldGroup legend={t("authoring.labelList.label", { position: index + 1 })} className="app-card space-y-2 p-3">
      <div className="flex flex-wrap gap-2">
        <AppButton
          variant="ghost"
          size="xs"
          disabled={index === 0}
          onClick={() => {
            onMove(-1);
          }}
        >
          {t("authoring.labelList.moveUp")}
        </AppButton>
        <AppButton
          variant="ghost"
          size="xs"
          disabled={index === count - 1}
          onClick={() => {
            onMove(1);
          }}
        >
          {t("authoring.labelList.moveDown")}
        </AppButton>
        <AppButton variant="ghost" size="xs" onClick={onRemove}>
          {t("authoring.labelList.removeLabel")}
        </AppButton>
      </div>
      <Field
        label={t("authoring.labelList.fields.key")}
        errors={<FieldProblems check={check} path={`labels.${index}.key`} />}
      >
        {(control) => (
          <input
            {...control}
            className={FORM_COMPACT_CONTROL_CLASS}
            maxLength={63}
            value={label.key}
            onChange={(event) => {
              write({ key: event.target.value });
            }}
          />
        )}
      </Field>
      {(["name", "description", "guidelines"] as const).map((field) => (
        <div key={field}>
          <BilingualColumns languages={languages}>
            {(language, languageName) => {
              const named = t("authoring.bilingual.field", {
                field: t(`authoring.labelList.fields.${field}`),
                language: languageName,
              });
              const text = {
                lang: language,
                value: labelColumn(row, language, field),
                // Blank, its readers get the label's own text.
                placeholder: language === "en" ? undefined : label[field],
              };
              const change = (value: string) => {
                onChange(withLabelColumn(row, language, field, value));
              };
              return field === "guidelines" ? (
                <MarkdownField label={named} rows={4} {...text} onChange={change} />
              ) : (
                <Field label={named}>
                  {(control) =>
                    field === "description" ? (
                      <TextArea
                        {...control}
                        {...text}
                        className={FORM_COMPACT_CONTROL_CLASS}
                        rows={3}
                        maxLength={20000}
                        onChange={(event) => {
                          change(event.target.value);
                        }}
                      />
                    ) : (
                      <input
                        {...control}
                        {...text}
                        className={FORM_COMPACT_CONTROL_CLASS}
                        maxLength={200}
                        onChange={(event) => {
                          change(event.target.value);
                        }}
                      />
                    )
                  }
                </Field>
              );
            }}
          </BilingualColumns>
          <FieldProblems check={check} path={`labels.${index}.${field}`} />
        </div>
      ))}
      <StringValues
        title={t("authoring.labelList.fields.examples")}
        values={label.examples}
        maximum={200}
        maximumLength={2000}
        onChange={(examples) => {
          write({ examples });
        }}
      />
      <FieldProblems check={check} path={`labels.${index}.examples`} />
      <StringValues
        title={t("authoring.labelList.fields.ontology_terms")}
        values={label.ontology_terms}
        maximum={50}
        onChange={(ontology_terms) => {
          write({ ontology_terms });
        }}
      />
      <FieldProblems check={check} path={`labels.${index}.ontology_terms`} />
    </FieldGroup>
  );
}

/** Separate values preserve multiline examples and every linked term on an edit round trip. */
function StringValues({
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

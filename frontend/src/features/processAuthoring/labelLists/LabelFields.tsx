import { useTranslation } from "react-i18next";
import type { LabelListContent } from "../../../api/content/authoring/processContentDecoders";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import FieldProblems from "../draft/FieldProblems";
import type { DefinitionCheck } from "../draft/useDefinitionCheck";
import MarkdownField from "../shared/MarkdownField";

type Label = LabelListContent["labels"][number];

export default function LabelFields({ label, index, count, check, onChange, onMove, onRemove }: {
  label: Label;
  index: number;
  count: number;
  check: DefinitionCheck;
  onChange: (label: Label) => void;
  onMove: (offset: number) => void;
  onRemove: () => void;
}) {
  const { t } = useTranslation();
  return (
    <fieldset className="app-card space-y-2 p-3">
      <legend className="app-title text-sm font-semibold">{t("authoring.labelList.label", { position: index + 1 })}</legend>
      <div className="flex flex-wrap gap-2">
        <AppButton variant="ghost" size="xs" disabled={index === 0} onClick={() => { onMove(-1); }}>{t("authoring.labelList.moveUp")}</AppButton>
        <AppButton variant="ghost" size="xs" disabled={index === count - 1} onClick={() => { onMove(1); }}>{t("authoring.labelList.moveDown")}</AppButton>
        <AppButton variant="ghost" size="xs" onClick={onRemove}>{t("authoring.labelList.removeLabel")}</AppButton>
      </div>
      {(["key", "name", "description"] as const).map((field) => (
        <div key={field}>
          <label className="block space-y-1 text-sm">
            <span className="app-label">{t(`authoring.labelList.fields.${field}`)}</span>
            {field === "description" ? (
              <textarea className={FORM_COMPACT_CONTROL_CLASS} rows={3} maxLength={20000} value={label[field]} onChange={(event) => { onChange({ ...label, [field]: event.target.value }); }} />
            ) : (
              <input className={FORM_COMPACT_CONTROL_CLASS} maxLength={field === "key" ? 63 : 200} value={label[field]} onChange={(event) => { onChange({ ...label, [field]: event.target.value }); }} />
            )}
          </label>
          <FieldProblems check={check} path={`labels.${index}.${field}`} />
        </div>
      ))}
      <p className="app-label text-sm">{t("authoring.labelList.fields.guidelines")}</p>
      <MarkdownField label={t("authoring.labelList.fields.guidelines")} value={label.guidelines} rows={4} onChange={(guidelines) => { onChange({ ...label, guidelines }); }} />
      <FieldProblems check={check} path={`labels.${index}.guidelines`} />
      <StringValues title={t("authoring.labelList.fields.examples")} values={label.examples} maximum={200} maximumLength={2000} onChange={(examples) => { onChange({ ...label, examples }); }} />
      <FieldProblems check={check} path={`labels.${index}.examples`} />
      <StringValues title={t("authoring.labelList.fields.ontology_terms")} values={label.ontology_terms} maximum={50} onChange={(ontology_terms) => { onChange({ ...label, ontology_terms }); }} />
      <FieldProblems check={check} path={`labels.${index}.ontology_terms`} />
    </fieldset>
  );
}

/** Separate values preserve multiline examples and every linked term on an edit round trip. */
function StringValues({ title, values, maximum, maximumLength, onChange }: { title: string; values: readonly string[]; maximum: number; maximumLength?: number; onChange: (values: string[]) => void }) {
  const { t } = useTranslation();
  return (
    <fieldset className="space-y-1">
      <legend className="app-label text-sm">{title}</legend>
      {values.map((value, index) => (
        <div key={index} className="flex items-start gap-2">
          <textarea className={FORM_COMPACT_CONTROL_CLASS} aria-label={`${title} ${index + 1}`} rows={2} maxLength={maximumLength} value={value} onChange={(event) => { onChange(values.map((entry, at) => at === index ? event.target.value : entry)); }} />
          <AppButton variant="ghost" size="xs" aria-label={t("authoring.labelList.removeValue", { name: title, position: index + 1 })} onClick={() => { onChange(values.filter((_, at) => at !== index)); }}>{t("authoring.labelList.remove")}</AppButton>
        </div>
      ))}
      <AppButton variant="secondary" size="xs" disabled={values.length >= maximum} onClick={() => { onChange([...values, ""]); }}>{t("authoring.labelList.addValue", { name: title })}</AppButton>
    </fieldset>
  );
}

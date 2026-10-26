import { useTranslation } from "react-i18next";
import type { UpdatePolicy } from "../../../api/content/hostingApi";
import Field from "../../../ui/forms/Field";
import { FORM_CONTROL_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";

export function SetupText({ label, value, onChange, required = true, placeholder, pattern }: { label: string; value: string; onChange: (value: string) => void; required?: boolean; placeholder?: string; pattern?: string }) {
  return <Field label={label}>{(control) => <input {...control} className={FORM_CONTROL_CLASS} required={required} value={value} placeholder={placeholder} pattern={pattern} onChange={(event) => { onChange(event.target.value); }} />}</Field>;
}
export function PolicyField({ value, onChange }: { value: UpdatePolicy; onChange: (value: UpdatePolicy) => void }) {
  const { t } = useTranslation();
  return <Field label={t("sources.connections.policy")}>{(control) => <select {...control} className={FORM_SELECT_CLASS} value={value} onChange={(event) => { onChange(event.target.value === "automatic" ? "automatic" : "on_demand"); }}>
    <option value="automatic">{t("sources.connections.policies.automatic")}</option><option value="on_demand">{t("sources.connections.policies.on_demand")}</option>
  </select>}</Field>;
}

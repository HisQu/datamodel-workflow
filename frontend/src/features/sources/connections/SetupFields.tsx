import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { UpdatePolicy } from "../../../api/content/hostingApi";
import { FORM_CONTROL_CLASS, FORM_LABEL_WITH_SPACING_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";

export function SetupField({ label, children }: { label: string; children: ReactNode }) {
  return <label className="block text-sm"><span className={FORM_LABEL_WITH_SPACING_CLASS}>{label}</span>{children}</label>;
}
export function SetupText({ label, value, onChange, required = true, placeholder, pattern }: { label: string; value: string; onChange: (value: string) => void; required?: boolean; placeholder?: string; pattern?: string }) {
  return <SetupField label={label}><input className={FORM_CONTROL_CLASS} required={required} value={value} placeholder={placeholder} pattern={pattern} onChange={(event) => { onChange(event.target.value); }} /></SetupField>;
}
export function PolicyField({ value, onChange }: { value: UpdatePolicy; onChange: (value: UpdatePolicy) => void }) {
  const { t } = useTranslation();
  return <SetupField label={t("sources.connections.policy")}><select className={FORM_SELECT_CLASS} value={value} onChange={(event) => { onChange(event.target.value === "automatic" ? "automatic" : "on_demand"); }}>
    <option value="automatic">{t("sources.connections.policies.automatic")}</option><option value="on_demand">{t("sources.connections.policies.on_demand")}</option>
  </select></SetupField>;
}

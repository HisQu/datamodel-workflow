import type { TFunction } from "i18next";

/** A tool setting's value as the reader's language says it: yes or no for a boolean, the value as written otherwise. */
export function settingValueText(value: string | number | boolean, t: TFunction): string {
  return typeof value === "boolean"
    ? t(value ? "authoring.toolPage.settingYes" : "authoring.toolPage.settingNo")
    : String(value);
}

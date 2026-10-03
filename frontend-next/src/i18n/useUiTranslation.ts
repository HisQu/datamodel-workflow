import { useTranslation } from "react-i18next";
import { i18n } from "./index";

export function useUiTranslation() {
  const translation = useTranslation("common", { i18n });
  const t = (key: string, options?: Record<string, unknown>): string =>
    String(translation.t(key, { ...options, returnObjects: false }));
  return { t, language: translation.i18n.resolvedLanguage ?? "en" };
}

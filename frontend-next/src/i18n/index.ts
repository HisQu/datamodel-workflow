import { createInstance } from "i18next";
import { initReactI18next } from "react-i18next";
import de from "./locales/de/common.json";
import en from "./locales/en/common.json";

export type UiLanguage = "en" | "de";

export function uiLanguage(value: string): UiLanguage {
  return value.toLowerCase().split("-")[0] === "de" ? "de" : "en";
}

/** The shell imports this module once and synchronizes its URL language choice. */
export const i18n = createInstance();
void i18n.use(initReactI18next).init({
  resources: { en: { common: en }, de: { common: de } },
  lng: "en",
  fallbackLng: "en",
  supportedLngs: ["en", "de"],
  defaultNS: "common",
  ns: ["common"],
  initImmediate: false,
  returnNull: false,
  interpolation: { escapeValue: false },
});

export function setUiLanguage(value: string) {
  return i18n.changeLanguage(uiLanguage(value));
}

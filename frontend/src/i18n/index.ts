import i18n from "i18next";
import LanguageDetector from "i18next-browser-languagedetector";
import { initReactI18next } from "react-i18next";

import { ENGLISH, GERMAN } from "./localeResources";

export const SUPPORTED_LANGUAGES = ["en", "de"] as const;

/** Where the chosen language is kept in the browser. */
export const LANGUAGE_STORAGE_KEY = "i18nextLng";

// English is the fallback: a key missing in German then shows English text, never the raw
// key (UX-23). Both locales hold the same keys; `locales.test.ts` checks that.
void i18n
  .use(LanguageDetector)
  .use(initReactI18next)
  .init({
    resources: {
      de: { common: GERMAN },
      en: { common: ENGLISH },
    },
    fallbackLng: "en",
    supportedLngs: SUPPORTED_LANGUAGES,
    nonExplicitSupportedLngs: true,
    defaultNS: "common",
    ns: ["common"],
    interpolation: { escapeValue: false },
    detection: {
      order: ["querystring", "localStorage", "navigator"],
      caches: ["localStorage"],
      lookupLocalStorage: LANGUAGE_STORAGE_KEY,
    },
  });

export default i18n;

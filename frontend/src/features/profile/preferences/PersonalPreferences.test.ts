import { createInstance } from "i18next";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { I18nextProvider } from "react-i18next";
import { expect, it, vi } from "vitest";
import { DEFAULT_USER_PREFERENCES } from "../../../api/userPreferencesApi";
import en from "../../../i18n/locales/en/profile.json";
import de from "../../../i18n/locales/de/profile.json";
import PersonalPreferences from "./PersonalPreferences";

vi.mock("../../../session/sessionContext", () => ({ useSession: () => ({ session: { status: "signedOut" } }) }));
vi.mock("../../../ui/controls/LanguageThemeControls", () => ({ default: () => null }));
vi.mock("./userPreferences", () => ({
  useUserPreferences: () => ({ preferences: DEFAULT_USER_PREFERENCES, saving: false, status: "loaded", error: null }),
}));

it.each([
  ["en", en, "Agents may save memories", ["Ask me first", "Keep at once", "May not save"]],
  ["de", de, "Agenten dürfen Erinnerungen speichern", ["Erst mich fragen", "Sofort behalten", "Dürfen nicht speichern"]],
] as const)("D-4: one personal control names all agent choices in %s, initially off", async (language, profile, label, choices) => {
  const i18n = createInstance();
  await i18n.init({ lng: language, resources: { [language]: { translation: { profile } } } });
  const html = renderToStaticMarkup(createElement(I18nextProvider, { i18n }, createElement(PersonalPreferences)));
  const control = html.match(new RegExp(`<select[^>]*aria-label="${label}"[^>]*>(.*?)</select>`))?.[1];
  expect(control).toBeDefined();
  expect(control?.match(/<option\b/g)).toHaveLength(3);
  for (const choice of choices) expect(control).toContain(`>${choice}</option>`);
  expect(control).toContain('<option value="off" selected="">');
});

// Spec: Johannes, 5 Nov 17:51: Content opens sits next to Help opens, uses the same choice
// words, and initially selects a new tab; it is a separate account preference.
it.each([
  ["en", en, "Content opens", "Help opens", "In a new tab", "In place of the page"],
  ["de", de, "Inhalte öffnen sich", "Hilfe öffnet sich", "In einem neuen Tab", "Anstelle der Seite"],
] as const)("offers the content-opening account row in %s", async (language, profile, label, help, newTab, samePage) => {
  const i18n = createInstance();
  await i18n.init({ lng: language, resources: { [language]: { translation: { profile } } } });
  const html = renderToStaticMarkup(createElement(I18nextProvider, { i18n }, createElement(PersonalPreferences)));
  const control = html.match(new RegExp(`<select[^>]*aria-label="${label}"[^>]*>(.*?)</select>`))?.[1];
  expect(control).toContain(`<option value="newTab" selected="">${newTab}</option>`);
  expect(control).toContain(`>${samePage}</option>`);
  expect(html.indexOf(`aria-label="${label}"`)).toBeGreaterThan(html.indexOf(`aria-label="${help}"`));
});

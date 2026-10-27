// @vitest-environment happy-dom
import { describe, expect, it } from "vitest";
import i18n, { LANGUAGE_STORAGE_KEY } from ".";

// Spec: web-app.md WA-6: a help tab follows the app's language, also when it changes in another tab.
describe("the language across tabs", () => {
  it("shows a language chosen in another tab, and the page says it", async () => {
    await i18n.changeLanguage("en");
    window.dispatchEvent(new StorageEvent("storage", { key: LANGUAGE_STORAGE_KEY, newValue: "de" }));
    await Promise.resolve();
    expect(i18n.resolvedLanguage).toBe("de");
    expect(document.documentElement.lang).toBe("de");
    await i18n.changeLanguage("en");
  });
});

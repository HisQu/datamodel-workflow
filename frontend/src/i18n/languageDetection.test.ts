// @vitest-environment happy-dom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LANGUAGE_STORAGE_KEY } from ".";

// Spec: P8, Johannes 27 Oct: German browsers default to German; a user's choice wins.
// Provisional 5 Nov decision: ignore the old automatically populated i18nextLng key.
beforeEach(() => {
  vi.resetModules();
  window.localStorage.clear();
  window.history.replaceState(null, "", "/");
  vi.spyOn(window.navigator, "languages", "get").mockReturnValue(["de-DE", "en"]);
  vi.spyOn(window.navigator, "language", "get").mockReturnValue("de-DE");
});

afterEach(() => { vi.restoreAllMocks(); });

describe("the initial app language, also before sign-in", () => {
  it.each([
    { name: "a fresh German browser", choice: null, legacy: null, language: "de", signIn: "Anmelden", guide: "Anleitung" },
    { name: "an explicit English choice", choice: "en", legacy: null, language: "en", signIn: "Sign in", guide: "Guide" },
    { name: "a legacy automatic English value", choice: null, legacy: "en", language: "de", signIn: "Anmelden", guide: "Anleitung" },
  ])("uses the right language with $name", async ({ choice, legacy, language, signIn, guide }) => {
    if (choice !== null) window.localStorage.setItem(LANGUAGE_STORAGE_KEY, choice);
    if (legacy !== null) window.localStorage.setItem("i18nextLng", legacy);
    const { default: i18n } = await import(".");

    expect(i18n.t("landing.cta.action")).toBe(signIn);
    expect(i18n.t("login.submit")).toBe(signIn);
    expect(i18n.t("app.guide")).toBe(guide);
    expect(document.documentElement.lang).toBe(language);
  });
});

// @vitest-environment happy-dom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LANGUAGE_STORAGE_KEY } from ".";

// Spec: P8, Johannes 27 Oct: German browsers default to German; a user's choice wins.
// The 5 Nov decision (PRV-094): ignore the old automatically populated i18nextLng key.
beforeEach(() => {
  vi.resetModules();
  window.localStorage.clear();
  window.history.replaceState(null, "", "/");
  vi.spyOn(window.navigator, "languages", "get").mockReturnValue(["de-DE", "en"]);
  vi.spyOn(window.navigator, "language", "get").mockReturnValue("de-DE");
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the initial app language, also before sign-in", () => {
  it.each([
    {
      name: "a fresh German browser",
      choice: null,
      legacy: null,
      language: "de",
      signIn: "Anmelden",
      guide: "Anleitung",
    },
    {
      name: "an explicit English choice",
      choice: "en",
      legacy: null,
      language: "en",
      signIn: "Sign in",
      guide: "Guide",
    },
    {
      name: "a legacy automatic English value",
      choice: null,
      legacy: "en",
      language: "de",
      signIn: "Anmelden",
      guide: "Anleitung",
    },
  ])("uses the right language with $name", async ({ choice, legacy, language, signIn, guide }) => {
    if (choice !== null) window.localStorage.setItem(LANGUAGE_STORAGE_KEY, choice);
    if (legacy !== null) window.localStorage.setItem("i18nextLng", legacy);
    const { default: i18n } = await import(".");

    expect(i18n.t("landing.cta.action")).toBe(signIn);
    expect(i18n.t("login.submit")).toBe(signIn);
    expect(i18n.t("app.guide")).toBe(guide);
    expect(document.documentElement.lang).toBe(language);
    expect(window.localStorage.getItem("i18nextLng")).toBe(legacy);
  });

  it("follows browser language order without turning detection into a saved choice", async () => {
    vi.spyOn(window.navigator, "languages", "get").mockReturnValue(["en-US", "de-DE"]);
    const { default: firstVisit } = await import(".");
    expect(firstVisit.t("login.submit")).toBe("Sign in");

    vi.spyOn(window.navigator, "languages", "get").mockReturnValue(["de-DE", "en-US"]);
    vi.resetModules();
    const { default: nextVisit } = await import(".");
    expect(nextVisit.t("login.submit")).toBe("Anmelden");
    expect(window.localStorage.getItem(LANGUAGE_STORAGE_KEY)).toBeNull();
  });

  it("lets a query override the saved choice", async () => {
    window.localStorage.setItem(LANGUAGE_STORAGE_KEY, "en");
    window.history.replaceState(null, "", "/login?lng=de");
    const { default: i18n } = await import(".");
    expect(i18n.t("login.submit")).toBe("Anmelden");
    expect(window.localStorage.getItem(LANGUAGE_STORAGE_KEY)).toBe("en");
  });

  it("keeps an explicitly chosen English language on the next visit", async () => {
    const { default: i18n, chooseLanguage } = await import(".");
    expect(i18n.t("login.submit")).toBe("Anmelden");
    await chooseLanguage("en");
    expect(i18n.t("login.submit")).toBe("Sign in");

    vi.resetModules();
    const { default: nextVisit } = await import(".");
    expect(nextVisit.t("login.submit")).toBe("Sign in");
  });
});

import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { i18n, setUiLanguage, uiLanguage } from "./index";
import { UiI18nProvider } from "./I18nProvider";
import { useUiTranslation } from "./useUiTranslation";
import de from "./locales/de/common.json";
import en from "./locales/en/common.json";

afterEach(async () => { cleanup(); await setUiLanguage("en"); });

test("viewer resources stay limited to the ported UI and preserve UTF-8 labels", async () => {
  for (const locale of [en, de]) {
    expect(Object.keys(locale)).toEqual(["common", "modelReview", "ontologyViewer", "ontologyReview", "threads", "publication", "modelMerge"]);
    expect(Object.keys(locale.modelMerge)).toEqual([
      "title", "originalReport", "originalSnippet", "decisions", "preview", "previewing", "unchecked",
      "stale", "previewResult", "draftReady", "conflicts", "decisionPatch", "aboxChanges", "aboxSkipped",
      "authoredProposal", "useHint", "useProposal",
    ]);
    expect(JSON.stringify(locale)).not.toMatch(/[\u00C3\u00C2\u00E2\uFFFD]/);
  }
  await setUiLanguage("de-DE");
  expect(i18n.t("ontologyViewer.expandEntity", { name: "Person" })).toBe("Person aufklappen");
  expect(i18n.t("modelMerge.aboxChanges", { triples: 2, subjects: 1 })).toBe("Die ABox-Transformation entfernte 2 Tripel und 1 Subjekte.");
  expect(uiLanguage("EN-US")).toBe("en");
  expect(uiLanguage("fr")).toBe("en");
});

test("the shared hook reacts to the shell's language change and interpolates names", async () => {
  function Labels() {
    const { t } = useUiTranslation();
    return <p>{t("ontologyViewer.title")} / {t("ontologyViewer.expandEntity", { name: "Person" })} / {t("modelMerge.useProposal")}</p>;
  }
  render(<UiI18nProvider><Labels /></UiI18nProvider>);
  expect(screen.getByText("Ontology viewer / Expand Person / Use proposal")).toBeVisible();
  await act(async () => { await setUiLanguage("de"); });
  expect(screen.getByText("Ontologie-Viewer / Person aufklappen / Vorschlag verwenden")).toBeVisible();
  expect(i18n.t("common.loading")).toBe(de.common.loading);
  await act(async () => { await setUiLanguage("fr"); });
  expect(i18n.t("common.loading")).toBe(en.common.loading);
});

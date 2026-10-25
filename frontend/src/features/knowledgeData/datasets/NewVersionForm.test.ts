// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { createDatasetVersion } from "../../../api/knowledgeData/knowledgeDataApi";
import NewVersionForm from "./NewVersionForm";
const choices = vi.hoisted(() => [
  { source: "old#9", statements: 1, defaultIncluded: false, replaces: [] },
  { source: "new#3", statements: 1, defaultIncluded: true, replaces: ["old#9"] },
]);
vi.mock("../../../api/knowledgeData/knowledgeDataApi", () => ({ listExtractions: vi.fn(() => Promise.resolve(choices)), createDatasetVersion: vi.fn() }));
vi.mock("./acceptedResults", () => ({ loadAcceptedChoices: vi.fn(() => Promise.resolve(choices)) }));
it("selects and submits only the current accepted head by default", async () => {
  // Spec: M3-9-C14: opening the form must not publish both old and corrected values.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  try {
    await act(async () => { await Promise.resolve(); root.render(createElement(NewVersionForm, {
      dataset: { datasetId: "dataset", iri: "urn:fictional", projectId: "project", metadata: { title: "Fictional", description: "", licence: "CC0", keywords: [] }, createdBy: "curator", createdAt: "2026-10-25", latestVersion: 2, versions: [] }, onCreated: vi.fn(),
    })); });
    expect([...host.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')].map((input) => input.checked)).toEqual([false, true]);
    expect(host.textContent).toContain("Replaces earlier result: old#9");
    await act(async () => { await Promise.resolve(); host.querySelector("button")?.click(); });
    expect(createDatasetVersion).toHaveBeenCalledWith("dataset", ["new#3"], 2);
  } finally { await act(async () => { await Promise.resolve(); root.unmount(); }); host.remove(); }
});

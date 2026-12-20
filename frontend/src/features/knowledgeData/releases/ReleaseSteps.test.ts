// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { dataModelRelation, type ReleaseContext } from "./releaseContext";
import { WhatStep } from "./ReleaseSteps";

vi.mock("../../versions", async (original) => ({
  ...(await original()),
  ContentVersionName: ({ reference }: { reference: string }) => createElement("span", null, `Version ${reference}`),
}));

type DataModelChange = ReleaseContext["versions"][number];

/** Two content versions that changed the data model, newest first, as `listDataModelChanges` gives them. */
const change = (commit: string, version: string): DataModelChange => ({
  commit,
  label: {
    itemId: null,
    version,
    reference: `content@${commit}`,
    changeLine: "",
    bump: null,
    reasons: [],
    confirmed: true,
    labelledAt: "2026-11-01T10:00:00Z",
  },
});
const versions = [change("c120", "1.2.0"), change("c110", "1.1.0")];

it("says how the chosen content version's data model stands to the current content version", () => {
  // Spec: the orchestrator, 16 Nov: "Newest · Project content 1.2.0" beside the Data model page's
  // "Latest · 1.3.0" read as a contradiction. A later version that changed no module or shapes
  // has the chosen one's data model (K-12); an older choice has an earlier data model.
  expect(dataModelRelation(versions, "c120", "c120")).toBe("current");
  expect(dataModelRelation(versions, "c120", "c130")).toBe("sameDataModel");
  expect(dataModelRelation(versions, "c110", "c130")).toBe("earlierDataModel");
  expect(dataModelRelation(versions, "c120", null)).toBeNull();
});

it("names the offered version the latest data model change, not the newest, and names the current one", async () => {
  // Spec: as above; the step names the choice for what it is and shows the current version beside it.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  for (const language of ["en", "de"]) {
    await i18n.changeLanguage(language);
    const host = document.createElement("div");
    const root = createRoot(host);
    try {
      const draft = {
        modelVersion: "c120",
        overrides: new Map(),
        title: "",
        licence: "",
        description: "",
        toResearchSpace: true,
      };
      await act(async () => {
        root.render(
          createElement(WhatStep, {
            projectId: "fictional-project",
            draft,
            onChange: () => undefined,
            versions,
            current: "c130",
            choices: [],
            summaries: new Map(),
          }),
        );
        await Promise.resolve();
      });
      const first = host.querySelector("option")?.textContent ?? "";
      expect(first.startsWith(i18n.t("data.release.latestChange"))).toBe(true);
      expect(first).not.toContain(i18n.t("threads.prepare.run.newest"));
      expect(host.textContent).toContain(`${i18n.t("data.release.currentVersion")} Version c130`);
      expect(host.textContent).toContain(i18n.t("data.release.relation.sameDataModel"));
    } finally {
      await act(async () => {
        root.unmount();
        await Promise.resolve();
      });
    }
  }
  await i18n.changeLanguage("en");
});

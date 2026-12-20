// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { READ_THROUGH, SourceDocumentContext } from "../../sources";
import type { RunlessItem } from "./runlessWaiting";
import WaitingItemRow from "./WaitingItemRow";

vi.mock("../../../api/content/sourcesApi", () => ({ readSourceDocument: () => new Promise<never>(() => undefined) }));

// Spec: Johannes, 5 Nov 08:44: "ok but if its no run it shoudn'T have the look of a run". The orchestrator, 08:45: a row
// that isn't a Run names what it is where a Run's name would sit, its title after it, with no Run state badge and no Run
// actions, in the review and result cards' existing look. Fictional data only.
async function shown(language: string, item: RunlessItem): Promise<HTMLElement> {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage(language);
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(
            SourceDocumentContext.Provider,
            { value: READ_THROUGH },
            createElement("ul", null, createElement(WaitingItemRow, { item })),
          ),
        ),
      ),
    );
    await Promise.resolve();
  });
  return container;
}

const changeSet: RunlessItem = {
  kind: "changeSet",
  key: "cs-1",
  title: "Fictional questions",
  document: null,
  href: "/reviews/cs-1",
  at: "2026-11-05T07:00:00Z",
};
const result: RunlessItem = {
  kind: "knowledgeData",
  key: "run-1#4",
  title: null,
  document: "fictional-doc@0123",
  href: "/extractions/run-1/4",
  at: "2026-11-05T07:00:00Z",
};

it.each([
  ["de", changeSet, "Änderungssatz", "Fictional questions"],
  ["en", changeSet, "Change set", "Fictional questions"],
  ["de", result, "Wissensdaten", "Dokument"],
  ["en", result, "Knowledge data", "Document"],
] as const)(
  "names what a row that isn't a Run is, then its title, with no Run state (%s, %s)",
  async (language, item, kind, title) => {
    const row = await shown(language, item);
    const heading = row.querySelector("a > span")?.textContent ?? "";
    expect(heading.startsWith(kind)).toBe(true);
    expect(heading).toContain(title);
    expect(row.textContent).not.toContain(i18n.t("threads.status.input.label"));
    expect(row.querySelector("a")?.classList.contains("app-inbox-row")).toBe(true);
    expect(row.querySelectorAll("button")).toHaveLength(0);
  },
);

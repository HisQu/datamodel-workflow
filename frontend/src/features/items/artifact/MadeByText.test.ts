// @vitest-environment happy-dom
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { ItemMadeBy } from "../../../api/content/authoring/processAuthoringApi";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import MadeByText from "./MadeByText";

vi.mock("../ItemReferenceName", () => ({ default: () => "Build the guide" }));

const RUN = "0192f0e2-cccc-7000-8000-000000000001";
const made = (facts: Partial<ItemMadeBy>): ItemMadeBy => ({
  changeSetId: "change-1",
  thread: null,
  workflow: null,
  originEntries: [],
  ...facts,
});

// Spec: AU-5 and processes.md P-13: an artifact's page says who or what made a version. A recorded Run is that answer,
// with or without its Workflow, so "by a person" stands only where no Run is recorded.
it.each<[string, ItemMadeBy | null, string[], string[]]>([
  [
    "a run of a Workflow",
    made({ workflow: "maker@1", thread: RUN, originEntries: [`${RUN}#7`] }),
    ["Change set", "made by the process schema Build the guide", "Run entry 7"],
    ["Änderungssatz", "gemacht vom Prozessschema Build the guide", "Durchlauf-Eintrag 7"],
  ],
  [
    "a Run without a Workflow, by its entry",
    made({ thread: RUN, originEntries: [`${RUN}#7`] }),
    ["Change set", "Run entry 7"],
    ["Änderungssatz", "Durchlauf-Eintrag 7"],
  ],
  ["a Run without a Workflow", made({ thread: RUN }), ["Change set", "Run"], ["Änderungssatz", "Durchlauf"]],
  [
    "a change set without a Run",
    made({}),
    ["Change set", "made by a person"],
    ["Änderungssatz", "von einer Person gemacht"],
  ],
])("names what made a version: %s", async (_maker, madeBy, english, german) => {
  for (const [language, words] of [
    ["en", english],
    ["de", german],
  ] as const) {
    await i18n.changeLanguage(language);
    const shown = document.createElement("div");
    const text = createElement(MadeByText, { madeBy });
    shown.innerHTML = renderToStaticMarkup(withWorkspace(createElement(MemoryRouter, null, text)));
    expect([...(shown.querySelector("p")?.children ?? [])].map((part) => part.textContent)).toEqual(words);
  }
});

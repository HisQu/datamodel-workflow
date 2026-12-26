// @vitest-environment happy-dom
// Spec: IM-RULES: a control names what it does. The lists end at the server's page (50): a change set an address chose
// past it is named as the others are, and one that takes no change here is never shown as open. Fictional.
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it, vi } from "vitest";
import { readChangeSet } from "../../api/content/changeSetsApi";
import { parseProblemDetails } from "../../api/http/problemDetails";
import type { ChangeSetSummary } from "../../api/content/reviewDecoders";
import { UiErrorException, type UiError } from "../../errors/uiError";
import ChangeSetPicker from "./ChangeSetPicker";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../session/sessionContext", () => ({ useSession: () => ({ session: { status: "signedOut" } }) }));
vi.mock("../../projects/projectContext", () => ({ useProjects: vi.fn(), servedProjectDecision: () => ({}) }));
vi.mock("../../api/access/decisions", async (original) => ({ ...(await original()), isAllowed: () => true }));
vi.mock("../../api/content/changeSetsApi", async (original) => ({
  ...(await original()),
  listChangeSets: () => Promise.resolve([]),
  readChangeSet: vi.fn(),
}));

it("takes no other choice while a save is being sent", () => {
  const sent = {
    projectId: "project",
    choice: { kind: "new", title: "" },
    defaultTitle: "",
    onChange: vi.fn(),
  } as const;
  const page = document.createElement("div");
  page.innerHTML = renderToStaticMarkup(createElement(ChangeSetPicker, { ...sent, disabled: true }));
  expect(page.querySelector("fieldset")?.disabled).toBe(true);
});

const NOT_OPEN = "ontologyViewer.proposals.closedChangeSet";
it.each([
  ["open", "project", 200, "Older (reviews.states.open)"],
  ["merged", "project", 200, NOT_OPEN],
  ["open", "another project", 200, NOT_OPEN],
  ["open", "project", 404, NOT_OPEN],
  // Not known: the picker offers to read again and claims nothing.
  ["open", "project", 500, undefined],
])("names a chosen change set the lists leave out: %s, in %s, answered %i", async (state, projectId, status, shown) => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const problem = parseProblemDetails({ code: "fictional", status });
  vi.mocked(readChangeSet).mockImplementation(() =>
    status === 200
      ? Promise.resolve({ changeSetId: "a", projectId, title: "Older", state } as ChangeSetSummary)
      : Promise.reject(new UiErrorException({ kind: "problem", problem } as UiError)),
  );
  const chosen = { kind: "existing", changeSetId: "a" } as const;
  // Chosen from the start, by an address, or once the lists were read, as one that a failed save opened since.
  for (const first of [chosen, { kind: "new", title: "" } as const]) {
    const page = document.createElement("div");
    const root = createRoot(page);
    for (const choice of [first, chosen])
      await act(async () => {
        root.render(
          createElement(ChangeSetPicker, { projectId: "project", choice, defaultTitle: "", onChange: vi.fn() }),
        );
        await new Promise((resolve) => setTimeout(resolve));
      });
    expect(page.querySelector("select")?.selectedOptions[0]?.textContent).toBe(shown);
    expect(page.textContent.includes("common.loading")).toBe(false);
  }
});

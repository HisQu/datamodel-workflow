// @vitest-environment happy-dom
// Spec: IM-RULES: a control names what it does. The lists end at the server's page (50): a change set an address chose
// past it is named as the others are, and one that takes no change here is never shown as open. Fictional.
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { readChangeSet } from "../../api/content/changeSetsApi";
import type { ChangeSetSummary } from "../../api/content/reviewDecoders";
import ChangeSetPicker from "./ChangeSetPicker";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../session/sessionContext", () => ({ useSession: () => ({ session: { status: "signedOut" } }) }));
vi.mock("../../projects/projectContext", () => ({ useProjects: vi.fn(), servedProjectDecision: () => ({}) }));
vi.mock("../../api/access/decisions", () => ({ isAllowed: () => true }));
vi.mock("../../api/content/changeSetsApi", async (original) => ({
  ...(await original()),
  listChangeSets: () => Promise.resolve([]),
  readChangeSet: vi.fn(),
}));

it.each([
  ["open", "project", "Older (reviews.states.open)"],
  ["merged", "project", "ontologyViewer.proposals.closedChangeSet"],
  ["open", "another project", "ontologyViewer.proposals.closedChangeSet"],
])("names a chosen change set the lists leave out: %s, in %s", async (state, projectId, shown) => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.mocked(readChangeSet).mockResolvedValue({
    changeSetId: "a",
    projectId,
    title: "Older",
    state,
  } as ChangeSetSummary);
  const page = document.createElement("div");
  const choice = { kind: "existing", changeSetId: "a" } as const;
  await act(async () => {
    createRoot(page).render(
      createElement(ChangeSetPicker, { projectId: "project", choice, defaultTitle: "", onChange: vi.fn() }),
    );
    await Promise.resolve();
  });
  await vi.waitFor(() => {
    expect(page.querySelector("select")?.selectedOptions[0]?.textContent).toBe(shown);
  });
});

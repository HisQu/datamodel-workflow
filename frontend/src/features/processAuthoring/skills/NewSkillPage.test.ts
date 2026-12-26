// @vitest-environment happy-dom
import i18n from "i18next";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { listProjectItems } from "../../../api/content/authoring/processAuthoringApi";
import { UiErrorException } from "../../../errors/uiError";
import { inChosenProject } from "../../../projects/projectContextFixture";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import NewSkillPage from "./NewSkillPage";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../session/sessionContext", () => ({ useSession: () => ({ session: { status: "signedOut" } }) }));
// What the form's panels ask besides (its check, similar items, open change sets) stays unanswered.
vi.mock("../../../api/http/httpClient", async (original) => ({
  ...(await original<object>()),
  requestJson: () => new Promise(() => undefined),
}));
vi.mock("../../../api/content/workflowsApi", async (original) => ({
  ...(await original<object>()),
  listTalkSteps: () => Promise.resolve([]),
}));
vi.mock("../../../api/content/authoring/stepCatalogueApi", async (original) => ({
  ...(await original<object>()),
  readStepCatalogue: () => Promise.reject(new UiErrorException({ kind: "serverUnreachable" })),
}));
vi.mock("../../../api/content/authoring/processAuthoringApi", async (original) => ({
  ...(await original<object>()),
  listProjectItems: vi.fn().mockResolvedValue({ version: "project@model", items: [] }),
}));

// Spec: a draft is the person's until saved or dropped (DraftGuardContext): what the form offers is read again when the
// language changes, and a reading that fails takes nothing typed with it.
it("keeps a typed name when the project's items can't be read again", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  const page = createElement(MemoryRouter, null, createElement(NewSkillPage));
  const name = () => container.querySelector<HTMLInputElement>('input[placeholder="report-navigation"]');
  await act(async () => {
    root.render(inChosenProject(withWorkspace(page), "fictional-project", new Map()));
    await Promise.resolve();
  });
  await vi.waitFor(
    async () => {
      await act(() => new Promise((resolve) => setTimeout(resolve, 0)));
      expect(name()).not.toBeNull();
    },
    { timeout: 60_000 },
  );
  const field = name();
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, "fictional-lookup");
    field?.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  vi.mocked(listProjectItems).mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }));
  await act(async () => {
    i18n.emit("languageChanged", "de");
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(listProjectItems).toHaveBeenCalledTimes(2);
  expect(name()?.value).toBe("fictional-lookup");
  act(() => {
    root.unmount();
  });
}, 120_000);

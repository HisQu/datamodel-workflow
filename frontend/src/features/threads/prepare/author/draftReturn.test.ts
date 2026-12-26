// @vitest-environment happy-dom
import i18n from "i18next";
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider, useLocation, type DataRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { inChosenProject } from "../../../../projects/projectContextFixture";
import { WorkspaceContext } from "../../../../shell/workspace/workspaceContext";
import { WorkspaceController } from "../../../../shell/workspace/workspaceController";
import { preparationPath, readPreparationAddress } from "../intentAddress";
import type { ItemIntent } from "./authorChoices";
import AuthorPreparation from "./AuthorPreparation";

/**
 * Spec: F37 and web-app.md "New items": a new item's draft brought to the agent goes back, by hand, to the form it came
 * from. The form is the preparation's own, in another work tab where content opens in new tabs. The workspace, the
 * preparations and the skill's form are the real ones; the server's answers are fictional.
 */

/** Whether the project's "Improve this process" proposes skills now. */
const agent = vi.hoisted(() => ({ proposes: true }));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../../session/sessionContext", () => ({ useSession: () => ({ session: { userId: "konrad" } }) }));
// What the form's panels ask besides (its check, similar items, open change sets) stays unanswered.
vi.mock("../../../../api/http/httpClient", async (original) => ({
  ...(await original<object>()),
  requestJson: () => new Promise(() => undefined),
}));
vi.mock("../../../../api/content/workflowsApi", async (original) => ({
  ...(await original<object>()),
  listWorkflows: () =>
    Promise.resolve({ version: "project@model", workflows: [{ reference: "improve@1", purpose: "change_process" }] }),
  listWorkflowsGiving: () => Promise.resolve(new Set(agent.proposes ? ["improve@1"] : [])),
  listTalkSteps: () => Promise.resolve([]),
}));
vi.mock("../../../../api/content/authoring/processAuthoringApi", async (original) => ({
  ...(await original<object>()),
  listProjectItems: () => Promise.resolve({ version: "project@model", items: [] }),
}));
vi.mock("../../../../api/content/authoring/stepCatalogueApi", async (original) => ({
  ...(await original<object>()),
  readStepCatalogue: () => Promise.reject(new Error("no catalogue here")),
}));
vi.mock("../../../../api/content/processTermWords", async (original) => ({
  ...(await original<object>()),
  requireProcessTerms: () => Promise.resolve(),
  itemKindClass: () => "https://w3id.org/hisqu/dmw/process#Skill",
}));

const PROJECT = "fictional-project";
const MAY_PROPOSE = new Map([
  ["propose_change", { refusal: null, concern: null, remedy: null, projectId: PROJECT }],
] as const);

/** The page of a work tab: the preparation its address names, as `ThreadPreparationPage` shows it. */
function Preparation(): ReactNode {
  const address = readPreparationAddress(new URLSearchParams(useLocation().search));
  if (address === null) return null;
  const { intent, requestKey } = address;
  return createElement(AuthorPreparation, {
    key: requestKey,
    intent: intent as ItemIntent,
    requestKey,
    onStarted: () => undefined,
  });
}

let container: HTMLDivElement;
let root: Root;
let controller: WorkspaceController;
let detach: () => void;
const routers = new Map<string, DataRouter>();

/** Shows every open work tab, each on its own router, as `TabHost` does. */
async function showTabs(): Promise<void> {
  const tabs = controller.listTabs().map(({ id }) => {
    let router = routers.get(id);
    if (router === undefined) {
      const { config } = controller.model.getNodeById(id)?.toJson() as { config: { route: string } };
      router = createMemoryRouter([{ path: "*", element: createElement(Preparation) }], {
        basename: `/p/${PROJECT}`,
        initialEntries: [config.route],
      });
      routers.set(id, router);
      controller.mountTab(id, router);
    }
    const page = createElement(RouterProvider, { router });
    const placed = createElement(WorkspaceContext.Provider, { value: controller.workspaceOf(id, true) }, page);
    return createElement("section", { key: id, id }, placed);
  });
  await act(async () => {
    root.render(inChosenProject(createElement("div", null, tabs), PROJECT, MAY_PROPOSE));
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

const active = () => controller.getSnapshot().activeTab;
const tab = (id: string) => {
  const found = document.getElementById(id);
  if (found === null) throw new Error(`tab ${id} is not shown`);
  return found;
};
const nameField = (id: string) => tab(id).querySelector<HTMLInputElement>('input[placeholder="report-navigation"]');
const byHand = (id: string) =>
  [...tab(id).querySelectorAll("label")]
    .find((label) => label.textContent.includes("threads.prepare.author.byHand"))
    ?.querySelector("input");

async function press(control: HTMLElement | null | undefined): Promise<void> {
  if (control === null || control === undefined) throw new Error("nothing to press");
  await act(async () => {
    control.click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  await showTabs();
}
const button = (id: string, label: string) =>
  [...tab(id).querySelectorAll("button")].find((candidate) => candidate.textContent === label);
/** The form's code loads on first use, which a busy host makes slow. */
const FORM_LOADS = 60_000;
const formIn = (id: string) =>
  vi.waitFor(async () => {
    await showTabs();
    expect(nameField(id)).not.toBeNull();
  }, FORM_LOADS);

beforeEach(() => {
  agent.proposes = true;
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  const browser = createMemoryRouter([{ path: "*" }], { initialEntries: [`/p/${PROJECT}/workflows`] });
  controller = new WorkspaceController({ router: browser, isWorkspacePath: () => true }, "fictional-tabs", true);
  detach = controller.attach();
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  detach();
  container.remove();
  routers.clear();
  localStorage.clear();
  sessionStorage.clear();
  vi.unstubAllGlobals();
});

/** A new skill's preparation, opened from the project's Workflows in its own work tab. */
async function newSkill(): Promise<string> {
  const intent = {
    kind: "author",
    projectId: PROJECT,
    returnTo: "/workflows",
    itemKind: "skill",
    draft: null,
    name: "",
  };
  const address = preparationPath({ intent: intent as ItemIntent, requestKey: "request-form" });
  controller.workspaceOf(active(), true).open(address, { placement: "content" });
  await showTabs();
  return active();
}

it(
  "goes back to the open form with its draft, and by hand again where that tab was closed",
  async () => {
    const form = await newSkill();
    await press(byHand(form));
    await formIn(form);
    const name = nameField(form);
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(name, "fictional-lookup");
      name?.dispatchEvent(new Event("input", { bubbles: true }));
      await Promise.resolve();
    });
    await press(button(form, "authoring.skill.withAgent"));
    const asked = active();
    expect(asked).not.toBe(form);

    await press(byHand(asked));
    await press(button(asked, "threads.prepare.author.openForm"));
    expect(active()).toBe(form);
    expect(nameField(form)?.value).toBe("fictional-lookup");

    controller.close(form);
    await showTabs();
    await press(button(asked, "threads.prepare.author.openForm"));
    const again = active();
    expect([form, asked]).not.toContain(again);
    await formIn(again);
    expect(byHand(again)?.checked).toBe(true);
  },
  2 * FORM_LOADS,
);

// Review round 2, B2a: the form shown by default is by hand too, whatever the agent has come to offer since.
it(
  "is by hand again after the tab of a form that had opened by itself was closed",
  async () => {
    agent.proposes = false;
    const form = await newSkill();
    await formIn(form);
    agent.proposes = true;
    await act(async () => {
      i18n.emit("languageChanged", "de");
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    await press(button(form, "authoring.skill.withAgent"));
    const asked = active();
    controller.close(form);
    await showTabs();
    await press(byHand(asked));
    await press(button(asked, "threads.prepare.author.openForm"));
    await formIn(active());
    expect(byHand(active())?.checked).toBe(true);
  },
  2 * FORM_LOADS,
);

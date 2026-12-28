// @vitest-environment happy-dom
import { act, createElement, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listProjects, readProject } from "../../../api/projectsApi";
import i18n from "../../../i18n";
import { useProjectList, type ProjectListValue } from "../../../projects/projectContext";
import ProjectProvider from "../../../projects/ProjectProvider";
import { WorkspaceController } from "../workspaceController";
import TabLayoutView from "./TabLayoutView";
import TabSwitcher from "./TabSwitcher";

vi.mock("../../../api/projectsApi", async (original) => ({
  ...(await original<object>()),
  listProjects: vi.fn(),
  readProject: vi.fn(),
}));
vi.mock("../../../session/sessionContext", () => ({ useSession: () => ({ session: {} }) }));
vi.mock("../../../session/sessionMachine", async (original) => {
  const { ALLOWED } = await import("../../../api/access/decisionFixtures");
  return { ...(await original<object>()), sessionDecision: () => ALLOWED };
});
// The tabs' pages read nothing here: what names a tab is the strip's, its hint's and the switcher's.
vi.mock("./TabHost", () => ({ default: () => null }));
// No Run runs here; the marks have their own test (runTabMarks.test.ts).
vi.mock("../../../features/threads", () => ({ RunTabMark: () => null, useRunTabMarks: () => new Map() }));

const project = (projectId: string) => ({
  projectId,
  name: `Fictional ${projectId}`,
  installationOwned: false,
  basis: null,
});
const REFUSED_NAME = "Fictional project-b";
let windowProjects: ProjectListValue | null = null;
let root: Root | null = null;
let detach: () => void = () => undefined;

function WindowProbe() {
  const list = useProjectList();
  useEffect(() => {
    windowProjects = list;
  }, [list]);
  return null;
}

const settle = () =>
  act(async () => {
    for (let round = 0; round < 8; round++) await new Promise((resolve) => setTimeout(resolve, 0));
  });
const hint = () => document.querySelector(".app-anchored-tooltip")?.textContent ?? null;
const pointer = (type: string, target: Element | null | undefined) =>
  act(async () => {
    target?.dispatchEvent(new MouseEvent(type, { bubbles: true, relatedTarget: document.body }));
    await Promise.resolve();
  });

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.mocked(readProject).mockRejectedValue(new Error("not read here"));
});
afterEach(async () => {
  await act(async () => {
    root?.unmount();
    await Promise.resolve();
  });
  root = null;
  detach();
  document.body.replaceChildren();
  windowProjects = null;
  localStorage.clear();
  vi.clearAllMocks();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

/** The window on two tabs of project B, each titled with its name, the projects listed; returns the tabs' ids. */
async function openWindow(language: string) {
  await i18n.changeLanguage(language);
  vi.mocked(listProjects).mockResolvedValueOnce([project("project-a"), project("project-b")]);
  const router = createMemoryRouter([{ path: "*" }], { initialEntries: ["/p/project-b/documents"] });
  const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, "fictional-tab-names");
  detach = controller.attach();
  const first = controller.getSnapshot().activeTab;
  controller.open(first, "/p/project-b/workflows", "newTab");
  const [documents = "", workflows = ""] = controller.listTabs().map(({ id }) => id);
  controller.setTitle(documents, `Documents of ${REFUSED_NAME}`);
  controller.setTitle(workflows, `Process schemas of ${REFUSED_NAME}`);
  root = createRoot(document.body.appendChild(document.createElement("div")));
  await act(async () => {
    root?.render(
      createElement(ProjectProvider, {
        workedIn: null,
        children: [
          createElement(WindowProbe, { key: "probe" }),
          createElement(TabSwitcher, { key: "switcher", controller }),
          createElement(TabLayoutView, { key: "strip", controller, tabRoutes: { inProject: [], outside: [] } }),
        ],
      }),
    );
    await Promise.resolve();
  });
  await settle();
  return { documents, workflows };
}

/** The refusal arrives: the next list lacks project B. */
async function refuseProjectB() {
  vi.mocked(listProjects).mockResolvedValueOnce([project("project-a")]);
  await act(async () => {
    windowProjects?.reloadProjects();
    await Promise.resolve();
  });
  await settle();
}

const tabOf = (id: string) => document.querySelector(`[data-tab-id="${id}"]`);
const click = (element: HTMLElement | null) =>
  act(async () => {
    element?.click();
    await Promise.resolve();
  });

// Spec: the orchestrator's decision 5 of 19 Nov ("its name does not show in a chip, a hover card, a title or the
// chooser"), GS-8, and R3-2 of the join-project reviews: a hint shown before the refusal kept the name it was given.
it.each(["en", "de"])(
  "names a refused project in no tab, hint or switcher row, also one shown before (%s)",
  async (language) => {
    const { documents, workflows } = await openWindow(language);
    // One tab hovered, the other focused from the keyboard: the hover shows, the focus waits behind it.
    await pointer("mouseover", tabOf(workflows));
    await act(async () => {
      tabOf(documents)?.closest<HTMLElement>('[role="tab"]')?.focus();
      await Promise.resolve();
    });
    expect(hint()).toBe(
      `Process schemas of ${REFUSED_NAME} · ${i18n.t("shell.tabs.inProject", { project: REFUSED_NAME })}`,
    );

    await refuseProjectB();
    expect(hint()).toBe(i18n.t("sections.workflows"));
    await pointer("pointerout", tabOf(workflows));
    expect(hint()).toBe(i18n.t("sections.sources"));
    const tabNames = [...document.querySelectorAll('[role="tab"]')].map((tab) => tab.getAttribute("aria-label"));
    expect(tabNames).toEqual([i18n.t("sections.sources"), i18n.t("sections.workflows")]);
    await click(document.querySelector<HTMLElement>('[aria-haspopup="menu"]'));
    expect(document.querySelector('[role="menu"]')?.textContent).toContain(i18n.t("sections.workflows"));
    expect(document.body.textContent).not.toContain(REFUSED_NAME);
  },
);

// Spec: as above, and rounds 1 to 3 of slice 2: the strip's overflow menu draws its rows once and kept a name it
// showed while open, also behind the tab menu; a menu open during the refusal closes, and opened again names kinds.
it("names a refused project in no row of the overflow menu, also one open when the refusal arrives", async () => {
  // The strip 150 px wide, each tab 100 px: a tab past the first is hidden behind the overflow button.
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
    const tabs = [...(this.parentElement?.querySelectorAll(":scope > .flexlayout__tab_button") ?? [])];
    const index = tabs.indexOf(this);
    return DOMRect.fromRect({ x: index < 0 ? 0 : index * 100, y: 0, width: index < 0 ? 150 : 100, height: 30 });
  });
  const { documents } = await openWindow("en");
  const overflow = () => document.querySelector<HTMLElement>('[data-layout-path$="/button/overflow"]');
  const rows = () =>
    [...document.querySelectorAll(`[role="menu"][aria-label="${i18n.t("shell.tabs.more")}"] [role="menuitem"]`)].map(
      (row) => row.getAttribute("aria-label") ?? row.textContent,
    );
  // The tab menu of a tab in view stays open while the overflow menu opens over it.
  await act(async () => {
    tabOf(documents)?.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true }));
    await Promise.resolve();
  });
  await click(overflow());
  expect(document.querySelectorAll('[role="menu"]')).toHaveLength(2);
  expect(rows()).toEqual([`Process schemas of ${REFUSED_NAME}`]);
  expect(overflow()?.getAttribute("aria-expanded")).toBe("true");
  // Round 3: a row's drag could not be ended, so a hidden tab drags from the strip once chosen.
  expect(document.querySelector('[role="menuitem"][draggable="true"]')).toBeNull();

  await refuseProjectB();
  expect(rows()).toEqual([]);
  expect(overflow()?.getAttribute("aria-expanded")).toBe("false");
  expect(document.activeElement).toBe(overflow());
  expect(document.body.innerHTML).not.toContain(REFUSED_NAME);
  await click(overflow());
  expect(rows()).toEqual([i18n.t("sections.workflows")]);
});

// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, MemoryRouter } from "react-router";
import { newTabAddress } from "../../shared/routing/appPaths";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../i18n";
import NewTabPage from "./NewTabPage";
import { WorkspaceContext, WorkspaceControllerContext } from "./workspaceContext";
import { WorkspaceController } from "./workspaceController";

// The window's projects, still loading unless a test lists them: closed tabs carry no project's name.
const projectList = vi.hoisted(
  (): { value: { projects: unknown; mayChoose: (project: { installationOwned: boolean }) => boolean } } => ({
    value: { projects: { status: "loading" }, mayChoose: () => true },
  }),
);
vi.mock("../../projects/projectContext", async (original) => ({
  ...(await original()),
  useProjectList: () => projectList.value,
}));

let host: HTMLDivElement;
let root: Root;
let detach: () => void = () => undefined;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  detach();
  host.remove();
  projectList.value = { projects: { status: "loading" }, mayChoose: () => true };
  vi.unstubAllGlobals();
  localStorage.clear();
});

/** A workspace whose tabs on `closed` were closed in that order, and a new tab open in it. */
function workspaceWithClosed(start: string, closed: readonly (readonly [route: string, title: string])[]) {
  const router = createMemoryRouter([{ path: "*" }], { initialEntries: [start] });
  const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, "new-tab-page");
  detach = controller.attach();
  const first = controller.getSnapshot().activeTab;
  for (const [route, title] of closed) {
    controller.open(first, route, "newTab");
    const opened = controller.getSnapshot().activeTab;
    controller.setTitle(opened, title);
    controller.close(opened);
  }
  controller.open(first, newTabAddress(controller.getSnapshot().tabProjects[first] ?? null), "newTab");
  return { controller, newTab: controller.getSnapshot().activeTab };
}

/** The new-tab page of `tab`, under a router on the tab's own address, as its tab shows it. */
async function show(controller: WorkspaceController, tab: string) {
  const address = controller.listTabs().find(({ id }) => id === tab)?.name ?? "/new-tab";
  await act(async () => {
    root.render(
      createElement(
        WorkspaceControllerContext.Provider,
        { value: controller },
        createElement(
          WorkspaceContext.Provider,
          { value: controller.workspaceOf(tab, true) },
          createElement(MemoryRouter, { initialEntries: [address] }, createElement(NewTabPage)),
        ),
      ),
    );
    await Promise.resolve();
  });
}

const entries = () => [...host.querySelectorAll<HTMLButtonElement>("section li button")];

describe("the new-tab page (SH-1a)", () => {
  // Spec: SH-1a: the new-tab page offers New Run and the four sections, with their icons.
  it("offers the four section routes and starts a new Run through the Runs page", async () => {
    await i18n.changeLanguage("en");
    const { controller, newTab } = workspaceWithClosed("/documents", []);
    await show(controller, newTab);
    expect([...host.querySelectorAll("a")].map((link) => [link.textContent, link.getAttribute("href")])).toEqual([
      ["Documents", "/documents"],
      ["Runs", "/threads"],
      ["Process schemas", "/workflows"],
      ["Data model", "/data-model"],
    ]);
    expect(host.querySelectorAll("a svg")).toHaveLength(4);
    await act(async () => {
      host.querySelector("button")?.click();
      await Promise.resolve();
    });
    expect(controller.getSnapshot().activeLocation.pathname).toBe("/threads");
  });

  // Spec: Johannes, 30 Nov 14:47 (IM-SHELL): the + "also gives you recently closed ones underneith the options", as
  // the removed "v" menu listed them; with nothing closed there is no heading for an empty list.
  it("says nothing of closed tabs while none was closed", async () => {
    await i18n.changeLanguage("de");
    const { controller, newTab } = workspaceWithClosed("/documents", []);
    await show(controller, newTab);
    expect(host.textContent).toBe("Neuer DurchlaufDokumenteDurchläufeProzessschemataDatenmodell");
    expect(host.querySelector("section")).toBeNull();
  });

  it("lists the closed tabs below its choices, newest first, and shows one again in this tab when chosen", async () => {
    await i18n.changeLanguage("de");
    const { controller, newTab } = workspaceWithClosed("/documents", [
      ["/workflows", "Ablauf A"],
      ["/profile", "Mein Profil"],
    ]);
    await show(controller, newTab);
    expect(host.querySelector("section h2")?.textContent).toBe("Kürzlich geschlossen");
    expect(entries().map((entry) => entry.textContent)).toEqual(["Mein Profil", "Prozessschemata"]);
    expect(host.querySelectorAll("section li svg")).toHaveLength(2);
    const tabCount = controller.listTabs().length;
    // Sol review P2 3: chosen by key while another tab is worked in, it still becomes the one worked in.
    const [first] = controller.listTabs();
    controller.selectTab(first?.id ?? "");
    await act(async () => {
      entries()[1]?.click();
      await Promise.resolve();
    });
    expect(controller.getSnapshot().activeTab).toBe(newTab);
    // The new tab becomes the closed one, as a browser's new-tab page does: no second tab, and it leaves the list.
    expect(controller.listTabs()).toHaveLength(tabCount);
    expect(controller.getSnapshot().openRoutes).toEqual(["/documents", "/workflows"]);
    expect(controller.getSnapshot().recentlyClosed.map(({ route }) => route)).toEqual(["/profile"]);
    expect(entries().map((entry) => entry.textContent)).toEqual(["Mein Profil"]);
    // Spec: Sol review P2 1: an entry for the page the tab already shows leaves the list too, so the row under the
    // pointer is never another closed tab's.
    // takes a chosen entry off the list even when this tab already shows its page.
    {
      await i18n.changeLanguage("en");
      const { controller, newTab } = workspaceWithClosed("/documents", [
        ["/workflows", "A"],
        ["/new-tab", "New tab"],
      ]);
      await show(controller, newTab);
      expect(entries().map((entry) => entry.textContent)).toEqual(["New tab", "Process schemas"]);
      await act(async () => {
        entries()[0]?.click();
        await Promise.resolve();
      });
      expect(entries().map((entry) => entry.textContent)).toEqual(["Process schemas"]);
    }
  });

  // Spec: the orchestrator's decision 5 of 19 Nov (a refused project's name shows nowhere) and Sol r2 S6: Recently
  // closed names a closed tab by its saved title only in a project the person may open now, a listed DMW core they may
  // not open (F62) included; when that changes, the list names it.
  it("names a closed tab's project only while the person may open it", async () => {
    await i18n.changeLanguage("en");
    const listed = (coreOpens: boolean) => ({
      projects: {
        status: "loaded",
        value: [
          { projectId: "project-a", name: "Fictional A", installationOwned: false, basis: null },
          { projectId: "core", name: "Fictional core", installationOwned: true, basis: null },
        ],
      },
      mayChoose: (project: { installationOwned: boolean }) => coreOpens || !project.installationOwned,
    });
    projectList.value = listed(false);
    const { controller, newTab } = workspaceWithClosed("/p/project-a/documents", [
      ["/p/core/settings", "Settings of Fictional core"],
      ["/p/project-a/settings", "Settings of Fictional A"],
    ]);
    await show(controller, newTab);
    // Sol review P2 2 and the orchestrator's 16:01 note: the page opens at once, outside every project, and its
    // choices are places in the project of the tab whose + opened it, as the removed menu's were.
    expect(controller.getSnapshot().tabProjects[newTab]).toBeNull();
    expect([...host.querySelectorAll("a")].map((link) => link.getAttribute("href"))).toEqual([
      "/p/project-a/documents",
      "/p/project-a/threads",
      "/p/project-a/workflows",
      "/p/project-a/data-model",
    ]);
    expect(entries().map((entry) => entry.textContent)).toContain("Settings of Fictional A");
    expect(host.textContent).not.toContain("Fictional core");
    projectList.value = listed(true);
    await show(controller, newTab);
    expect(entries().map((entry) => entry.textContent)).toContain("Settings of Fictional core");
  });
});

// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listOwnRequests } from "../api/access/accessRequestsApi";
import { refused } from "../api/access/decisionFixtures";
import { listProjects, readProject } from "../api/projectsApi";
import i18n from "../i18n";
import ProjectMenu from "./menu/ProjectMenu";
import { useProjectList } from "./projectContext";
import ProjectOutOfReach from "./ProjectOutOfReach";
import ProjectProvider from "./ProjectProvider";
import ProjectSettingsLayout from "./settings/ProjectSettingsLayout";
import ProjectScopeProvider from "./ProjectScopeProvider";
import { CHRONICLE, ChronicleServer, settle } from "./windowReachServer";

/**
 * Spec: GS-8 ("A refusal shows group and people names only to someone who may already read the project") with
 * Q-37: a reader who loses View sees the project's name nowhere in the window from the moment the window knows,
 * also while the list is read again; the top bar, whose scope shows its children all the same, names no project.
 * The real window, top bar menu, refused page and settings page with its tab title; the API is a double.
 * Fictional data.
 */

vi.mock("../api/projectsApi", () => ({ listProjects: vi.fn(), readProject: vi.fn() }));
vi.mock("../session/sessionContext", () => ({ useSession: () => ({ session: null }) }));
vi.mock("../session/sessionMachine", () => ({ sessionDecision: () => refused() }));
vi.mock("../api/settingsApi", () => ({ readProjectSettings: () => new Promise(() => undefined) }));
/** The tab's title, as the strip, the switcher and Recently closed take it: a page's name for it, or none. */
const tab = vi.hoisted(() => ({ title: null as string | null }));
vi.mock("../shell/workspace", () => ({
  useWorkspace: () => ({
    setTitle: (title: string | null) => {
      tab.title = title;
    },
  }),
  // Until the page names its thing, the tab keeps the name it has (`useTabTitle`).
  useTabTitle: (shows: { readonly name: string } | null) => {
    if (shows !== null) tab.title = shows.name;
  },
  WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children),
}));
vi.mock("../api/access/accessRequestsApi", () => ({
  askForAccess: vi.fn(),
  listOwnRequests: vi.fn(),
  withdrawRequest: vi.fn(),
}));

let server: ChronicleServer;
let root: Root;
let host: HTMLDivElement;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  server = new ChronicleServer();
  vi.mocked(listProjects).mockImplementation(server.listProjects);
  vi.mocked(readProject).mockImplementation(server.readProject);
  vi.mocked(listOwnRequests).mockResolvedValue([]);
  tab.title = null;
  host = document.body.appendChild(document.createElement("div"));
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
  vi.unstubAllGlobals();
});

/** Whether anything in the page says the name: a text, or an attribute such as an accessible name or a title. */
function namesIt(): boolean {
  const body = document.body;
  return (
    body.textContent.includes(CHRONICLE.name) ||
    (tab.title ?? "").includes(CHRONICLE.name) ||
    [...body.querySelectorAll("*")].some((element) =>
      [...element.attributes].some((attribute) => attribute.value.includes(CHRONICLE.name)),
    )
  );
}

/** Reads the list again, as a rename or a retry does. */
function Reloader() {
  return createElement("button", { type: "button", onClick: useProjectList().reloadProjects }, "reload");
}

async function arriveAll() {
  while (server.pending().length > 0) await server.arrive(server.pending()[0] ?? -1);
}

function draw() {
  const scope = (key: string, outOfReach: (() => ReactNode) | null, children: ReactNode) =>
    createElement(ProjectScopeProvider, { key, projectId: CHRONICLE.projectId, outOfReach, children });
  act(() => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(ProjectProvider, {
          workedIn: null,
          children: [
            createElement(Reloader, { key: "reloader" }),
            scope("top", null, createElement(ProjectMenu, { moveTo: () => undefined })),
            scope("tab", () => createElement(ProjectOutOfReach), createElement(ProjectSettingsLayout)),
          ],
        }),
      ),
    );
  });
}

it.each(["de", "en"])(
  "names a project nowhere once a newer list drops it, also while a reload waits (%s)",
  async (language) => {
    await i18n.changeLanguage(language);
    server.set(true);
    draw();
    await arriveAll();
    // A reader: the top bar and the page's tab name it.
    expect(tab.title).toContain(CHRONICLE.name);
    expect(document.body.querySelector("[title]")?.getAttribute("title")).toBe(CHRONICLE.name);

    // View ends; a language change reads again, and the list answers before the project's own read.
    server.set(false);
    await act(async () => {
      await i18n.changeLanguage(language === "de" ? "en" : "de");
      await i18n.changeLanguage(language);
    });
    const list = server.sent.findLastIndex((read) => read.kind === "list" && read.state === "pending");
    await server.arrive(list);
    expect(namesIt()).toBe(false);
    // The top bar's scope still shows its children: its menu offers to choose a project and names none.
    expect(document.body.querySelector("[title]")?.getAttribute("title")).toBe(i18n.t("projects.menu.label"));
    expect(document.body.textContent).toContain(i18n.t("projects.picker.choose"));

    // An explicit reload waits while the project's own reads answer; the window still names it nowhere, nor once
    // every read has answered.
    act(() => {
      document.body.querySelector("button")?.click();
    });
    await settle();
    expect(namesIt()).toBe(false);
    for (const index of server.pending()) if (server.sent[index]?.kind === "overview") await server.arrive(index);
    expect(namesIt()).toBe(false);
    await arriveAll();
    expect(namesIt()).toBe(false);
    expect(document.body.textContent).toContain(i18n.t("projects.outOfReach.title"));
  },
);

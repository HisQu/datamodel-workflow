// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { refused } from "../api/access/decisionFixtures";
import { listProjects, readProject } from "../api/projectsApi";
import i18n from "../i18n";
import ProjectMenu from "./menu/ProjectMenu";
import ProjectProvider from "./ProjectProvider";
import ProjectScopeProvider from "./ProjectScopeProvider";
import { CHRONICLE, ChronicleServer, WORKSHOP } from "./windowReachServer";

/**
 * Spec: the UI standard's point 6 (the loading and failed states "say why and where") for the project menu's contents
 * (web-app.md WA-5): it is there, and offers what needs no list, while the projects load and when they can't be read.
 * The real window and menu; the API is a double. Fictional data.
 */

vi.mock("../api/projectsApi", () => ({ listProjects: vi.fn(), readProject: vi.fn() }));
vi.mock("../session/sessionContext", () => ({ useSession: () => ({ session: null }) }));
vi.mock("../session/sessionMachine", () => ({ sessionDecision: () => refused() }));
vi.mock("../shell/workspace", () => ({ useWorkspace: () => ({}) }));

const moveTo = vi.fn<(projectId: string) => void>();
let server: ChronicleServer;
let root: Root;
let host: HTMLDivElement;

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  moveTo.mockReset();
  server = new ChronicleServer();
  server.set(true);
  vi.mocked(listProjects).mockImplementation(server.listProjects);
  vi.mocked(readProject).mockImplementation(server.readProject);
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

function draw(projectId: string | null) {
  const menu = createElement(ProjectScopeProvider, {
    projectId,
    outOfReach: null,
    children: createElement(ProjectMenu, { moveTo }),
  });
  act(() => {
    root.render(createElement(MemoryRouter, null, createElement(ProjectProvider, { workedIn: null, children: menu })));
  });
}

const trigger = () => host.querySelector<HTMLButtonElement>("button[aria-haspopup='menu']");
const press = (button: HTMLElement | null | undefined) => {
  act(() => {
    button?.click();
  });
};
const items = () => [...host.querySelectorAll<HTMLElement>("[role='menuitem']")];
/** Each item's name; "New project…" stays listed with why it is refused here. */
const labels = () =>
  items().map((item) => item.getAttribute("aria-label") ?? item.querySelector(".truncate")?.textContent);
const reads = (kind: "list" | "overview") => server.sent.filter((read) => read.kind === kind).length;
const arrive = (kind: "list" | "overview") =>
  server.arrive(server.sent.findIndex((read) => read.kind === kind && read.state === "pending"));

it("says that the projects load, and opens on what needs no list, the current project once it is known", async () => {
  draw(CHRONICLE.projectId);
  expect(trigger()?.textContent).toContain("Loading…");
  press(trigger());
  expect(host.textContent).toContain("Loading…");
  expect(labels()).toEqual(["All projects…", "New project…"]);

  await arrive("overview");
  expect(trigger()?.textContent).toContain(CHRONICLE.name);
  expect(labels()).toEqual(["Settings", "Issues", "All projects…", "New project…"]);
  expect([reads("list"), reads("overview")]).toEqual([1, 1]);

  await arrive("list");
  expect(host.textContent).not.toContain("Loading…");
  expect(labels()).toContain(WORKSHOP.name);
});

it("says that the projects couldn't be read, asks once more on Try again, and then switches", async () => {
  server.unreachable = true;
  draw(null);
  await arrive("list");
  server.unreachable = false;
  expect(trigger()?.textContent).toContain("Choose a project…");
  press(trigger());
  expect(host.querySelector("[role='alert']")?.textContent).toContain("The projects couldn't be loaded");
  expect(labels()).toEqual(["Try again", "All projects…", "New project…"]);
  expect(reads("list")).toBe(1);

  press(items()[0]);
  expect(reads("list")).toBe(2);
  await arrive("list");
  expect(reads("list")).toBe(2);
  press(trigger());
  expect(host.querySelector("[role='alert']")).toBeNull();
  press(items().find((item) => item.textContent === WORKSHOP.name));
  expect(moveTo).toHaveBeenCalledWith(WORKSHOP.projectId);
});

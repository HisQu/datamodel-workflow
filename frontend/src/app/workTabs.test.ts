// @vitest-environment happy-dom
import { act, createElement, useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, createPath, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { listCorpora, readCorpusProject } from "../api/content/corporaApi";
import { findDocumentCorpus, findLatestDocumentVersion, readSourceDocument } from "../api/content/sourcesApi";
import { listProjects, readProject } from "../api/projectsApi";
import { getReview } from "../api/content/reviewsApi";
import { readThread } from "../api/threads/threadsApi";
import { TAB_ROUTES } from "./appRoutes";
import { UiErrorException, type UiError } from "../errors/uiError";
import { useUnsavedDraft } from "../features/processAuthoring";
import i18n from "../i18n";
import { rememberLastProject } from "../projects/lastProject";
import { useProjectList, useProjects, type ProjectListValue } from "../projects/projectContext";
import ProjectProvider from "../projects/ProjectProvider";
import { useTabTitle } from "../shell/workspace/useWorkspace";
import { WorkspaceController } from "../shell/workspace/workspaceController";
import type { TabRoutes } from "../shell/workspace/workspaceTypes";
import TabHost from "../shell/workspace/tabs/TabHost";
import type SidebarComponent from "../shell/Sidebar";
import { PROJECT_LOOKUP_DEADLINE_MS } from "../shell/workspace/thingProjects";
import { READ_THROUGH, SourceDocumentContext } from "../features/sources";
import { ThreadLiveClient, ThreadLiveContext } from "../features/threads";

const PROJECTS = ["project-a", "project-b"].map((projectId) => ({ projectId, name: `Fictional ${projectId}`, installationOwned: false, basis: null }));
const problem = (code: string, status: number): UiError => ({ kind: "problem", problem: { type: `urn:dmw:error:${code}`, title: "", status, detail: "", instance: "", code, requestId: "", details: {} } });

vi.mock("../api/projectsApi", async (original) => ({ ...(await original<object>()), listProjects: vi.fn(), readProject: vi.fn() }));
vi.mock("../api/threads/threadsApi", async (original) => ({ ...(await original<object>()), readThread: vi.fn() }));
vi.mock("../api/threads/batchesApi", async (original) => ({ ...(await original<object>()), readBatch: vi.fn(() => Promise.resolve({ projectId: "project-a" })) }));
vi.mock("../api/content/reviewsApi", async (original) => ({ ...(await original<object>()), getReview: vi.fn(() => Promise.resolve({ changeSet: { projectId: "project-a" } })) }));
vi.mock("../api/content/importProposalsApi", async (original) => ({ ...(await original<object>()), getImportProposal: vi.fn(() => Promise.resolve({ changeSet: { projectId: "project-a" } })) }));
vi.mock("../api/knowledgeData/knowledgeDataApi", async (original) => ({ ...(await original<object>()), getDataset: vi.fn(() => Promise.resolve({ projectId: "project-a" })), getExtraction: vi.fn(() => Promise.resolve({ projectId: "project-a" })) }));
// A document of project A's corpus, read either way: by its corpus's own read, or among a project's corpora.
vi.mock("../api/content/sourcesApi", async (original) => ({
  ...(await original<object>()),
  findDocumentCorpus: vi.fn(() => Promise.resolve("corpus-a")),
  readSourceDocument: vi.fn(() => Promise.resolve({ corpusId: "corpus-a" })),
  findLatestDocumentVersion: vi.fn((documentId: string) => Promise.resolve({ documentId, version: "v1" })),
}));
vi.mock("../api/content/corporaApi", async (original) => ({
  ...(await original<object>()),
  readCorpusProject: vi.fn(() => Promise.resolve("project-a")),
  listCorpora: vi.fn((projectId: string) => Promise.resolve(projectId === "project-a" ? [{ corpusId: "corpus-a", name: "Fictional corpus", latestVersion: { collectionId: "corpus-a", commit: "c1" }, segmentation: {}, segmentTypes: [], writesShortKeys: false, segmentLabels: {} }] : [])),
}));
// Project A holds data model version `c0ffee`; project B doesn't. An item is project A's; a `shared` one B pins too.
vi.mock("../api/content/workflowsApi", async (original) => ({ ...(await original<object>()), listContentVersions: vi.fn((projectId: string) => Promise.resolve(projectId === "project-a" ? [{}] : [])) }));
vi.mock("../api/content/itemsApi", async (original) => ({ ...(await original<object>()), readItemProjects: vi.fn((reference: string) => Promise.resolve(reference.startsWith("shared") ? ["project-a", "project-b"] : ["project-a"])) }));
vi.mock("../session/sessionContext", () => ({ useSession: () => ({ session: {} }) }));
vi.mock("../session/sessionMachine", async (original) => {
  const { ALLOWED } = await import("../api/access/decisionFixtures");
  return { ...(await original<object>()), sessionDecision: () => ALLOWED };
});
vi.mock("../features/items", async (original) => ({ ...(await original<object>()), ItemNameProvider: ({ children }: { children: ReactNode }) => children }));
// The tab's sidebar: left out, or the real one where a test counts what it reads.
const sidebar = vi.hoisted(() => ({ real: false }));
vi.mock("../shell/Sidebar", async (original) => {
  const { default: RealSidebar } = await original<{ default: typeof SidebarComponent }>();
  return { default: (props: Parameters<typeof SidebarComponent>[0]) => (sidebar.real ? createElement(RealSidebar, props) : null) };
});

const STORAGE_KEY = "dmw.workspace.tabs.fictional-account";
/** Each page shown: the project its scope is in, and its place. */
const shown: string[] = [];
let windowProjects: ProjectListValue | null = null;
let liveClient: ThreadLiveClient | null = null;

function Page() {
  const { selectedProjectId } = useProjects();
  const { pathname } = useLocation();
  useEffect(() => { shown.push(`${selectedProjectId ?? "none"}:${pathname}`); }, [selectedProjectId, pathname]);
  return createElement("p", null, `page ${selectedProjectId ?? "none"}:${pathname}`);
}
const PAGES: TabRoutes = { inProject: [{ path: "*", element: createElement(Page) }], outside: TAB_ROUTES.outside };

/** What the top bar and the tab strip name: the window's projects. */
function WindowNames() {
  const list = useProjectList();
  useEffect(() => { windowProjects = list; }, [list]);
  const { projects } = list;
  return createElement("ul", null, projects.status === "loaded" ? projects.value.map(({ projectId, name }) => createElement("li", { key: projectId }, name)) : null);
}

function Tabs({ controller, routes }: { controller: WorkspaceController; routes: TabRoutes }) {
  const ids = useSyncExternalStore(controller.subscribe, () => controller.listTabs().map(({ id }) => id).join(" "));
  const tabs = ids.split(" ").map((tabId) => createElement(TabHost, { key: tabId, controller, tabId, tabRoutes: routes }));
  const window = createElement(ProjectProvider, { workedIn: null, children: [createElement(WindowNames, { key: "names" }), ...tabs] });
  // The real pages and sidebar also read through the window's live socket and its documents, as in the app (`AppShell`).
  return liveClient === null ? window : createElement(ThreadLiveContext.Provider, { value: liveClient }, createElement(SourceDocumentContext.Provider, { value: READ_THROUGH }, window));
}

let root: Root | null = null;
let detach: () => void = () => undefined;
const container = () => document.body;
const settle = () => act(async () => { for (let round = 0; round < 8; round++) await (vi.isFakeTimers() ? vi.advanceTimersByTimeAsync(0) : new Promise((resolve) => setTimeout(resolve, 0))); });

/** The workspace opened on `paths` (the first is the window's address), every tab shown with `routes`. */
async function open(paths: readonly string[], routes: TabRoutes = PAGES) {
  const router = createMemoryRouter([{ id: "workspace", path: "*" }], { initialEntries: [paths[0] ?? "/"] });
  const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, STORAGE_KEY, true, null);
  detach = controller.attach();
  for (const path of paths.slice(1)) controller.open(controller.getSnapshot().activeTab, path, "newTab");
  root = createRoot(document.body.appendChild(document.createElement("div")));
  await act(async () => { root?.render(createElement(Tabs, { controller, routes })); await Promise.resolve(); });
  await settle();
  return { controller, address: () => createPath(router.state.location), routes: () => controller.getSnapshot().openRoutes };
}

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("fetch", () => Promise.reject(new TypeError("offline")));
  await i18n.changeLanguage("en");
  vi.mocked(listProjects).mockResolvedValue(PROJECTS);
  vi.mocked(readProject).mockImplementation((projectId: string) => Promise.resolve({ project: PROJECTS.find((project) => project.projectId === projectId) ?? PROJECTS[0], decisions: new Map() } as never));
  vi.mocked(readThread).mockImplementation((threadId: string) => Promise.resolve({ projectId: threadId.endsWith("-b") ? "project-b" : "project-a" } as never));
});
afterEach(async () => {
  await act(async () => { root?.unmount(); await Promise.resolve(); });
  sidebar.real = false;
  liveClient?.dispose();
  liveClient = null;
  vi.useRealTimers();
  root = null;
  detach();
  container().replaceChildren();
  shown.length = 0;
  windowProjects = null;
  localStorage.clear();
  vi.clearAllMocks();
  vi.unstubAllGlobals();
});

// Spec: Q-37 (decided 20 Oct): "a link must name everything needed to open the same item again (NFR-16), and users
// can work in two projects in two tabs"; the orchestrator's decisions of 19 Nov on the full round's findings.
describe("a work tab shows its pages in its own project (Q-37)", () => {
  it("shows two tabs in two projects side by side, each asking only its own project", async () => {
    const { routes } = await open(["/p/project-a/threads/run-a", "/p/project-b/threads/run-b"]);
    expect(routes()).toEqual(["/p/project-a/threads/run-a", "/p/project-b/threads/run-b"]);
    expect(new Set(shown)).toEqual(new Set(["project-a:/threads/run-a", "project-b:/threads/run-b"]));
    // Each tab's corpora are its own project's, and each Run is asked about once, by its own tab.
    expect(vi.mocked(listCorpora).mock.calls.map(([projectId]) => projectId).sort()).toEqual(["project-a", "project-b"]);
    expect(vi.mocked(readThread).mock.calls.map(([threadId]) => threadId).sort()).toEqual(["run-a", "run-b"]);
  });

  // Spec: the full round's P1 and the orchestrator's decision 1: "the tab renders NOTHING of the page until the
  // thing's project is established".
  it("never shows a thing of another project under this project's address: the address becomes the thing's own", async () => {
    let answer: (run: { projectId: string }) => void = () => undefined;
    vi.mocked(readThread).mockImplementationOnce(() => new Promise((resolve) => { answer = resolve as never; }));
    const { routes } = await open(["/p/project-b/threads/run-a#4"]);
    expect(shown).toEqual([]);
    await act(async () => { answer({ projectId: "project-a" }); await Promise.resolve(); });
    await settle();
    expect(routes()).toEqual(["/p/project-a/threads/run-a#4"]);
    expect(shown.length).toBeGreaterThan(0);
    expect(shown.every((page) => page === "project-a:/threads/run-a")).toBe(true);
    // One read for the Run in this tab, before and after the move.
    expect(readThread).toHaveBeenCalledTimes(1);
  });

  // The orchestrator's decision 1: "say the measured request count for opening a document and a Run" (a Run: one, above).
  it("finds a document's project with two reads, its corpus and the corpus's project, and none again after the move", async () => {
    const { routes } = await open(["/p/project-b/documents/doc-1@v1"]);
    expect(routes()).toEqual(["/p/project-a/documents/doc-1@v1"]);
    expect(shown.every((page) => page === "project-a:/documents/doc-1@v1")).toBe(true);
    expect([vi.mocked(findDocumentCorpus).mock.calls.length, vi.mocked(readCorpusProject).mock.calls.length]).toEqual([1, 1]);
  });

  // Spec: the fix check of 19 Nov, P1: an item opens in a project that shows it, so its actions and comments are that project's.
  it("moves an item to a project that shows it, and keeps it in this project where this project pins it", async () => {
    const { routes } = await open(["/p/project-b/items/step@v2", "/p/project-b/items/shared@v2"]);
    expect(routes()).toEqual(["/p/project-a/items/step@v2", "/p/project-b/items/shared@v2"]);
    expect(shown).not.toContain("project-b:/items/step@v2");
  });

  it("says what could not be opened, and offers a retry for a failure, but never shows the page", async () => {
    vi.mocked(readThread).mockRejectedValueOnce(new UiErrorException(problem("resource_not_found", 404)));
    await open(["/p/project-b/threads/run-gone"]);
    expect(shown).toEqual([]);
    expect(container().textContent).toContain(i18n.t("projects.placeGate.title", { thing: i18n.t("projects.placeGate.things.run") }));
    // Not found is no failure: nothing to try again.
    expect([...container().querySelectorAll("button")].some((button) => button.textContent === i18n.t("errors.retry"))).toBe(false);
  });

  // Spec: P-B (a refusal says why and where), and the audit of 19 Nov: one notice for a project the person can't open.
  it("says a thing is in a project the person can't open, as a tab of that project does, and never shows the page", async () => {
    vi.mocked(readThread).mockRejectedValueOnce(new UiErrorException(problem("permission_denied", 403)));
    await open(["/p/project-b/threads/run-closed"]);
    expect(shown).toEqual([]);
    expect(container().textContent).toContain(i18n.t("projects.outOfReach.title"));
  });

  // Spec: R1-1 of the window-reach reviews: a refusal is about access, which the window's belief owns; the tab keeps
  // only where a thing lives, so a link refused before a grant opens on the person's next visit after it.
  it("opens a thing on the next visit in the same tab once the person was granted its project", async () => {
    vi.mocked(getReview).mockRejectedValueOnce(new UiErrorException(problem("permission_denied", 403)));
    const { controller } = await open(["/p/project-b/reviews/cs-1"]);
    expect(container().textContent).toContain(i18n.t("projects.outOfReach.title"));
    // Granted: the review's read now answers with its project.
    vi.mocked(getReview).mockResolvedValueOnce({ changeSet: { projectId: "project-b" } } as never);
    const tab = controller.getSnapshot().activeTab;
    for (const place of ["/p/project-b/documents", "/p/project-b/reviews/cs-1"]) {
      await act(async () => { controller.open(tab, place, "active"); await Promise.resolve(); });
      await settle();
    }
    expect(shown).toContain("project-b:/reviews/cs-1");
  });

  it("offers a retry when the check failed, and shows the page once it succeeds", async () => {
    vi.mocked(readThread).mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }));
    const { routes } = await open(["/p/project-b/threads/run-b"]);
    expect(shown).toEqual([]);
    const retry = [...container().querySelectorAll("button")].find((button) => button.textContent === i18n.t("errors.retry"));
    expect(retry).toBeDefined();
    await act(async () => { retry?.click(); await Promise.resolve(); });
    await settle();
    expect(routes()).toEqual(["/p/project-b/threads/run-b"]);
    expect(shown.at(-1)).toBe("project-b:/threads/run-b");
  });
});

/**
 * Every read a tab makes from now, sorted: a read of the gate's or the window's by its name and
 * what it names, and any other (a page's, a sidebar's) by the request that reached the network,
 * where it fails as offline.
 */
function recordReads(): () => string[] {
  const requests: string[] = [];
  // The window's live socket, which never opens here: what a page or sidebar follows over it counts as a read.
  const socket = { readyState: 0, send: () => undefined, close: () => undefined, addEventListener: () => undefined, removeEventListener: () => undefined };
  const client = new ThreadLiveClient({
    socketUrl: () => "ws://dmw.test/live",
    readEntries: (threadId) => { requests.push(`live entries ${threadId}`); return Promise.reject(new UiErrorException({ kind: "serverUnreachable" })); },
    onSessionEnded: () => undefined,
    createSocket: () => socket as unknown as WebSocket,
  });
  const followed = vi.spyOn(client, "watch");
  const listed = vi.spyOn(client, "watchProject");
  liveClient = client;
  vi.stubGlobal("fetch", (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(input instanceof Request ? input.url : String(input), "http://dmw.test");
    requests.push(`${init?.method ?? "GET"} ${url.pathname}`);
    return Promise.reject(new TypeError("offline"));
  });
  const named = { readThread, findDocumentCorpus, readCorpusProject, readSourceDocument, findLatestDocumentVersion, listCorpora };
  const live = () => [...followed.mock.calls.map(([threadId]) => `live Run ${threadId}`), ...listed.mock.calls.map(([projectId]) => `live Runs of ${projectId}`)];
  return () => [...Object.entries(named).flatMap(([name, read]) => vi.mocked(read).mock.calls.map((call) => `${name} ${JSON.stringify(call[0])}`)), ...live(), ...requests].sort();
}

/** The reads of `all` that `earlier` didn't hold, each counted. */
function readsAfter(all: readonly string[], earlier: readonly string[]): string[] {
  const held = [...earlier];
  return all.filter((read) => {
    const at = held.indexOf(read);
    if (at !== -1) held.splice(at, 1);
    return at === -1;
  });
}

// Spec: the fix check of 19 Nov (P2): the sidebar stood outside the gate and read a document of another project
// before its project was known; and the orchestrator's decision 1: "say the measured request count for opening a
// document and a Run", counted on the real pages and the real sidebar.
describe("what a tab reads to open a thing of another project under this project's address", () => {
  it("reads nothing of a Run, in its page or its sidebar, before its project is known, and then only in that project", async () => {
    sidebar.real = true;
    const reads = recordReads();
    let answer: (run: { projectId: string }) => void = () => undefined;
    vi.mocked(readThread).mockImplementation(() => Promise.reject(new UiErrorException({ kind: "serverUnreachable" })));
    vi.mocked(readThread).mockImplementationOnce(() => new Promise((resolve) => { answer = resolve as never; }));
    const { routes } = await open(["/p/project-b/threads/run-a"], TAB_ROUTES);
    const waiting = reads();
    await act(async () => { answer({ projectId: "project-a" }); await Promise.resolve(); });
    await settle();
    expect(routes()).toEqual(["/p/project-a/threads/run-a"]);
    // Waiting: the lookup, and this tab's own project's corpora (its scope's); nothing of the page or the sidebar.
    expect(waiting).toEqual(["listCorpora \"project-b\"", "readThread \"run-a\""]);
    // Then the page and the sidebar read, only in the Run's project; the page's overview is the Run's one more read.
    const opened = readsAfter(reads(), waiting);
    expect(opened.filter((read) => read.includes("project-b"))).toEqual([]);
    expect(opened.filter((read) => read === "readThread \"run-a\"")).toHaveLength(1);
    expect(opened).toEqual(expect.arrayContaining(["GET /api/projects/project-a/threads", "live Runs of project-a"]));
  });

  it("reads nothing of a document, in its page or its sidebar, before its project is known, and then only in that project", async () => {
    sidebar.real = true;
    const reads = recordReads();
    let answer: (corpus: string) => void = () => undefined;
    vi.mocked(findDocumentCorpus).mockImplementationOnce(() => new Promise((resolve) => { answer = resolve; }));
    const { routes } = await open(["/p/project-b/documents/doc-1@v1"], TAB_ROUTES);
    const waiting = reads();
    await act(async () => { answer("corpus-a"); await Promise.resolve(); });
    await settle();
    expect(routes()).toEqual(["/p/project-a/documents/doc-1@v1"]);
    // Waiting: the lookup's first read, and this tab's own project's corpora; nothing of the page or the sidebar.
    expect(waiting).toEqual(["findDocumentCorpus \"doc-1\"", "listCorpora \"project-b\""]);
    // Then the lookup's second read, and the page and the sidebar, only in the document's project; the lookup isn't read again.
    const opened = readsAfter(reads(), waiting);
    expect(opened.filter((read) => read.includes("project-b") || read.startsWith("findDocumentCorpus"))).toEqual([]);
    expect(opened).toEqual(expect.arrayContaining(["readCorpusProject \"corpus-a\"", "GET /api/corpora/corpus-a/versions/c1/documents", "readSourceDocument {\"documentId\":\"doc-1\",\"version\":\"v1\"}"]));
  });
});

// Spec: the fix check of 19 Nov: a lookup that never settles left the tab loading for good.
it("gives up on a lookup that never answers after its deadline, with a retry, and never shows the page", async () => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  // A read that waits on something no abort reaches (Sol r1 S1: the build check after a malformed answer).
  vi.mocked(readThread).mockImplementationOnce(() => new Promise(() => undefined));
  const { routes } = await open(["/p/project-b/threads/run-a"]);
  const retry = () => [...container().querySelectorAll("button")].some((button) => button.textContent === i18n.t("errors.retry"));
  expect(retry()).toBe(false);
  await act(async () => { await vi.advanceTimersByTimeAsync(PROJECT_LOOKUP_DEADLINE_MS); });
  await settle();
  expect(routes()).toEqual(["/p/project-b/threads/run-a"]);
  expect(shown).toEqual([]);
  expect(retry()).toBe(true);
});

// Spec: the orchestrator's decision 1 of 19 Nov ("a list read again keeps the page") and Sol r1 S4: renaming a
// project reads the list again; the tab keeps its place, its page and its sidebar, and asks nothing again.
it("keeps a tab's page when the window reads the project list again", async () => {
  await open(["/p/project-a/threads/run-a"]);
  const before = shown.length;
  await act(async () => { windowProjects?.reloadProjects(); await Promise.resolve(); });
  await settle();
  expect(shown.length).toBe(before);
  expect(readThread).toHaveBeenCalledTimes(1);
  // Sol r2 S4: a list read that fails keeps the place too; its project's scope still answers for itself.
  vi.mocked(listProjects).mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }));
  await act(async () => { windowProjects?.reloadProjects(); await Promise.resolve(); });
  await settle();
  expect(shown.length).toBe(before);
  expect(container().textContent).toContain("page project-a:/threads/run-a");
});

// Spec: the fix check of 19 Nov (P2): the Data model showing a Run's slice (F95) showed another project's Run over this project's data model.
it("opens the Data model showing a Run's slice in the Run's project", async () => {
  const { routes } = await open(["/p/project-b/data-model?slice=run-a.4"]);
  expect(routes()).toEqual(["/p/project-a/data-model?slice=run-a.4"]);
  expect(shown).not.toContain("project-b:/data-model");
});

// Spec: the fix check of 19 Nov (P3): an old address's redirect dropped the view its query named.
it("keeps the view an old address names when it redirects to the page that replaced it", async () => {
  const { routes } = await open(["/p/project-a/data-model/checks?display=raw"], TAB_ROUTES);
  expect(routes()).toEqual(["/p/project-a/data-model?display=raw"]);
});

// Spec: the orchestrator's decision 2 of 19 Nov: old addresses, three outcomes told apart: a section opens in the
// default project; a thing in its own project, terms, data model versions, items and process schemas too; a failed
// resolution says so with a retry, never treated as "no project".
describe("an address from before Q-37", () => {
  const preparation = `/threads/new?${new URLSearchParams({ intent: JSON.stringify({ kind: "import", projectId: "project-a", returnTo: null, corpusId: null }), request: "r1" }).toString()}`;
  const cases: [string, string][] = [
    ["/threads/run-a#4", "/p/project-a/threads/run-a#4"],
    ["/threads/run-a/graph", "/p/project-a/threads/run-a/graph"],
    ["/data-model/instances/run-a/4", "/p/project-a/data-model/instances/run-a/4"],
    ["/data-model/instances/run-a/4?revision=2", "/p/project-a/data-model/instances/run-a/4?revision=2"],
    [preparation, `/p/project-a${preparation}`],
    ["/batches/batch-1", "/p/project-a/batches/batch-1"],
    ["/reviews/change-1", "/p/project-a/reviews/change-1"],
    ["/import-proposals/change-2", "/p/project-a/import-proposals/change-2"],
    ["/data-model/releases/dataset-1", "/p/project-a/data-model/releases/dataset-1"],
    ["/sources/doc-1@v1", "/p/project-a/documents/doc-1@v1"],
    ["/data-model/c0ffee", "/p/project-a/data-model/c0ffee"],
    ["/data-model/c0ffee/terms/term", "/p/project-a/data-model/c0ffee/terms/term"],
    ["/documents", "/p/project-b/documents"],
    ["/items/step@v2", "/p/project-a/items/step@v2"],
    ["/workflows/flow@v3", "/p/project-a/workflows/flow@v3"],
    ["/items/shared@v2", "/p/project-b/items/shared@v2"],
  ];

  it.each(cases)("opens %s in its own project, a section in the project last worked in", async (old, expected) => {
    rememberLastProject("project-b");
    const { routes } = await open([old]);
    expect(routes()).toEqual([expected]);
  });

  // Spec: A-B18: the person's own memories are of every project, so no address of theirs names or asks for one.
  it.each(["/profile/memories", "/p/project-a/profile/memories"])("opens %s outside every project", async (old) => {
    const { routes } = await open([old], { inProject: PAGES.inProject, outside: PAGES.inProject });
    expect(routes()).toEqual(["/profile/memories"]);
    expect(new Set(shown)).toEqual(new Set(["none:/profile/memories"]));
  });

  // An item two projects show, and no project last worked in: never a guess between them.
  it("lets the person choose between the projects that show an item", async () => {
    const { routes } = await open(["/items/shared@v2"]);
    expect(routes()).toEqual(["/items/shared@v2"]);
    expect(container().textContent).toContain(i18n.t("projects.placeChooser.title"));
  });

  // The Workflow view's old address of a Run (F103) names the Run: it opens that Run's graph in the Run's project.
  it("opens a Run named by an old Workflow address in the Run's project, without asking", async () => {
    rememberLastProject("project-b");
    const { routes } = await open(["/workflows/flow@v3?thread=run-a"]);
    expect(routes()).toEqual(["/p/project-a/threads/run-a/graph"]);
  });

  it("says a failed check is a failure, with a retry, and never opens the project last worked in", async () => {
    rememberLastProject("project-b");
    vi.mocked(readThread).mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }));
    const { routes } = await open(["/threads/run-a"]);
    expect(routes()).toEqual(["/threads/run-a"]);
    expect([...container().querySelectorAll("button")].some((button) => button.textContent === i18n.t("errors.retry"))).toBe(true);
  });

  // Spec: the owner's answer of 19 Nov: "never lose a person's open tabs"; a layout saved before Q-37 comes back
  // through the real route tables, each tab in its own project.
  it("brings a layout saved before Q-37 back through the real pages, each tab in its own project", async () => {
    // Saved by the workspace before Q-37: its tabs' addresses name no project.
    const savedWindow = createMemoryRouter([{ id: "workspace", path: "*" }], { initialEntries: ["/documents"] });
    const before = new WorkspaceController({ router: savedWindow, isWorkspacePath: () => true }, STORAGE_KEY, true, null);
    const detachBefore = before.attach();
    before.open(before.getSnapshot().activeTab, "/threads/run-a#4", "newTab");
    before.open(before.getSnapshot().activeTab, "/profile", "newTab");
    expect(before.getSnapshot().openRoutes).toEqual(["/documents", "/threads/run-a#4", "/profile"]);
    detachBefore();

    rememberLastProject("project-b");
    const restored = await open(["/threads/run-a#4"], TAB_ROUTES);
    expect(restored.routes()).toEqual(["/p/project-b/documents", "/p/project-a/threads/run-a#4", "/profile"]);
    expect(restored.address()).toBe("/p/project-a/threads/run-a#4");
  });
});

// Spec: the orchestrator's decision 5 of 19 Nov: "A refused project shares one verdict with the chrome: its name
// does not show in a chip, a hover card, a title or the chooser."
it("names a project the server refused nowhere: not in the window's list, and not in its tab's title", async () => {
  function Settings() {
    useTabTitle({ kind: "other", name: "Settings of Fictional project-b" });
    return createElement(Page);
  }
  const { controller } = await open(["/p/project-b/settings"], { inProject: [{ path: "*", element: createElement(Settings) }], outside: [] });
  expect(controller.listTabs().map(({ name }) => name)).toEqual(["Settings of Fictional project-b"]);
  expect(container().textContent).toContain("Fictional project-b");

  // Access ends, and the project's next read says so.
  vi.mocked(readProject).mockRejectedValue(new UiErrorException(problem("permission_denied", 403)));
  await act(async () => { windowProjects?.decisionsChanged("project-b"); await Promise.resolve(); });
  await settle();
  expect(container().textContent).toContain(i18n.t("projects.outOfReach.title"));
  expect(container().textContent).not.toContain("Fictional project-b");
  expect(controller.listTabs().map(({ name }) => name).join(" ")).not.toContain("Fictional project-b");
});

// Spec: Q-37 and the full round's missing test: a draft kept when the tab would move to another project keeps its page.
it("keeps a draft and its page when the person keeps it, instead of moving the tab to another project", async () => {
  let mounts = 0;
  let edit: (text: string) => void = () => undefined;
  function Draft() {
    const [text, setText] = useState("");
    useUnsavedDraft(text);
    const counted = useRef(false);
    useEffect(() => {
      if (!counted.current) { counted.current = true; mounts += 1; }
      edit = setText;
    }, []);
    return createElement(Page);
  }
  const { controller, address } = await open(["/p/project-a/documents"], { inProject: [{ path: "*", element: createElement(Draft) }], outside: [] });
  const tab = controller.getSnapshot().activeTab;
  // An edit the person made and has not saved.
  await act(async () => { edit("A fictional unsaved edit"); await Promise.resolve(); });
  await act(async () => { controller.moveActiveToProject("project-b"); await Promise.resolve(); });
  await settle();
  const keep = [...container().querySelectorAll("button")].find((button) => button.textContent === i18n.t("authoring.unsaved.keep"));
  expect(keep).toBeDefined();
  await act(async () => { keep?.click(); await Promise.resolve(); });
  await settle();
  expect(controller.getSnapshot().tabProjects[tab]).toBe("project-a");
  expect(address()).toBe("/p/project-a/documents");
  expect(mounts).toBe(1);
});

// Spec: NFR-5 and A-B10 (case 4 of P18's note): a page whose route has no boundary of its own fails into the tab's
// frame route, which shows the app's frame error, never React Router's own.
it("says an error that reaches the tab's frame with the app's frame error page", async () => {
  const logged = vi.spyOn(console, "error").mockImplementation(() => undefined);
  function Throws(): never { throw new Error("Fictional render failure"); }
  const frameError = createElement("p", null, "Fictional frame error");
  const routes: TabRoutes = { inProject: [{ path: "*", element: createElement(Throws) }], outside: [], frameError };
  await open(["/p/project-a/documents"], routes);
  expect(container().textContent).toContain("Fictional frame error");
  // The app's own tabs give the frame the route error page, as a work tab's.
  expect(TAB_ROUTES.frameError).toMatchObject({ props: { place: "tab" } });
  logged.mockRestore();
});

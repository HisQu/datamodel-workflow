// @vitest-environment happy-dom
import { ArchiveBoxIcon } from "@heroicons/react/24/outline";
import { act, createElement, useSyncExternalStore } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { batchLine, batchListing, heldListingReads } from "../api/threads/batchListingFixture";
import { listThreads } from "../api/threads/threadsApi";
import { UiErrorException } from "../errors/uiError";
import { READ_THROUGH, SourceDocumentContext } from "../features/sources";
import { ThreadLiveClient, ThreadLiveContext } from "../features/threads";
import i18n from "../i18n";
import ProjectProvider from "../projects/ProjectProvider";
import { HOME_PATH, ROUTE_PATTERNS } from "../shared/routing/appPaths";
import { layoutString, routeIcon } from "../shell/workspace/tabs/tabLabels";
import TabHost from "../shell/workspace/tabs/TabHost";
import { startInAnotherProject } from "../shell/workspace/workspaceAddress";
import { WorkspaceController } from "../shell/workspace/workspaceController";
import { TAB_ROUTES } from "./appRoutes";

/**
 * Spec: `docs/components/workflows.md`, As built: batch runs: the project's batches stand in the Runs sidebar through
 * every state of its Runs, and beside an open batch; a row opens as any link to content does (F140); a pause on its
 * page is followed by one read, shown wherever the list is. The app's own tabs, sidebar and pages. Fictional data only.
 */
const served = vi.hoisted(() => ({
  project: { projectId: "chronicle", name: "Fictional chronicle", installationOwned: false, basis: null },
  allowed: { refusal: null, concern: null, remedy: null, projectId: "chronicle" },
  at: "2026-11-05T12:00:00Z",
  /** The module, with `over` in place of what it exports. */
  but: (over: object) => async (original: () => Promise<unknown>) => ({ ...((await original()) as object), ...over }),
}));
vi.mock("../api/threads/threadsApi", served.but({ listThreads: vi.fn() }));
vi.mock("../session/sessionMachine", served.but({ sessionDecision: () => served.allowed }));
vi.mock("../session/sessionContext", () => ({
  useSession: () => ({ session: { status: "signedIn", session: { account: { userId: "ada" } } } }),
}));
vi.mock("../api/projectsApi", () => {
  const overview = { project: served.project, decisions: new Map([["propose_change", served.allowed]]) };
  return { listProjects: () => Promise.resolve([served.project]), readProject: () => Promise.resolve(overview) };
});
vi.mock("../api/threads/placementsApi", () => ({
  listThreadPlacements: () => Promise.resolve([{ threadId: "pin", state: "active", pinnedAt: served.at }]),
}));
vi.mock("../api/content/reviewCollaborationApi", () => {
  const review = { changeSet: { changeSetId: "review", title: "Fictional review", openedAt: served.at } };
  const knowledgeData = { waitingForMe: [], myProposals: [] };
  const inbox = { waitingForMe: [{ review, run: null }], sentBackToMe: [], myOpenProposals: [], knowledgeData };
  return { getInbox: () => Promise.resolve({ ...inbox, runsWaitingForYou: new Set() }) };
});

const run = (threadId: string) => {
  const projection = { display_status: "done", waited_on_status: "done" };
  const times = { createdAt: served.at, lastEntryAt: served.at, lastEntryNumber: 1 };
  return { threadId, title: `Fictional ${threadId}`, host: "ada", state: "saved", parent: null, projection, ...times };
};
const settings = { concurrency: null, human_steps: "queue", change_sets: { mode: "per_item" } };
const usage = { turns: 0, input_tokens: null, output_tokens: null, cost: {} };
const times = { started_at: null, finished_at: null, average_item_seconds: null, estimated_remaining_seconds: null };
const host = { connector_id: "pc", connector_online: true, route_condition: "usable", held: false, held_until: null };
const batch = (state: string) => {
  const about = { project_id: "chronicle", corpus_version: "corpus@1", settings, usage, concurrency: 1, chunks: [] };
  return { ...batchLine("charters", { state }), ...about, ...times, ...host };
};

let root: Root;
let detach: () => void;
let reads: ReturnType<typeof heldListingReads>;
let answerWrite: (response: Response) => void;
const settle = () =>
  act(async () => {
    for (let turn = 0; turn < 8; turn++) await new Promise((resolve) => setTimeout(resolve, 0));
  });
/** Every other request: a pause waits for `answerWrite`, a batch's own read answers at once. */
function elsewhere(path: string): Promise<Response> {
  if (path.endsWith("/pause")) return new Promise((resolve) => (answerWrite = resolve));
  return /\/batches\/\w+$/.test(path) && !path.includes("/projects/")
    ? Promise.resolve(Response.json(batch("running")))
    : Promise.reject(new TypeError("offline"));
}

function Tabs({ controller }: { controller: WorkspaceController }) {
  useSyncExternalStore(controller.subscribe, controller.getSnapshot);
  const host = (id: string) => createElement(TabHost, { controller, tabId: id, tabRoutes: TAB_ROUTES });
  return controller.listTabs().map(({ id }) => createElement("div", { key: id, id }, host(id)));
}
async function open(place: string, inNewTab = true) {
  const router = createMemoryRouter([{ id: "workspace", path: "*" }], { initialEntries: [`/p/chronicle${place}`] });
  const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, "fictional-tabs", inNewTab, null);
  detach = controller.attach();
  root = createRoot(document.body.appendChild(document.createElement("div")));
  const socket = Object.assign(new EventTarget(), { readyState: 0, close: () => undefined });
  const client = new ThreadLiveClient({
    socketUrl: () => "ws://dmw.test/live",
    readEntries: () => Promise.reject(new TypeError("offline")),
    onSessionEnded: () => undefined,
    createSocket: () => socket as unknown as WebSocket,
  });
  const tabs = createElement(
    SourceDocumentContext.Provider,
    { value: READ_THROUGH },
    createElement(Tabs, { controller }),
  );
  const window = createElement(ProjectProvider, { workedIn: null, children: tabs });
  act(() => {
    root.render(createElement(ThreadLiveContext.Provider, { value: client }, window));
  });
  await settle();
  const active = () => controller.getSnapshot().activeTab;
  const go = async (route: string, placement: "newTab" | "active") => {
    act(() => {
      controller.open(active(), route, placement);
    });
    await settle();
  };
  return { active, go, routes: () => controller.getSnapshot().openRoutes };
}
const sidebar = () => document.querySelector("aside");
const ROW = "a[href$='/batches/charters']";
const click = async (within: Element | null | undefined, selector: string, text = "") => {
  act(() => {
    const found = [...(within?.querySelectorAll<HTMLElement>(selector) ?? [])];
    found.find(({ textContent }) => textContent.includes(text))?.click();
  });
  await settle();
};
const search = async (text: string) => {
  const input = sidebar()?.querySelector<HTMLInputElement>("input[type=search]");
  vi.useFakeTimers();
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, text);
    input?.dispatchEvent(new Event("input", { bubbles: true }));
    await vi.advanceTimersByTimeAsync(300);
  });
  vi.useRealTimers();
  await settle();
};

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  localStorage.clear();
  await i18n.changeLanguage("en");
  reads = heldListingReads(elsewhere);
  vi.mocked(listThreads).mockResolvedValue([]);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  detach();
  document.body.replaceChildren();
  vi.unstubAllGlobals();
});

it("keeps one list from one read, between what waits and the active Runs, however the Runs' read goes", async () => {
  const answers: { resolve: (runs: never) => void; reject: (error: Error) => void }[] = [];
  vi.mocked(listThreads).mockImplementation(() => new Promise((resolve, reject) => answers.push({ resolve, reject })));
  await open("/batches/seals");
  answers[0]?.reject(new UiErrorException({ kind: "serverUnreachable" }));
  await settle();
  await reads[0]?.answer(batchListing([batchLine("charters")]));
  await click(sidebar(), "button", "Batches (1)");
  const row = sidebar()?.querySelector(ROW);
  expect(row?.textContent).toContain("Fictional charters");
  await click(sidebar(), "button", i18n.t("errors.retry"));
  answers[1]?.resolve([run("pin"), run("active")] as never);
  await settle();
  const order = /Fictional pin.*Fictional review.*Batches \(1\).*Fictional charters.*Fictional active/s;
  expect(sidebar()?.textContent).toMatch(order);
  // The same row all along: nothing mounted it, or read the listing, anew.
  expect([sidebar()?.querySelector(ROW) === row, reads.length]).toEqual([true, 1]);
});

it("shows with no Runs, not while they are searched or filtered, and not without a batch", async () => {
  await open("/batches/seals?workflow=fictional-schema@1");
  await search("charters");
  await search("");
  expect(reads).toEqual([]);
  await click(sidebar(), `[aria-label="${i18n.t("threads.list.allRuns")}"]`);
  await reads[0]?.answer(batchListing([batchLine("charters")]));
  expect(sidebar()?.textContent).toContain("Batches (1)");
  await search("charters");
  expect(sidebar()?.textContent).not.toContain("Batches");
  await search("");
  await reads[1]?.answer(batchListing([batchLine("charters")]));
  expect(sidebar()?.textContent).toContain("Batches (1)");
  window.dispatchEvent(new Event("focus"));
  await reads[2]?.answer(batchListing([]));
  expect(sidebar()?.textContent).not.toContain("Batches");
});

it.each([
  ["/batches/seals", true],
  ["/batches/seals", false],
  ["/documents", true],
  ["/documents", false],
])(
  "opens a batch from %s as the account prefers (new tab: %s), and focuses the tab already on it",
  async (from, inNewTab) => {
    const { active, go, routes } = await open(from, inNewTab);
    await reads[0]?.answer(batchListing([batchLine("charters")]));
    if (from === "/batches/seals") await click(sidebar(), "button", "Batches (1)");
    const caller = active();
    await click(document.getElementById(caller), ROW);
    expect(routes()).toEqual([...(inNewTab ? [`/p/chronicle${from}`] : []), "/p/chronicle/batches/charters"]);
    const batchTab = active();
    expect(batchTab === caller).toBe(!inNewTab);
    await go(from, "newTab");
    // In place, the gate took the sidebar away until the batch's project was known: the list is read anew.
    await reads.at(-1)?.answer(batchListing([batchLine("charters")]));
    const before = routes();
    await click(document.getElementById(active()), ROW);
    expect([active(), routes()]).toEqual([batchTab, before]);
  },
);

it("puts the Runs sidebar beside a batch, its row marked, and none beside its assembled document", async () => {
  const { go } = await open("/batches/charters");
  await reads[0]?.answer(batchListing([batchLine("charters")]));
  expect(sidebar()?.querySelector("[aria-current=page]")?.textContent).toContain("Fictional charters");
  const address = "/p/chronicle/batches/charters";
  expect(layoutString(address, i18n.t)).toBe(i18n.t("shell.tabs.page.batch"));
  expect([routeIcon(address), startInAnotherProject("/batches/charters")]).toEqual([ArchiveBoxIcon, HOME_PATH]);
  const assembled = Object.values(ROUTE_PATTERNS).find((route) => route.startsWith("/batches/:batchId/")) ?? "";
  await go(assembled.replace(/:\w+/g, "charters"), "active");
  expect(sidebar()).toBeNull();
});

it("reads the lists again once, after a pause on the batch's page has answered", async () => {
  const { go } = await open("/batches/charters");
  await go("/documents", "newTab");
  await reads[0]?.answer(batchListing([batchLine("charters")]));
  // A closed sidebar still follows, so it is current when opened.
  await click(sidebar(), `[aria-label="${i18n.t("shell.closeSidebar")}"]`);
  await click(document.body, "button", i18n.t("batches.control.pause"));
  expect(reads).toHaveLength(1);
  answerWrite(Response.json(batch("paused")));
  await settle();
  expect(reads).toHaveLength(2);
  await reads[1]?.answer(batchListing([batchLine("charters"), batchLine("seals")]));
  // Beside the batch's page, and on the Documents page in the other tab.
  const lists = [...document.querySelectorAll("button[aria-expanded]")].map(({ textContent }) => textContent);
  expect(lists.filter((title) => title.startsWith("Batches"))).toEqual(["Batches (2)", "Batches (2)"]);
});

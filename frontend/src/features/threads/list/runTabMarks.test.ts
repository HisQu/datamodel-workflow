// @vitest-environment happy-dom
import { act, createElement, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { refused } from "../../../api/access/decisionFixtures";
import { getInbox, type Inbox } from "../../../api/content/reviewCollaborationApi";
import { listProjects, readProject } from "../../../api/projectsApi";
import type { ThreadDisplayStatus, ThreadListing } from "../../../api/threads/liveMessages";
import { listThreads } from "../../../api/threads/threadsApi";
import i18n from "../../../i18n";
import { useProjectList } from "../../../projects/projectContext";
import ProjectProvider from "../../../projects/ProjectProvider";
import ProjectScopeProvider from "../../../projects/ProjectScopeProvider";
import { CHRONICLE, ChronicleServer, settle, WORKSHOP } from "../../../projects/windowReachServer";
import { appPaths, placeAddress } from "../../../shared/routing/appPaths";
import TabLayoutView from "../../../shell/workspace/tabs/TabLayoutView";
import { WorkspaceController } from "../../../shell/workspace/workspaceController";
import { fakeSockets, type FakeSocket } from "../live/liveSocketDouble";
import ThreadLiveProvider from "../live/ThreadLiveProvider";
import RunsWaitingBadge from "./RunsWaitingBadge";

/**
 * Spec: IM-SHELL ("each tab shows its kind, its state mark (running, waits for you, failed)") for the project worked
 * in, from what the window holds already: the list the top bar's badge follows and the inbox it counts. The real strip,
 * badge, live client and providers, over doubles of the server's answers. Fictional data.
 */

vi.mock("../../../shell/workspace/tabs/TabHost", () => ({ default: () => null }));
vi.mock("../../../api/projectsApi", () => ({ listProjects: vi.fn(), readProject: vi.fn() }));
vi.mock("../../../api/content/reviewCollaborationApi", () => ({ getInbox: vi.fn() }));
vi.mock("../../../api/threads/threadsApi", async (original) => ({
  ...(await original<object>()),
  listThreads: vi.fn(),
}));
vi.mock("../../../session/sessionContext", () => ({ useSession: () => ({ session: null }) }));
vi.mock("../../../session/sessionMachine", () => ({ sessionDecision: () => refused() }));
vi.mock("../../../serverStatus/appBuild", async (original) => ({
  ...(await original<object>()),
  servedBuildIsNewer: () => Promise.resolve(false),
}));

const runId = (index: number) => `0192f0c6-3333-7000-8000-00000000000${String(index)}`;
const [WORKING, ASKS_ME, FAILED, DONE, ELSEWHERE] = [1, 2, 3, 4, 5].map(runId) as [
  string,
  string,
  string,
  string,
  string,
];

/** A line of the Runs list; `waited` is what it shows someone it waits for. */
function line(threadId: string, shown: ThreadDisplayStatus, waited = shown, revision = 1): ThreadListing {
  const at = "2026-12-01T12:00:00Z";
  return {
    thread_id: threadId,
    project_id: threadId === ELSEWHERE ? WORKSHOP.projectId : CHRONICLE.projectId,
    title: "Fictional charter",
    parent: null,
    state: "saved",
    host: "0192f0c6-4444-7000-8000-000000000001",
    last_entry_number: 1,
    last_entry_at: at,
    created_at: at,
    can_settle: true,
    can_snooze: true,
    latest_turn_requested_at: null,
    latest_turn_finished_at: null,
    latest_person_written_at: null,
    projection: { revision, through_entry: 1, display_status: shown, waited_on_status: waited },
  };
}
const LINES = [line(WORKING, "working"), line(ASKS_ME, "ready", "input"), line(FAILED, "failed"), line(DONE, "done")];

let server: ChronicleServer;
let sockets: FakeSocket[];
let controller: WorkspaceController;
let detach: () => void;
let root: Root;
let host: HTMLDivElement;

beforeEach(async () => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  server = new ChronicleServer();
  server.set(true);
  vi.mocked(listProjects).mockImplementation(server.listProjects);
  vi.mocked(readProject).mockImplementation(server.readProject);
  vi.mocked(listThreads).mockReset().mockResolvedValue([]);
  vi.mocked(getInbox)
    .mockReset()
    .mockResolvedValue({
      waitingForMe: [],
      sentBackToMe: [],
      knowledgeData: { waitingForMe: [], myProposals: [] },
      runsWaitingForYou: new Set([ASKS_ME]),
    } as unknown as Inbox);
  const { made, createSocket } = fakeSockets((socket, message) => {
    if (message.type !== "subscribe_project") return;
    const threads = message.project_id === CHRONICLE.projectId ? LINES : [line(ELSEWHERE, "working")];
    socket.fire("message", {
      data: JSON.stringify({ type: "thread_list", project_id: message.project_id, threads }),
    });
  });
  sockets = made;
  const Socket = vi.fn(function () {
    return createSocket();
  });
  vi.stubGlobal("WebSocket", Object.assign(Socket, { OPEN: 1, CLOSED: 3 }));

  const address = (threadId: string) =>
    placeAddress(threadId === ELSEWHERE ? WORKSHOP.projectId : CHRONICLE.projectId, appPaths.thread(threadId));
  const router = createMemoryRouter([{ path: "*" }], { initialEntries: [address(WORKING)] });
  controller = new WorkspaceController({ router, isWorkspacePath: () => true }, "fictional-marks");
  detach = controller.attach();
  const first = controller.getSnapshot().activeTab;
  for (const run of [ASKS_ME, FAILED, DONE, ELSEWHERE]) controller.open(first, address(run), "newTab");
  controller.selectTab(first);
  host = document.body.appendChild(document.createElement("div"));
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  detach();
  host.remove();
  localStorage.clear();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

/** Reads the window's project list again, as a rename does. */
let reload: () => void;
function Reloader() {
  const { reloadProjects } = useProjectList();
  useEffect(() => {
    reload = reloadProjects;
  }, [reloadProjects]);
  return null;
}
/** The window with the top bar's badge, the strip, or both, once every answer it waits for has come. */
async function show(parts: { readonly badge: boolean; readonly strip: boolean }) {
  const strip = createElement(TabLayoutView, { key: "strip", controller, tabRoutes: { inProject: [], outside: [] } });
  const scope = createElement(ProjectScopeProvider, {
    projectId: CHRONICLE.projectId,
    outOfReach: null,
    children: [
      createElement(Reloader, { key: "reloader" }),
      parts.badge ? createElement(RunsWaitingBadge, { key: "badge" }) : null,
      parts.strip ? strip : null,
    ],
  });
  act(() => {
    root.render(
      createElement(ThreadLiveProvider, null, createElement(ProjectProvider, { workedIn: null, children: scope })),
    );
  });
  await pass(5);
}
async function pass(seconds: number) {
  for (let second = 0; second < seconds; second += 1) {
    act(() => {
      for (const socket of sockets) if (socket.readyState === 0) socket.fire("open");
    });
    await settle();
    for (const index of server.pending()) await server.arrive(index);
    await act(() => vi.advanceTimersByTimeAsync(1000));
  }
}
/** What the window asked for: sockets, what was sent over them, inboxes, Runs lists, and project reads. */
const asked = () => ({
  sockets: sockets.length,
  sent: sockets.flatMap(({ sent }) => sent).length,
  inboxes: vi.mocked(getInbox).mock.calls.length,
  runs: vi.mocked(listThreads).mock.calls.length,
  projects: server.sent.length,
});
/** Each tab's name to a screen reader, in strip order, without the page kind they share. */
const names = () =>
  [...host.querySelectorAll("[role='tab']")].map((tab) => tab.getAttribute("aria-label")?.replace(/^Run(, )?/, ""));

it("marks what runs, waits for the person and failed in the project worked in, asking for nothing", async () => {
  await show({ badge: true, strip: false });
  const before = asked();
  expect(before).toMatchObject({ sockets: 1, sent: 1, runs: 0 });

  await show({ badge: true, strip: true });
  // The done Run is quiet, and the other project's isn't marked, though it runs.
  expect(names()).toEqual(["Working", "Input", "Failed", "", ""]);
  const tabs = [...host.querySelectorAll("[role='tab'] [data-tab-id]")];
  expect(tabs.map((tab) => tab.children.length - 1)).toEqual([1, 1, 1, 0, 0]);
  expect(asked()).toEqual(before);

  // Colour alone never says it: the hint does, in the Runs list's word.
  act(() => {
    tabs[1]?.dispatchEvent(new MouseEvent("mouseover", { bubbles: true, relatedTarget: document.body }));
  });
  await pass(1);
  expect(document.querySelector(".app-anchored-tooltip")?.textContent).toContain("Run · Input");

  // At rest: a quiet minute asks for nothing more.
  await pass(60);
  expect(asked()).toEqual(before);
});

it("asks for nothing by itself: with no badge beside it, the strip marks nothing and follows no list", async () => {
  await show({ badge: false, strip: true });
  expect(names()).toEqual(["", "", "", "", ""]);
  expect(asked()).toMatchObject({ sockets: 0, sent: 0, inboxes: 0, runs: 0 });
});

it("follows the list, and marks nothing while the list isn't current", async () => {
  await show({ badge: true, strip: true });
  const thread = line(DONE, "failed", "failed", 2);
  act(() => {
    const data = JSON.stringify({ type: "thread_listed", project_id: CHRONICLE.projectId, thread });
    sockets.at(-1)?.fire("message", { data });
  });
  expect(names()).toEqual(["Working", "Input", "Failed", "Failed", ""]);
  act(() => {
    sockets.at(-1)?.fire("close", { code: 1006 });
  });
  expect(names()).toEqual(["", "", "", "", ""]);
});

// Spec: GS-8: what the window believes refused is told nowhere, though the live connection still stands.
it("marks nothing once the window learns that the person can't open the project", async () => {
  await show({ badge: true, strip: true });
  expect(names()[0]).toBe("Working");
  server.set(false);
  act(() => {
    reload();
  });
  await pass(2);
  expect(sockets.at(-1)?.readyState).toBe(1);
  expect(names()).toEqual(["", "", "", "", ""]);
});

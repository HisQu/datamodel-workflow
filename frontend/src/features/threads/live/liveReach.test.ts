// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { refused } from "../../../api/access/decisionFixtures";
import { listWaitingScopes } from "../../../api/access/accessRequestsApi";
import { getInbox, type Inbox } from "../../../api/content/reviewCollaborationApi";
import { listProjects, readProject } from "../../../api/projectsApi";
import { listIncomingHostOffers } from "../../../api/threads/threadHostingApi";
import { listThreads } from "../../../api/threads/threadsApi";
import i18n from "../../../i18n";
import { useProjectList } from "../../../projects/projectContext";
import ProjectProvider from "../../../projects/ProjectProvider";
import ProjectScopeProvider from "../../../projects/ProjectScopeProvider";
import { CHRONICLE, ChronicleServer, settle, WORKSHOP } from "../../../projects/windowReachServer";
import ToDecideBadge from "../../../shell/ToDecideBadge";
import { useProjectThreads } from "../data/useProjectThreads";
import RunsWaitingBadge from "../list/RunsWaitingBadge";
import { fakeSockets, liveError, type FakeSocket } from "./liveSocketDouble";
import ThreadLiveProvider from "./ThreadLiveProvider";
import { useLiveProject, useWatchThread } from "./threadLiveContext";

/**
 * Spec: web-app.md WA-15, threads.md T-15: a window that follows two projects live and loses one, or a single Run of
 * one, learns it from the live connection alone, goes on following the rest, and comes to rest. The real providers, the
 * top bar's counts and the Runs list's reader, over doubles of the server's answers. Fictional data.
 */

vi.mock("../../../api/projectsApi", () => ({ listProjects: vi.fn(), readProject: vi.fn() }));
vi.mock("../../../api/access/accessRequestsApi", () => ({ listWaitingScopes: vi.fn() }));
vi.mock("../../../api/threads/threadHostingApi", () => ({ listIncomingHostOffers: vi.fn() }));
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

const RUN = "0192f0c6-3333-7000-8000-000000000001";
let server: ChronicleServer;
let sockets: FakeSocket[];
let runReadable: boolean;
let root: Root;
let host: HTMLDivElement;

/** A project's Runs list: how it is followed, and how often the server said over it that something changed. */
function Runs({ projectId }: { projectId: string }) {
  useProjectThreads(projectId);
  const followed = useLiveProject(projectId, 50);
  return createElement("p", { id: projectId }, `${followed?.delivery ?? "-"} ${String(followed?.placementsChanged)}`);
}
function OpenRun() {
  useWatchThread(RUN, 0);
  return null;
}
function Names() {
  const { projects } = useProjectList();
  return projects.status === "loaded" ? projects.value.map(({ name }) => name).join(",") : projects.status;
}
const tab = (projectId: string, ...pages: ReactNode[]) =>
  createElement(ProjectScopeProvider, {
    key: projectId,
    projectId,
    outOfReach: () => "out of reach",
    children: [createElement(Runs, { key: "runs", projectId }), ...pages],
  });

beforeEach(async () => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  server = new ChronicleServer();
  server.set(true);
  runReadable = true;
  vi.mocked(listProjects).mockImplementation(server.listProjects);
  vi.mocked(readProject).mockImplementation(server.readProject);
  vi.mocked(listWaitingScopes).mockResolvedValue([]);
  vi.mocked(listIncomingHostOffers).mockResolvedValue([]);
  vi.mocked(getInbox).mockResolvedValue({
    waitingForMe: [],
    sentBackToMe: [],
    knowledgeData: { waitingForMe: [], myProposals: [] },
  } as unknown as Inbox);
  vi.mocked(listThreads).mockReset().mockResolvedValue([]);
  // As `live_socket.py` does: what the person may not read is refused by itself, and never followed.
  const { made, createSocket } = fakeSockets((socket, message) => {
    if (message.type === "subscribe_project") {
      const lost = message.project_id === CHRONICLE.projectId && !server.readable;
      const list = { type: "thread_list", project_id: message.project_id, threads: [] };
      socket.fire("message", {
        data: lost ? liveError({ project_id: message.project_id }, "resource_not_found", 404) : JSON.stringify(list),
      });
    }
    if (message.type === "subscribe" && !runReadable)
      socket.fire("message", { data: liveError({ thread_id: message.thread_id }, "resource_not_found", 404) });
  });
  sockets = made;
  // The browser's constructor, whose constants the client reads.
  const Socket = vi.fn(function () {
    return createSocket();
  });
  vi.stubGlobal("WebSocket", Object.assign(Socket, { OPEN: 1, CLOSED: 3 }));
  host = document.createElement("div");
  root = createRoot(host);
  act(() => {
    root.render(
      createElement(
        ThreadLiveProvider,
        null,
        createElement(ProjectProvider, {
          workedIn: null,
          children: [
            createElement("nav", { key: "names" }, createElement(Names)),
            // The top bar's scope is the active tab's project, and stays when that is refused (`AppShell`).
            createElement(ProjectScopeProvider, {
              key: "top bar",
              projectId: CHRONICLE.projectId,
              outOfReach: null,
              children: [
                createElement(ToDecideBadge, { key: "decide" }),
                createElement(RunsWaitingBadge, { key: "runs" }),
              ],
            }),
            tab(CHRONICLE.projectId, createElement(OpenRun, { key: "run" })),
            tab(WORKSHOP.projectId),
          ],
        }),
      ),
    );
  });
  await pass(40);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

/** Time passes; the server answers each read, and opens each new socket, within the second. */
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
/** The server's check finds something followed that the person may no longer read. */
function closesForLostAccess() {
  act(() => {
    sockets.at(-1)?.fire("close", { code: 4403 });
  });
}
const names = () => host.querySelector("nav")?.textContent;
const runs = (projectId: string) => host.querySelector(`[id="${projectId}"]`)?.textContent;
/** All that a loss makes the window ask for: sockets and what is sent over them, lists, overviews, Runs lists. */
const asked = () => [
  sockets.length,
  sockets.flatMap(({ sent }) => sent).length,
  server.sent.length,
  vi.mocked(listThreads).mock.calls.length,
];

/** The project's list is followed: what the server says of it over the newest socket reaches it. */
function expectLive(projectId: string) {
  const count = Number(runs(projectId)?.split(" ")[1]);
  act(() => {
    const data = JSON.stringify({ type: "thread_placements_changed", project_id: projectId });
    sockets.at(-1)?.fire("message", { data });
  });
  expect(runs(projectId)).toBe(`following ${String(count + 1)}`);
}
async function expectRest() {
  const before = asked();
  await pass(600);
  expect(asked()).toEqual(before);
}

it("lets go of a lost project by itself, goes on following the other one, and comes to rest", async () => {
  expect(names()).toBe(`${WORKSHOP.name},${CHRONICLE.name}`);
  server.set(false);
  closesForLostAccess();
  await pass(2);
  expect(names()).toBe(WORKSHOP.name);
  expect(host.textContent).toContain("out of reach");
  await pass(5);
  expect(sockets).toHaveLength(2);
  expectLive(WORKSHOP.projectId);
  await pass(30);
  const reviewReads = vi.mocked(getInbox).mock.calls.length;
  await expectRest();
  expect(vi.mocked(getInbox).mock.calls.length).toBe(reviewReads);
});

it("keeps the project of a Run lost alone, goes on following both lists, and comes to rest", async () => {
  runReadable = false;
  const lists = server.sent.length;
  closesForLostAccess();
  await pass(40);
  expect(names()).toBe(`${WORKSHOP.name},${CHRONICLE.name}`);
  expect(host.textContent).not.toContain("out of reach");
  for (const { projectId } of [CHRONICLE, WORKSHOP]) expectLive(projectId);
  // Asked when the connection closed, and once more when the Run was refused on the next one.
  expect([sockets.length, server.sent.length - lists]).toEqual([2, 2]);
  await expectRest();
});

it("asks for its projects at most every 15 s while the check fails on every connection", async () => {
  const lists = server.sent.length;
  for (let second = 0; second < 60; second += 1) {
    if (sockets.at(-1)?.readyState === 1) closesForLostAccess();
    await pass(1);
  }
  expect(server.sent.length - lists).toBeLessThanOrEqual(5);
  expect(sockets.length).toBeGreaterThan(5);
  expect(sockets.length).toBeLessThanOrEqual(13);
  expect(names()).toBe(`${WORKSHOP.name},${CHRONICLE.name}`);
});

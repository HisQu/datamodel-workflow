// @vitest-environment happy-dom
import i18n from "i18next";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { refused } from "../api/access/decisionFixtures";
import { reportRefusedRequest } from "../api/http/refusedRequests";
import { listProjects, readProject } from "../api/projectsApi";
import { useProjectList } from "./projectContext";
import ProjectProvider from "./ProjectProvider";
import ProjectScopeProvider from "./ProjectScopeProvider";
import { CHRONICLE, ChronicleServer, settle, WORKSHOP } from "./windowReachServer";

/**
 * Spec: web-app.md WA-15 and PRV-194: two reads of a project on their way together, whose access changes between the
 * server's two looks. The refusal stands from its arrival, whichever read was sent first; the window asks again, and
 * believes what that says. The real providers over the server double. Fictional data.
 */

vi.mock("../api/projectsApi", () => ({ listProjects: vi.fn(), readProject: vi.fn() }));
vi.mock("../session/sessionContext", () => ({ useSession: () => ({ session: null }) }));
vi.mock("../session/sessionMachine", () => ({ sessionDecision: () => refused() }));

let server: ChronicleServer;
let root: Root;
let host: HTMLDivElement;

/** The names every chooser, title and menu outside the project may show. */
function Names() {
  const { projects } = useProjectList();
  return projects.status === "loaded" ? projects.value.map(({ name }) => name).join(",") : projects.status;
}
function render(tab: boolean) {
  root.render(
    createElement(ProjectProvider, {
      workedIn: null,
      children: [
        createElement("ul", { key: "names" }, createElement(Names)),
        tab
          ? createElement(ProjectScopeProvider, {
              key: "tab",
              projectId: CHRONICLE.projectId,
              outOfReach: () => "out of reach",
              children: "the page",
            })
          : null,
      ],
    }),
  );
}
function draw(tab: boolean) {
  act(() => {
    render(tab);
  });
}

/** The ways the window sends a read that says something about the chronicle; each gives the read's index. */
const SENDS = {
  // Another request is refused, so the window asks for its list.
  question: () => {
    reportRefusedRequest({
      error: { kind: "unexpectedResponse", status: 403, reason: "notProblemDetails" },
      decidesReach: null,
    });
  },
  list: () => {
    i18n.emit("languageChanged", "de");
  },
  overview: () => {
    draw(true);
  },
} as const;
type Read = keyof typeof SENDS;
const PAIRS: readonly (readonly [Read, Read])[] = [
  ["question", "list"],
  ["list", "question"],
  ["list", "overview"],
  ["overview", "question"],
];

async function send(read: Read): Promise<number> {
  act(SENDS[read]);
  await settle();
  return server.sent.length - 1;
}
/** Every read answers, those the window still has to ask for included. */
async function rest() {
  do {
    for (const index of server.pending()) await server.arrive(index);
    // As long as the window may wait before it asks: 30 s after a question that failed.
    for (let second = 0; second < 31 && server.pending().length === 0; second += 1)
      await act(() => vi.advanceTimersByTimeAsync(1000));
  } while (server.pending().length > 0);
}
const lists = () => server.sent.filter(({ kind }) => kind === "list").length;
const named = () => host.querySelector("ul")?.textContent.includes(CHRONICLE.name);

/** The window with its first list answered; from then on the server looks at a read when the test says so. */
async function start(open: boolean) {
  server.set(open);
  draw(false);
  await settle();
  await rest();
  server.judgesAtOnce = false;
  expect(named()).toBe(open);
}

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  server = new ChronicleServer();
  vi.mocked(listProjects).mockImplementation(server.listProjects);
  vi.mocked(readProject).mockImplementation(server.readProject);
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it.each(PAIRS)(
  "keeps a lost project closed when an answer judged before the loss arrives last (%s, %s)",
  async (a, b) => {
    await start(true);
    const [refusing, opening] = [await send(a), await send(b)];
    server.judge(opening);
    server.set(false);
    server.judge(refusing);
    await server.arrive(refusing);
    expect(named()).toBe(false);
    await server.arrive(opening);
    expect(named()).toBe(false);
    await rest();
    expect(named()).toBe(false);
  },
);

it.each(PAIRS)(
  "lets go of a lost project when the refusing read was sent first and arrives last (%s, %s)",
  async (a, b) => {
    await start(true);
    const [refusing, opening] = [await send(a), await send(b)];
    server.judge(opening);
    server.set(false);
    server.judge(refusing);
    await server.arrive(opening);
    await server.arrive(refusing);
    // A question another list answered is stopped unread, so it told the window nothing yet.
    const told = server.sent[refusing]?.state === "arrived";
    expect(named()).toBe(!told);
    await rest();
    expect(named()).toBe(!told);
  },
);

it.each(PAIRS)("opens a project for a person just put in, once the list it asks for answers (%s, %s)", async (a, b) => {
  await start(false);
  const [opening, refusing] = [await send(a), await send(b)];
  server.judge(refusing);
  server.set(true);
  server.judge(opening);
  await server.arrive(refusing);
  await server.arrive(opening);
  // Either may have been judged last, so the refusal stands until the window has asked (PRV-194).
  expect(named()).toBe(false);
  // A question another list answered is stopped unread, so it told the window nothing yet.
  const told = server.sent[opening]?.state === "arrived";
  await rest();
  expect(named()).toBe(told);
});

it.each(PAIRS)("asks for no list more where two answers on their way together agree (%s, %s)", async (a, b) => {
  await start(true);
  const [first, second] = [await send(a), await send(b)];
  const before = lists();
  await server.arrive(second);
  await server.arrive(first);
  await act(() => vi.advanceTimersByTimeAsync(60_000));
  expect(lists()).toBe(before);
  expect(named()).toBe(true);
});

// Someone just put in, whom the list still refuses while the project's page finds it open: the window asks for its
// list, whatever becomes of the page.
const PAGES = ["stays", "fails to read it again", "closes while it reads again", "closes before it reads again"];
it.each(PAGES.flatMap((page) => [[page, "the list"] as const, [page, "the page"] as const]))(
  "opens a project for a person just put in, whose page %s, with %s answered last",
  async (page, last) => {
    server.judgesAtOnce = false;
    draw(true);
    await settle();
    const [opening = -1, refusing = -1] = server.pending();
    server.judge(refusing);
    server.set(true);
    const [first, second] = last === "the list" ? [opening, refusing] : [refusing, opening];
    await server.arrive(first);
    server.unreachable = page.startsWith("fails");
    await act(async () => {
      server.sent[second]?.arrive();
      for (let turn = 0; turn < 30; turn += 1) await Promise.resolve();
      // In the same step, before React has let the page read again.
      if (page === "closes before it reads again") render(false);
    });
    await settle();
    server.unreachable = false;
    expect(named()).toBe(false);
    if (page === "closes while it reads again") draw(false);
    await settle();
    await rest();
    expect(named()).toBe(true);
    expect(host.textContent).not.toContain("out of reach");
  },
);

/** How many seconds a read takes to answer, by its kind and its place among the reads sent. */
type Takes = (kind: "list" | "overview", index: number) => number;
/** `seconds` pass while each read answers after what it takes. */
async function live(seconds: number, takes: Takes) {
  const sentIn: number[] = [];
  for (let second = 0; second < seconds; second += 1) {
    for (const index of server.pending())
      if (second - (sentIn[index] ??= second) >= takes(server.sent[index]?.kind ?? "list", index))
        await server.arrive(index);
    await act(() => vi.advanceTimersByTimeAsync(1000));
  }
}

it("comes to rest where a project is listed for good while its read is refused, at any speed", async () => {
  for (const [list, overview] of [
    [0, 0],
    [0, 16],
    [2, 14],
    [8, 5],
    [14, 1],
  ] as const) {
    server = new ChronicleServer();
    server.listed = true;
    vi.mocked(listProjects).mockImplementation(server.listProjects);
    vi.mocked(readProject).mockImplementation(server.readProject);
    act(() => {
      root.unmount();
    });
    root = createRoot(host);
    draw(true);
    const takes: Takes = (kind) => (kind === "list" ? list : overview);
    await live(180, takes);
    const sent = server.sent.length;
    await live(120, takes);
    expect(server.sent.length, `lists in ${String(list)} s, overviews in ${String(overview)} s`).toBe(sent);
    expect(server.pending()).toEqual([]);
  }
});

// No DMW server answers so (`ProjectProvider`). Every such pair asks for the list too (PRV-194), so the reads need not
// rest here, and the question's pace bounds them.
it.each([
  ["a list lacks for good what its read opens", false, [CHRONICLE]],
  ["two projects are listed for good while their reads are refused", true, [CHRONICLE, WORKSHOP]],
] as const)("asks for a list at most every 15 s where %s", async (_name, listed, projects) => {
  server.listed = listed;
  server.readable = !listed;
  const asked: number[] = [];
  vi.mocked(listProjects).mockImplementation((signal) => {
    asked.push(performance.now());
    return server.listProjects(signal);
  });
  vi.mocked(readProject).mockImplementation((_projectId, signal) => server.readProject(CHRONICLE.projectId, signal));
  act(() => {
    root.render(
      createElement(ProjectProvider, {
        workedIn: null,
        children: projects.map(({ projectId }) =>
          createElement(ProjectScopeProvider, { key: projectId, projectId, outOfReach: null, children: null }),
        ),
      }),
    );
  });
  // The pages' first reads answer apart; every later one is slower than the question's pace.
  await live(300, (kind, index) => (kind === "list" ? 1 : ([2, 4][index] ?? 16)));
  // The first list is the page's own.
  const gaps = asked.slice(2).map((at, index) => at - (asked[index + 1] ?? 0));
  expect(gaps.length).toBeGreaterThan(5);
  expect(Math.min(...gaps)).toBeGreaterThanOrEqual(15_000);
});

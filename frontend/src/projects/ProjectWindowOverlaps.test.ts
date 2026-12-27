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
import { CHRONICLE, ChronicleServer, settle } from "./windowReachServer";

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
function draw(tab: boolean) {
  act(() => {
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
    await act(() => vi.advanceTimersByTimeAsync(15_000));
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

it.each([
  ["fails", "unreachable"],
  ["is stopped, its page closed", "closed"],
])("asks for the list where the page's read that would settle it %s", async (_name, ending) => {
  // The page's read finds the project just given; the window's first list was judged before that.
  server.judgesAtOnce = false;
  draw(true);
  await settle();
  const [opening = -1, refusing = -1] = server.pending();
  server.judge(refusing);
  server.set(true);
  await server.arrive(refusing);
  server.unreachable = ending === "unreachable";
  await server.arrive(opening);
  server.unreachable = false;
  const [again = -1] = server.pending();
  if (ending === "closed") draw(false);
  else await server.arrive(again);
  await settle();
  await rest();
  expect(named()).toBe(true);
  expect(host.textContent).not.toContain("out of reach");
});

// The DMW core for anyone but an administrator, listed while its read is refused; and the other way round.
it.each([
  ["listed, its read refused", true],
  ["not listed, its read answered", false],
])(
  "comes to rest where list and overview disagree for good, however slowly each answers (%s)",
  async (_name, listed) => {
    for (const [listSeconds, overviewSeconds] of [
      [0, 0],
      [0, 16],
      [2, 14],
      [8, 5],
      [14, 1],
    ] as const) {
      server = new ChronicleServer();
      server.listed = listed;
      server.readable = !listed;
      vi.mocked(listProjects).mockImplementation(server.listProjects);
      vi.mocked(readProject).mockImplementation(server.readProject);
      act(() => {
        root.unmount();
      });
      root = createRoot(host);
      draw(true);
      const sentIn: number[] = [];
      const live = async (from: number, to: number) => {
        for (let second = from; second < to; second += 1) {
          for (const index of server.pending()) {
            const sentAt = (sentIn[index] ??= second);
            const takes = server.sent[index]?.kind === "list" ? listSeconds : overviewSeconds;
            if (second - sentAt >= takes) await server.arrive(index);
          }
          await act(() => vi.advanceTimersByTimeAsync(1000));
        }
      };
      await live(0, 180);
      const sent = server.sent.length;
      await live(180, 300);
      expect(server.sent.length, `lists in ${String(listSeconds)} s, overviews in ${String(overviewSeconds)} s`).toBe(
        sent,
      );
      expect(server.pending()).toEqual([]);
    }
  },
);

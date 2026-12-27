// @vitest-environment happy-dom
import i18n from "i18next";
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { refused } from "../api/access/decisionFixtures";
import { reportRefusedRequest } from "../api/http/refusedRequests";
import { listProjects, readProject } from "../api/projectsApi";
import { seededRandom } from "../ui/avatars/generated/seededRandom";
import { useProjectList, useProjects } from "./projectContext";
import ProjectProvider from "./ProjectProvider";
import ProjectScopeProvider from "./ProjectScopeProvider";
import { CHRONICLE, ChronicleServer, settle, WORKSHOP } from "./windowReachServer";

/**
 * Spec: Q-37 and GS-8 ("A refusal shows group and people names only to someone who may already read the
 * project"), as the window's rule (WA-15): while the answer the server judged last, of those that arrived, is a
 * refusal, nothing in the window names the project; once every read has answered, the window believes that answer, so
 * a granted project opens in the same window. Checked through the real providers against the server's own order of
 * judging (`ChronicleServer.judgedLast`), never against the code that implements the rule. Fictional data.
 */

vi.mock("../api/projectsApi", () => ({ listProjects: vi.fn(), readProject: vi.fn() }));
vi.mock("../session/sessionContext", () => ({ useSession: () => ({ session: null }) }));
vi.mock("../session/sessionMachine", () => ({ sessionDecision: () => refused() }));

let server: ChronicleServer;
let root: Root;
let host: HTMLDivElement;
let tabs: number[];
/** Whether the top bar is in the project: until the person leaves it for a page outside every project. */
let top = true;
let nextTab: number;

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  server = new ChronicleServer();
  vi.mocked(listProjects).mockImplementation(server.listProjects);
  vi.mocked(readProject).mockImplementation(server.readProject);
  host = document.createElement("div");
  root = createRoot(host);
  tabs = [];
  top = true;
  nextTab = 0;
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

/** What a page names: its project's name once loaded. */
function Page() {
  const { selectedProject } = useProjects();
  return createElement("p", null, selectedProject?.status === "loaded" ? selectedProject.value.project.name : "…");
}
/** The list's names, as the chooser, the tabs and Recently closed read them; and what a page may ask the window. */
function Listed() {
  const { projects, reloadProjects, decisionsChanged } = useProjectList();
  const button = (name: string, onClick: () => void) =>
    createElement("button", { key: name, type: "button", name, onClick });
  return [
    createElement(
      "ul",
      { key: "list" },
      // A row with its DMW basis says so, as the projects list shows it.
      projects.status === "loaded"
        ? projects.value.map(({ name, basis }) => `${name}${basis === null ? "" : " (basis)"}`).join(",")
        : "",
    ),
    button("reload", reloadProjects),
    button("decisions", () => {
      decisionsChanged(CHRONICLE.projectId);
    }),
  ];
}
const press = (name: string) => {
  act(() => {
    host.querySelector<HTMLButtonElement>(`button[name="${name}"]`)?.click();
  });
};

function draw() {
  const scope = (key: string, outOfReach: (() => ReactNode) | null) =>
    createElement(ProjectScopeProvider, {
      key,
      projectId: CHRONICLE.projectId,
      outOfReach,
      children: createElement(Page),
    });
  act(() => {
    root.render(
      createElement(ProjectProvider, {
        workedIn: null,
        // The top bar's scope shows its children all the same; each tab says so in place.
        children: [
          createElement(Listed, { key: "listed" }),
          ...(top ? [scope("top", null)] : []),
          ...tabs.map((tab) => scope(`tab-${String(tab)}`, () => createElement("p", null, "out of reach"))),
        ],
      }),
    );
  });
}

const STEPS = {
  grant: () => {
    server.set(true);
  },
  end: () => {
    server.set(false);
  },
  // The DMW core for anyone but an administrator: listed, and its read refused.
  disagree: () => {
    server.listed = true;
    server.readable = false;
  },
  // The other way round: a project whose read succeeds while the list lacks it.
  unlisted: () => {
    server.listed = false;
    server.readable = true;
  },
  unreachable: () => {
    server.unreachable = true;
  },
  reload: async () => {
    press("reload");
    await settle();
  },
  language: async () => {
    act(() => {
      i18n.emit("languageChanged", "de");
    });
    await settle();
  },
  // Some request of the window is refused: it may ask for the list, and closes nothing by itself.
  refusal: async () => {
    act(() => {
      reportRefusedRequest({
        error: { kind: "unexpectedResponse", status: 403, reason: "notProblemDetails" },
        decidesReach: null,
      });
    });
    await settle();
  },
  decisions: async () => {
    press("decisions");
    await settle();
  },
  open: async () => {
    top = true;
    tabs = [...tabs, (nextTab += 1)];
    draw();
    await settle();
  },
  close: async () => {
    tabs = tabs.slice(1);
    draw();
    await settle();
  },
  // Time passes until the window asks what it still has to, or it is clear that it asks nothing.
  wait: async () => {
    for (let second = 0; second < 31 && server.pending().length === 0; second += 1)
      await act(() => vi.advanceTimersByTimeAsync(1000));
  },
  // Every tab of the project closed, and the top bar outside it.
  leave: async () => {
    top = false;
    tabs = [];
    draw();
    await settle();
  },
} as const;
/**
 * `arrive` lets a waiting read arrive as the run picks; `first` the one sent first, `last` the one sent last. `judge`
 * makes the server look at one, where it does not at once.
 */
type Step = keyof typeof STEPS | "judge" | "arrive" | "first" | "last";

/** Every check the rule asks of the window at this moment. */
function check(trail: readonly string[]) {
  const says = server.judgedLast();
  seen[says ?? "unknown"] += 1;
  const text = host.textContent;
  const outOfReach = [...host.querySelectorAll("p")].filter((line) => line.textContent === "out of reach").length;
  const why = trail.join(" ");
  if (says !== "open") expect(text, why).not.toContain(CHRONICLE.name);
  if (says === "refused") expect(outOfReach, why).toBe(tabs.length);
  if (says === null) expect(outOfReach, why).toBe(0);
  // While a refusal was on its way beside it, a project may stay closed until the window has asked again (PRV-194).
  if (says !== "open" || !server.opensForSure()) return;
  expect(outOfReach, why).toBe(0);
  const listed = host.querySelector("ul")?.textContent ?? "";
  if (listed !== "") expect(listed, why).toContain(CHRONICLE.name);
}

/** Lets every waiting read arrive, in an order `pick` chooses: the window must fall quiet, a granted project open. */
async function drain(pick: (pending: number[]) => number, trail: string[]) {
  server.unreachable = false;
  if (server.pending().length === 0) await STEPS.wait();
  for (let arrivals = 0; server.pending().length > 0; arrivals += 1) {
    expect(arrivals, `no end of reads after ${trail.join(" ")}`).toBeLessThan(12);
    const index = pick(server.pending());
    trail.push(`arrive#${String(index)}`);
    await server.arrive(index);
    check(trail);
    if (server.pending().length === 0) await STEPS.wait();
  }
  // Pages whose latest read failed say so, and are read again when the person asks.
  const latest = server.sent.findLast(({ kind, state }) => kind === "overview" && state === "arrived");
  if (server.judgedLast() === "open") {
    expect(host.textContent, trail.join(" ")).not.toContain("out of reach");
    const listed = host.querySelector("ul")?.textContent ?? "";
    if (listed !== "") expect(listed, trail.join(" ")).toContain(CHRONICLE.name);
    if (latest?.answers === false) return;
    const names = [...host.querySelectorAll("p")].filter((line) => line.textContent === CHRONICLE.name).length;
    expect(names, trail.join(" ")).toBe(tabs.length + (top ? 1 : 0));
  }
}

const oldest = (pending: number[]) => pending[0] ?? -1;
const newest = (pending: number[]) => pending[pending.length - 1] ?? -1;
const seen = { refused: 0, open: 0, unknown: 0 };

/** What the server is told before the window opens is how it starts; the window opens at the first other step. */
const SERVER_STEPS: readonly Step[] = ["grant", "end", "disagree", "unlisted", "unreachable"];

async function run(steps: readonly Step[], pick: (pending: number[]) => number) {
  const trail: string[] = [];
  let drawn = false;
  for (const step of steps) {
    if (!drawn && !SERVER_STEPS.includes(step)) {
      drawn = true;
      draw();
      await settle();
    }
    const pending = server.pending();
    if (step === "judge") {
      const waiting = pending.filter((index) => server.sent[index]?.judged === null);
      if (waiting.length === 0) continue;
      const index = pick(waiting);
      trail.push(`judge#${String(index)}`);
      server.judge(index);
      continue;
    }
    const arrival = step === "arrive" || step === "first" || step === "last";
    if (arrival && pending.length === 0) continue;
    if (arrival) {
      const index = step === "first" ? oldest(pending) : step === "last" ? newest(pending) : pick(pending);
      trail.push(`arrive#${String(index)}`);
      await server.arrive(index);
    } else {
      trail.push(step);
      await STEPS[step]();
    }
    check(trail);
  }
  if (!drawn) draw();
  await settle();
  await drain(pick, trail);
}

// Generated: 300 runs of 16 steps each, every step and every order of judging and of arrival, from one fixed seed.
it("never names a project while the answer judged last is a refusal, and rests on that answer", async () => {
  const random = seededRandom("window-reach");
  const steps: Step[] = [
    ...([
      "grant",
      "end",
      "disagree",
      "unlisted",
      "unreachable",
      "reload",
      "language",
      "decisions",
      "refusal",
      "open",
      "close",
      "leave",
    ] as const),
    ...Array.from({ length: 5 }, () => "arrive" as const),
    ...Array.from({ length: 5 }, () => "judge" as const),
  ];
  for (let runIndex = 0; runIndex < 300; runIndex += 1) {
    server = new ChronicleServer();
    vi.mocked(listProjects).mockImplementation(server.listProjects);
    vi.mocked(readProject).mockImplementation(server.readProject);
    server.set(random.pick([true, false]));
    server.judgesAtOnce = false;
    tabs = [];
    top = true;
    act(() => {
      root.unmount();
    });
    root = createRoot(host);
    await run(
      Array.from({ length: 16 }, () => random.pick(steps)),
      (pending) => random.pick(pending),
    );
  }
  // The table reaches every belief often, so its checks are not passed by never being asked.
  expect(Math.min(seen.refused, seen.open, seen.unknown)).toBeGreaterThan(100);
}, 30_000);

// The rows the reviews found, each in its order of sending and arrival.
const ROWS: readonly (readonly [string, readonly Step[]])[] = [
  // The same-window reopen of 22 Dec (10c3780a7): refused, granted, open, refused again.
  [
    "refused, granted, opened and refused again in one window",
    ["open", "arrive", "arrive", "grant", "decisions", "arrive", "arrive", "end", "decisions", "arrive"],
  ],
  // R2-1: a kept success, opened again after a newer list dropped the project, while a list read fails.
  [
    "a kept success opened after the list dropped it, through a failed reload",
    ["grant", "open", "first", "first", "close", "end", "language", "last", "open", "unreachable", "reload", "first"],
  ],
  // R2-2, both orders: the list sent before the grant answers after (or before) the newer read that opened the
  // project. A tab's read is sent before the window's list (children's effects run first). The older list, on its way
  // beside that read, closes the project until the next read answers (PRV-194).
  ["an older list after a newer success", ["open", "first", "grant", "open", "last", "first"]],
  ["an older list before a newer success", ["open", "first", "grant", "open", "first", "last"]],
  // R3-1: a list without the project (a language change), then an explicit reload whose answer waits.
  [
    "a refusal known while an explicit reload waits",
    ["grant", "open", "arrive", "arrive", "end", "language", "last", "reload"],
  ],
  // A read sent before the grant answers after a newer list that lists the project.
  ["an older refusal after a newer list", ["open", "grant", "reload", "last", "first"]],
  // A success sent before the end of View answers after a newer list that lacks the project.
  ["an older success after a newer list", ["grant", "open", "end", "reload", "last", "first"]],
  // A read that opens a project the list lacks, for good: one list read, then quiet.
  ["a server whose read opens a project its list lacks", ["unlisted", "open", "first", "first", "first", "first"]],
  // The DMW core's case: list and read disagree, one read again per list, then quiet.
  ["a server whose list and read disagree", ["disagree", "open", "first", "first", "language", "first", "first"]],
];

it.each(ROWS)("names the project only while the answer judged last says open: %s", async (_name, steps) => {
  await run(steps, oldest);
});

// The no-loop claim in numbers: a list that holds the project while its read is refused makes the window read it
// once more, then it is quiet (ProjectProvider's `learn`).
it("reads a project once more per list where the list and its read disagree, then rests", async () => {
  await run(["disagree", "open", "first", "first"], oldest);
  const before = server.sent.length;
  await run(["reload", "first", "first", "first"], oldest);
  const overviews = server.sent.slice(before).filter((read) => read.kind === "overview" && read.state === "arrived");
  expect(overviews.length).toBe(1);
  expect(server.pending()).toEqual([]);
});

// Spec: F63 (a project's DMW basis, which only the list serves): a project a grant opened shows at once, from its
// overview, and the window reads the list once more for its full row.
it("reads the list once more for a project a newer read opened, and shows the list's row", async () => {
  await run(["open", "first", "first", "grant", "open", "last"], oldest);
  expect(host.querySelector("ul")?.textContent).toContain(CHRONICLE.name);
  const lists = server.sent.filter((read) => read.kind === "list").length;
  await drain(oldest, []);
  expect(server.sent.filter((read) => read.kind === "list").length).toBe(lists);
  expect(host.querySelector("ul")?.textContent).toContain(`${CHRONICLE.name} (basis)`);
});

// R1-2 of this package's review: View granted, ended before the window heard, then granted again; the new visit
// gets the list's full row.
it("shows the list's full row after a second grant and a new visit", async () => {
  // The window hears the grant; View ends before the list read it asked for; the person leaves the project, and
  // that list lacks it; then View is granted again and the person comes back.
  await run(["open", "first", "first", "grant", "open", "end", "last", "leave", "first", "grant", "open"], oldest);
  expect(host.querySelector("ul")?.textContent).toContain(`${CHRONICLE.name} (basis)`);
});

// R2-1 of this package's review: lists that hold only one of two open projects, the other each time, while both
// reads succeed. The window reads the list again at most once per visit to each project, so it rests without
// the person.
it("rests when every list lacks another project that its read opens", async () => {
  const other = { ...CHRONICLE, projectId: "0193f1a2-7c00-7000-8000-0000000000bb", name: "Fictional register" };
  let lists = 0;
  vi.mocked(listProjects).mockImplementation(() => {
    lists += 1;
    return Promise.resolve([lists % 2 === 0 ? other : CHRONICLE]);
  });
  vi.mocked(readProject).mockImplementation((projectId) =>
    Promise.resolve({ project: projectId === other.projectId ? other : CHRONICLE, decisions: new Map() }),
  );
  const scope = (projectId: string) =>
    createElement(ProjectScopeProvider, { key: projectId, projectId, outOfReach: null, children: createElement(Page) });
  act(() => {
    root.render(
      createElement(ProjectProvider, {
        workedIn: null,
        children: [scope(CHRONICLE.projectId), scope(other.projectId)],
      }),
    );
  });
  for (let turn = 0; turn < 20; turn += 1) await STEPS.wait();
  // The first list, one more for each of the two visits, and one for the reads that were on their way with a list
  // (PRV-194: every such pair asks for the list); then no fifth, however long the window stays open.
  expect(lists).toBe(4);
  await act(() => vi.advanceTimersByTimeAsync(3_600_000));
  await settle();
  expect(lists).toBe(4);
});

// R1-2 and R3-1 of this package's review: coming back to a project only an overview shows, from a kept overview
// that sends no read, still reads the list once for its full row.
it("reads the list for a project only an overview shows when the person comes back to it", async () => {
  await run(["open", "first", "first", "grant", "open", "end", "last", "grant", "last"], oldest);
  await STEPS.leave();
  await STEPS.open();
  await drain(oldest, []);
  expect(host.querySelector("ul")?.textContent).toContain(`${CHRONICLE.name} (basis)`);
});

// R3-1: one project's follow-up list is not spent by another's. The chronicle is visited while listed; another
// project's visit asks for a list sent after the chronicle's View ended; once View is back, the chronicle is read
// again and the list once more for its full row.
it("keeps a project's follow-up list when another project's visit spends its own", async () => {
  let workshopListed = false;
  vi.mocked(listProjects).mockImplementation((signal) => {
    const listed = workshopListed;
    return server
      .listProjects(signal)
      .then((rows) => rows.filter(({ projectId }) => listed || projectId !== WORKSHOP.projectId));
  });
  const show = (...projectIds: string[]) => {
    act(() => {
      root.render(
        createElement(ProjectProvider, {
          workedIn: null,
          children: [
            createElement(Listed, { key: "listed" }),
            ...projectIds.map((projectId) =>
              createElement(ProjectScopeProvider, { key: projectId, projectId, outOfReach: null, children: null }),
            ),
          ],
        }),
      );
    });
  };
  server.set(true);
  show();
  await settle();
  await server.arrive(0);
  workshopListed = true;
  show(WORKSHOP.projectId);
  await settle();
  show(WORKSHOP.projectId, CHRONICLE.projectId);
  await settle();
  await server.arrive(2);
  server.set(false);
  await server.arrive(1);
  server.set(true);
  // Two projects' reads: the chronicle's model doesn't apply, so they just arrive, the oldest first.
  for (let arrivals = 0; server.pending().length > 0; arrivals += 1) {
    expect(arrivals).toBeLessThan(12);
    await server.arrive(oldest(server.pending()));
  }
  expect(host.querySelector("ul")?.textContent).toContain(`${CHRONICLE.name} (basis)`);
});

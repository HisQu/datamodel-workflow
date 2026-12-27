// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { refused } from "../../../api/access/decisionFixtures";
import { listWaitingScopes, type WaitingScope } from "../../../api/access/accessRequestsApi";
import { getInbox, type Inbox } from "../../../api/content/reviewCollaborationApi";
import { reportRefusedRequest } from "../../../api/http/refusedRequests";
import { listProjects, readProject, type ProjectSummary } from "../../../api/projectsApi";
import type { IncomingHostOffer } from "../../../api/threads/threadDecoders";
import { listIncomingHostOffers } from "../../../api/threads/threadHostingApi";
import { RequestsWaitingCard } from "../../access";
import { ReviewInboxBadge } from "../../reviews";
import HostOfferInbox from "./HostOfferInbox";
import i18n from "../../../i18n";
import ProjectProvider from "../../../projects/ProjectProvider";
import ProjectScopeProvider from "../../../projects/ProjectScopeProvider";
import { CHRONICLE, ChronicleServer, settle, WORKSHOP } from "../../../projects/windowReachServer";
import ToDecideBadge from "../../../shell/ToDecideBadge";

/**
 * Spec: web-app.md WA-15: what the Runs sidebar's cards and the top bar's counts say of a project leaves as soon as the
 * window learns that the person can't open it anymore, without another read of theirs. What they say of any other
 * project, of the installation, and of a project the person was put into since the window's last list, stays. The real
 * providers, readers, cards and counts over the server double. Fictional data.
 */

vi.mock("../../../api/projectsApi", () => ({ listProjects: vi.fn(), readProject: vi.fn() }));
vi.mock("../../../api/access/accessRequestsApi", () => ({ listWaitingScopes: vi.fn() }));
vi.mock("../../../api/threads/threadHostingApi", () => ({ listIncomingHostOffers: vi.fn() }));
vi.mock("../../../api/content/reviewCollaborationApi", () => ({ getInbox: vi.fn() }));
vi.mock("../../../session/sessionContext", () => ({ useSession: () => ({ session: null }) }));
vi.mock("../../../session/sessionMachine", () => ({ sessionDecision: () => refused() }));
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children),
}));

const RUN = { [CHRONICLE.projectId]: "Annotate the charter", [WORKSHOP.projectId]: "Sort the seals" };
const scope = ({ projectId, name }: ProjectSummary): WaitingScope => ({ projectId, projectName: name, waiting: 2 });
const INSTALLATION: WaitingScope = { projectId: null, waiting: 1 };
const offer = ({ projectId }: ProjectSummary) =>
  ({
    offerId: `offer-${projectId}`,
    threadId: `run-${projectId}`,
    projectId,
    state: "pending",
    threadTitle: RUN[projectId],
    fromDisplayName: "Ada Curator",
    toDisplayName: "Clara Muster",
    expiresAt: "2099-01-01T00:00:00Z",
  }) as IncomingHostOffer;
const REVIEWS = {
  waitingForMe: [{ setAside: false }, { setAside: false }, { setAside: false }],
  sentBackToMe: [],
  knowledgeData: { waitingForMe: [], myProposals: [] },
} as unknown as Inbox;

let server: ChronicleServer;
let root: Root;
let host: HTMLDivElement;

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  server = new ChronicleServer();
  vi.mocked(listProjects).mockImplementation(server.listProjects);
  vi.mocked(readProject).mockImplementation(server.readProject);
  vi.mocked(getInbox).mockReset().mockResolvedValue(REVIEWS);
  serves(CHRONICLE, WORKSHOP);
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

/** From now on the server serves what waits in `projects`, and at the installation. */
function serves(...projects: ProjectSummary[]) {
  vi.mocked(listWaitingScopes)
    .mockReset()
    .mockResolvedValue([...projects.map(scope), INSTALLATION]);
  vi.mocked(listIncomingHostOffers).mockReset().mockResolvedValue(projects.map(offer));
}
/** The window: the sidebar's two cards, the top bar's two counts, whose scope is the chronicle's if `inChronicle`. */
async function open(inChronicle: boolean) {
  act(() => {
    root.render(
      createElement(ProjectProvider, {
        workedIn: null,
        children: [
          createElement("aside", { key: "cards" }, createElement(RequestsWaitingCard), createElement(HostOfferInbox)),
          createElement("header", { key: "counts" }, createElement(ToDecideBadge)),
          createElement(ProjectScopeProvider, {
            key: "scope",
            projectId: inChronicle ? CHRONICLE.projectId : WORKSHOP.projectId,
            outOfReach: null,
            children: createElement("footer", null, createElement(ReviewInboxBadge)),
          }),
        ],
      }),
    );
  });
  await answerAll();
}
async function answerAll() {
  await settle();
  for (let index = server.pending()[0]; index !== undefined; index = server.pending()[0]) await server.arrive(index);
}
/** The server refuses some request of the window, which then reads its list; its answer is on its way. */
async function refusalUnanswered() {
  act(() => {
    reportRefusedRequest({
      error: { kind: "unexpectedResponse", status: 403, reason: "notProblemDetails" },
      decidesReach: null,
    });
  });
  await settle();
}
async function refusal() {
  await refusalUnanswered();
  await answerAll();
}
/** The inboxes read again, as each does by its clock and when the window gets the focus. */
async function poll() {
  act(() => {
    window.dispatchEvent(new Event("focus"));
  });
  await answerAll();
}
const cards = () => host.querySelector("aside")?.textContent ?? "";
const toDecide = () => host.querySelector("header [aria-hidden=true]")?.textContent ?? "none";
const reviews = () => host.querySelector("footer")?.textContent ?? "";
const inboxReads = () =>
  [listWaitingScopes, listIncomingHostOffers, getInbox].map((read) => vi.mocked(read).mock.calls.length);

function expectChronicle(shown: boolean) {
  for (const text of [CHRONICLE.name, RUN[CHRONICLE.projectId] ?? "no Run"])
    expect(cards().includes(text), text).toBe(shown);
  // Its two requests and its offer, beside the workshop's three and the installation's one, which always show.
  expect(toDecide()).toBe(shown ? "7" : "4");
  for (const text of [WORKSHOP.name, "Sort the seals", "1 request for the installation"])
    expect(cards()).toContain(text);
}

it("lets go of a lost project's name, Run and counts with the list, and of nothing else", async () => {
  server.set(true);
  await open(true);
  expectChronicle(true);
  expect(reviews()).toContain("3");
  // A refusal about something else: the list still has the project, so all stays.
  await refusal();
  expectChronicle(true);
  expect(reviews()).toContain("3");

  const before = inboxReads();
  server.set(false);
  await act(() => i18n.changeLanguage("de"));
  await act(() => i18n.changeLanguage("en"));
  await answerAll();
  expectChronicle(false);
  expect(reviews()).toBe("");
  // The window's answer did it: no inbox was read again.
  expect(inboxReads()).toEqual(before);
});

it("shows what waits in a project the person was put into after the list, and lets go once it is lost", async () => {
  server.set(false);
  serves(WORKSHOP);
  await open(false);
  expectChronicle(false);
  serves(CHRONICLE, WORKSHOP);
  await poll();
  expectChronicle(true);

  // Lost again before the window ever listed it: the refused answer to opening it is the first the window hears.
  await open(true);
  expectChronicle(false);
});

it("doesn't show a lost project from an inbox answer that was on its way", async () => {
  server.set(true);
  let late: (() => void)[] = [];
  const waits = <T>(value: T) =>
    new Promise<T>((resolve) =>
      late.push(() => {
        resolve(value);
      }),
    );
  vi.mocked(listWaitingScopes).mockReturnValue(waits([scope(CHRONICLE), scope(WORKSHOP), INSTALLATION]));
  vi.mocked(listIncomingHostOffers).mockReturnValue(waits([offer(CHRONICLE), offer(WORKSHOP)]));
  await open(true);
  server.set(false);
  await refusal();
  act(() => {
    for (const arrive of late) arrive();
  });
  late = [];
  await settle();
  expectChronicle(false);
});

it("doesn't trust an inbox read sent while the refusing list was on its way", async () => {
  server.set(true);
  // No tab is in the chronicle, so the list alone tells the window of the loss.
  await open(false);
  server.set(false);
  await refusalUnanswered();
  act(() => {
    window.dispatchEvent(new Event("focus"));
  });
  await settle();
  // The inboxes answered first, still with the project; then the list, sent before them, lacks it.
  expectChronicle(true);
  await answerAll();
  expectChronicle(false);
});

it("keeps a lost project's requests and offers out when a list judged before the loss arrives last", async () => {
  server.set(true);
  await open(false);
  server.judgesAtOnce = false;
  await refusalUnanswered();
  act(() => {
    i18n.emit("languageChanged", "en");
  });
  await settle();
  const [refusing = -1, opening = -1] = server.pending();
  server.judge(opening);
  server.set(false);
  await server.arrive(refusing);
  expectChronicle(false);
  await server.arrive(opening);
  expectChronicle(false);
});

it("reads no reviews of a project believed refused, and reads them anew once it is open again", async () => {
  server.set(false);
  await open(true);
  const refusedReads = vi.mocked(getInbox).mock.calls.length;
  await poll();
  expect(vi.mocked(getInbox).mock.calls.length).toBe(refusedReads);
  expect(reviews()).toBe("");
  server.set(true);
  vi.mocked(getInbox).mockResolvedValue({ ...REVIEWS, waitingForMe: REVIEWS.waitingForMe.slice(1) });
  await refusal();
  expect(reviews()).toContain("2");
});

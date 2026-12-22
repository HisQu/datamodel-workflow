// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { askForAccess, listOwnRequests, withdrawRequest, type AccessRequest } from "../api/access/accessRequestsApi";
import { refused } from "../api/access/decisionFixtures";
import { UiErrorException } from "../errors/uiError";
import i18n from "../i18n";
import ProjectOutOfReach from "./ProjectOutOfReach";
import type { OutOfReachAnswer } from "./ProjectScopeProvider";

const titles = vi.hoisted(() => [] as (string | null)[]);
/** The tab's title as the page sets it; `null` drops it, and the tab shows only its kind of page. */
const setTabTitle = vi.hoisted(() => (title: string | null) => {
  titles.push(title);
});
vi.mock("../shell/workspace", () => ({
  useWorkspace: () => ({ setTitle: setTabTitle }),
  WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children),
}));
vi.mock("../api/access/accessRequestsApi", () => ({
  askForAccess: vi.fn(),
  listOwnRequests: vi.fn(),
  withdrawRequest: vi.fn(),
}));

/** The project's id: the only thing of it the person has, from the address someone gave them. */
const PROJECT = "0193f1a2-7c00-7000-8000-00000000c0de";
const LACKS_VIEW = { needs: "view", holders: [], deciders: [], canRequest: true };
const refusedHere = (canRequest = true): OutOfReachAnswer => ({
  reading: false,
  refusal: refused({ ...LACKS_VIEW, canRequest }, PROJECT),
});
const ownRequest = (state: AccessRequest["state"]): AccessRequest => ({
  requestId: "fictional-request",
  projectId: PROJECT,
  needs: "view",
  reason: "",
  state,
  requestedAt: "2026-11-01T09:00:00Z",
});

/** The server's answer that the request's state moved on meanwhile. */
const problem = (code: string, status: number) =>
  new UiErrorException({
    kind: "problem",
    problem: { type: "", title: "", status, detail: "", instance: "", code, requestId: "", details: {} },
  });

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.mocked(listOwnRequests).mockResolvedValue([]);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  vi.clearAllMocks();
  titles.length = 0;
});

async function show(why: OutOfReachAnswer, language = "en") {
  await i18n.changeLanguage(language);
  await act(async () => {
    root.render(createElement(ProjectOutOfReach, { why }));
    await Promise.resolve();
    await Promise.resolve();
  });
}
const button = (name: string) =>
  [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === name);
const ask = () =>
  act(async () => {
    button(i18n.t("refusals.blocked.ask"))?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
/** "Requested on …", in the language shown, without its date. */
const requestedWords = () => i18n.t("refusals.blocked.requested", { date: "|" }).split("|")[0] ?? "";
/** "You need “View, comment and clone”", in the language shown. */
const needsView = () => i18n.t("refusals.blocked.need", { permission: i18n.t("access.permissions.view") });

// Spec: the page says why only once the server has answered, so it never first says the project may be deleted.
it("says only that the project can't be opened while the server's answer is awaited", async () => {
  await show({ reading: true });
  expect(container.textContent).toBe(`${i18n.t("projects.outOfReach.title")}${i18n.t("projects.outOfReach.action")}`);
});

// Spec: Q-37 and F121: a project that is gone, or a refusal that isn't about a missing permission, offers no Ask.
it("says the project may be gone where its refusal offers nothing to ask for", async () => {
  await show({ reading: false, refusal: null });
  expect(container.textContent).toContain(i18n.t("projects.outOfReach.text"));
  expect(button(i18n.t("refusals.blocked.ask"))).toBeUndefined();
});

// Spec: FR-ACCESS-5 ("the person sees which one … With the setting off, refusals still name what is missing and
// nobody can ask"): the page names the permission missing, with Ask where one may and whom to turn to where not.
it.each([
  ["en", true],
  ["de", true],
  ["en", false],
  ["de", false],
] as const)("names the permission missing in %s, where asking is %s", async (language, canRequest) => {
  await show(refusedHere(canRequest), language);
  expect(container.textContent).toContain(needsView());
  expect(container.textContent).toContain(
    i18n.t(canRequest ? "projects.outOfReach.notMember" : "projects.outOfReach.cannotAsk"),
  );
  expect(button(i18n.t("refusals.blocked.ask")) !== undefined).toBe(canRequest);
});

// Spec: FR-ACCESS-5 and his word of 15 Dec 15:57 ("verification can come from people asking access to a proejct"):
// refused the project for lacking View, the person asks to join it, in that project, from where they are refused.
it("asks to join the project the person is refused, for View", async () => {
  vi.mocked(askForAccess).mockResolvedValue(ownRequest("pending"));
  await show(refusedHere());
  expect(container.textContent).toContain(i18n.t("projects.outOfReach.notMember"));
  await ask();
  expect(askForAccess).toHaveBeenCalledExactlyOnceWith(PROJECT, "view", "");
  expect(container.textContent).toContain("Requested on");
});

// Spec: GS-8 ("One pending request per person, scope and permission"): asked meanwhile in another tab, Ask is answered
// that the request waits already; one's requests, read again, show it waiting, with Withdraw.
it("shows the request another tab asked meanwhile once asking again is refused as a duplicate", async () => {
  await show(refusedHere());
  vi.mocked(listOwnRequests).mockResolvedValue([ownRequest("pending")]);
  vi.mocked(askForAccess).mockRejectedValue(problem("resource_already_exists", 409));
  await ask();
  expect(container.textContent).toContain("Requested on");
  expect(button(i18n.t("refusals.blocked.withdraw"))).toBeDefined();
  expect(container.textContent).not.toContain(i18n.t("refusals.blocked.askedAlready"));
});

// Spec: P-B (something unavailable says why): where one's latest requests don't hold the waiting one, a word says
// it waits already, beside the form, until one's requests are read again.
it("says the request waits already where the person's latest requests don't show it", async () => {
  await show(refusedHere());
  vi.mocked(askForAccess).mockRejectedValue(problem("resource_already_exists", 409));
  await ask();
  expect(container.textContent).toContain(i18n.t("refusals.blocked.askedAlready"));
  expect(button(i18n.t("refusals.blocked.ask"))).toBeDefined();
});

// Spec: the request's states (accounts.md GS-8): decided or withdrawn meanwhile, Withdraw is answered that it ended;
// one's requests, read again, show it ended, and the form returns. While they are read, Withdraw stays closed.
it("closes Withdraw while it reads again, then offers asking where the request ended meanwhile", async () => {
  vi.mocked(listOwnRequests).mockResolvedValue([ownRequest("pending")]);
  await show(refusedHere());
  let answer: (requests: AccessRequest[]) => void = () => undefined;
  vi.mocked(listOwnRequests).mockReturnValue(
    new Promise((resolve) => {
      answer = resolve;
    }),
  );
  vi.mocked(withdrawRequest).mockRejectedValue(problem("illegal_state_transition", 409));
  await act(async () => {
    button(i18n.t("refusals.blocked.withdraw"))?.click();
    await Promise.resolve();
  });
  expect(button(i18n.t("refusals.blocked.withdraw"))?.disabled).toBe(true);

  await act(async () => {
    answer([ownRequest("declined")]);
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(button(i18n.t("refusals.blocked.ask"))).toBeDefined();
  expect(container.querySelector('[role="alert"]')).toBeNull();
});

// Spec: P-B: where one's latest requests don't hold the request Withdraw found ended, a word says so, with the form.
it("says the request ended already where the person's latest requests don't show it", async () => {
  vi.mocked(listOwnRequests).mockResolvedValue([ownRequest("pending")]);
  await show(refusedHere());
  vi.mocked(listOwnRequests).mockResolvedValue([]);
  vi.mocked(withdrawRequest).mockRejectedValue(problem("illegal_state_transition", 409));
  await act(async () => {
    button(i18n.t("refusals.blocked.withdraw"))?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(container.textContent).toContain(i18n.t("refusals.blocked.endedAlready"));
  expect(button(i18n.t("refusals.blocked.ask"))).toBeDefined();
});

// Spec: AskForAccess's table, row "one pending": when it was asked, and Withdraw, never a second request.
it("shows the person's waiting request to join with Withdraw", async () => {
  vi.mocked(listOwnRequests).mockResolvedValue([ownRequest("pending")]);
  await show(refusedHere());
  expect(container.textContent).toContain("Requested on");
  expect(button(i18n.t("refusals.blocked.withdraw"))).toBeDefined();
  expect(button(i18n.t("refusals.blocked.ask"))).toBeUndefined();
});

// Spec: AskForAccess's table, rows "granted before, and refused now" and "declined, withdrawn or expired": a person
// whose access ended after a grant, or whose request ended, may ask again (the orchestrator, 22 Dec, point a).
it.each(["granted", "declined", "withdrawn", "expired"] as const)(
  "offers asking again where the person's last request was %s",
  async (state) => {
    vi.mocked(listOwnRequests).mockResolvedValue([ownRequest(state)]);
    await show(refusedHere());
    expect(button(i18n.t("refusals.blocked.ask"))).toBeDefined();
    expect(container.textContent).not.toContain(i18n.t("refusals.blocked.withdraw"));
  },
);

// Spec: GS-8 ("A refusal shows group and people names only to someone who may already read the project"): the page,
// its tab and the request's confirmation say nothing of the project, in either language, not even its id.
it.each(["en", "de"])("names nothing of the project in %s, its tab included", async (language) => {
  vi.mocked(askForAccess).mockResolvedValue(ownRequest("pending"));
  await show(refusedHere(), language);
  const title = null;
  const form = container.textContent;
  expect(form).toContain(i18n.t("projects.outOfReach.notMember"));
  expect(form).not.toContain(PROJECT);
  expect(titles.at(-1)).toEqual(title);

  await ask();
  const asked = container.textContent;
  expect(asked).toContain(requestedWords());
  expect(asked).not.toContain(PROJECT);
  expect(titles.at(-1)).toEqual(title);
});

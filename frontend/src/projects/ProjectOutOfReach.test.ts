// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { askForAccess, listOwnRequests, type AccessRequest } from "../api/access/accessRequestsApi";
import { refused } from "../api/access/decisionFixtures";
import i18n from "../i18n";
import ProjectOutOfReach from "./ProjectOutOfReach";
import type { OutOfReachAnswer } from "./ProjectScopeProvider";

const titles = vi.hoisted(() => [] as unknown[]);
vi.mock("../shell/workspace", () => ({
  useTabTitle: (shows: unknown) => {
    titles.push(shows);
  },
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

// Spec: GS-8: with requests switched off, or nobody to grant it, the refusal still says what is missing, and no Ask.
it("says whom to turn to where the person may not ask", async () => {
  await show(refusedHere(false));
  expect(container.textContent).toContain(i18n.t("projects.outOfReach.cannotAsk"));
  expect(button(i18n.t("refusals.blocked.ask"))).toBeUndefined();
});

// Spec: FR-ACCESS-5 and his word of 15 Dec 15:57 ("verification can come from people asking access to a proejct"):
// refused the project for lacking View, the person asks to join it, in that project, from where they are refused.
it("asks to join the project the person is refused, for View", async () => {
  vi.mocked(askForAccess).mockResolvedValue(ownRequest("pending"));
  await show(refusedHere());
  expect(container.textContent).toContain(i18n.t("projects.outOfReach.notMember"));
  await act(async () => {
    button(i18n.t("refusals.blocked.ask"))?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(askForAccess).toHaveBeenCalledExactlyOnceWith(PROJECT, "view", "");
  expect(container.textContent).toContain("Requested on");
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
  await act(async () => {
    button(i18n.t("refusals.blocked.ask"))?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
  const said = container.textContent;
  expect(said).toContain(i18n.t("projects.outOfReach.notMember"));
  expect(said).not.toContain(PROJECT);
  expect(titles.at(-1)).toEqual({ kind: "other", name: i18n.t("projects.outOfReach.title") });
});

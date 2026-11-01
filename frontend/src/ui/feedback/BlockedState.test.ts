// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { askForAccess, listOwnRequests, withdrawRequest, type AccessRequest } from "../../api/access/accessRequestsApi";
import { ALLOWED, refused } from "../../api/access/decisionFixtures";
import i18n from "../../i18n";
import BlockedState from "./BlockedState";

vi.mock("../../api/access/accessRequestsApi", () => ({ askForAccess: vi.fn(), listOwnRequests: vi.fn(), withdrawRequest: vi.fn() }));

const PROPOSE = { needs: "propose", holders: ["Contributors", "Administrators"], deciders: ["Ada Fiktiva", "Bruno Beispiel"], canRequest: true };
const request = (state: AccessRequest["state"]): AccessRequest => ({
  requestId: "fictional-request", projectId: "fictional-project", needs: "propose", reason: "", state, requestedAt: "2026-11-01T09:00:00Z",
});

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(listOwnRequests).mockResolvedValue([]);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
  vi.clearAllMocks();
});

const show = (remedy: typeof PROPOSE) =>
  act(async () => {
    root.render(createElement(BlockedState, { decision: refused(remedy, "fictional-project") }));
    await Promise.resolve();
    await Promise.resolve();
  });
const button = (name: string) => [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === name);

// Spec: accounts.md GS-8 and redesign R3-5 (one component for a refusal): what a decision opens, such
// as a form or a page, shows in BlockedState's place once it is allowed; refused, the refusal stands
// in for it (permissions slice 4).
it("shows what the decision opens once it is allowed, and the refusal in its place", async () => {
  const opened = createElement("p", null, "The fictional import forms");
  await act(async () => { root.render(createElement(BlockedState, { decision: ALLOWED }, opened)); await Promise.resolve(); });
  expect(container.textContent).toBe("The fictional import forms");

  await act(async () => { root.render(createElement(BlockedState, { decision: refused(PROPOSE, "fictional-project") }, opened)); await Promise.resolve(); });
  expect(container.textContent).not.toContain("The fictional import forms");
  expect(container.textContent).toContain("You need “Propose changes”");
});

// Spec: accounts.md GS-8 and redesign R3-5 `blocked`: what is missing, the groups that have it and
// who can add one, as the remedy names them; "an administrator" where it names nobody; Ask with an
// optional reason where one may; "Requested" while one's own request waits.
it("says what is missing, who has it and who can add one, and asks for it with the reason given", async () => {
  vi.mocked(askForAccess).mockResolvedValue(request("pending"));
  await show(PROPOSE);
  expect(container.textContent).toContain("You need “Propose changes”");
  expect(container.textContent).toContain("Contributors and Administrators have it. Ada Fiktiva or Bruno Beispiel can add you.");

  const reason = container.querySelector<HTMLInputElement>("input");
  await act(async () => {
    if (reason === null) return;
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(reason, " To correct three regests ");
    reason.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  await act(async () => { button("Ask for it")?.click(); await Promise.resolve(); await Promise.resolve(); });

  expect(askForAccess).toHaveBeenCalledExactlyOnceWith("fictional-project", "propose", "To correct three regests");
  expect(container.textContent).toContain("Requested on");
  expect(button("Ask for it")).toBeUndefined();
});

it("shows one's own waiting request with Withdraw, and asks again once it is withdrawn", async () => {
  vi.mocked(listOwnRequests).mockResolvedValue([request("pending")]);
  vi.mocked(withdrawRequest).mockResolvedValue(request("withdrawn"));
  await show(PROPOSE);
  expect(container.textContent).toContain("Requested on");

  await act(async () => { button("Withdraw")?.click(); await Promise.resolve(); await Promise.resolve(); });
  expect(withdrawRequest).toHaveBeenCalledWith("fictional-request");
  expect(button("Ask for it")).toBeDefined();
});

it("names an administrator where the remedy names nobody, and offers no Ask where one may not ask", async () => {
  await show({ needs: "create_projects", holders: [], deciders: [], canRequest: false });
  expect(container.textContent).toContain("You need “Create projects”");
  expect(container.textContent).toContain("An administrator can add you.");
  expect(button("Ask for it")).toBeUndefined();
  expect(listOwnRequests).not.toHaveBeenCalled();
});

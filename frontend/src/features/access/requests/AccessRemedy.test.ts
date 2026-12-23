// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  askForAccess,
  listOwnRequests,
  withdrawRequest,
  type AccessRequest,
} from "../../../api/access/accessRequestsApi";
import { refused } from "../../../api/access/decisionFixtures";
import type { AccessRemedy as Remedy, Decision } from "../../../api/access/decisions";
import i18n from "../../../i18n";
import BlockedState from "../../../ui/feedback/BlockedState";
import { RefusalRemedyContext } from "../../../ui/feedback/refusalRemedy";
import AccessRemedy from "./AccessRemedy";

/** As the working app shows a refusal: in its router, with Access's ways on supplied (app/WorkingAppRemedies.tsx). */
const supplied = (element: ReactNode) =>
  createElement(
    RefusalRemedyContext.Provider,
    { value: (decision: Decision) => createElement(AccessRemedy, { decision }) },
    element,
  );
const routed = (decision: Decision) =>
  createElement(MemoryRouter, null, supplied(createElement(BlockedState, { decision })));

vi.mock("../../../api/access/accessRequestsApi", () => ({
  askForAccess: vi.fn(),
  listOwnRequests: vi.fn(),
  withdrawRequest: vi.fn(),
}));

const PROPOSE: Remedy = {
  needs: "propose",
  holders: [
    { name: "Contributors", system: "contributors" },
    { name: "Administrators", system: "project_administrators" },
  ],
  deciders: ["Ada Fiktiva", "Bruno Beispiel"],
  canRequest: true,
};
const request = (state: AccessRequest["state"]): AccessRequest => ({
  requestId: "fictional-request",
  projectId: "fictional-project",
  needs: "propose",
  reason: "",
  state,
  requestedAt: "2026-11-01T09:00:00Z",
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
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  vi.clearAllMocks();
});

const show = (remedy: Remedy) =>
  act(async () => {
    root.render(routed(refused(remedy, "fictional-project")));
    await Promise.resolve();
    await Promise.resolve();
  });
const button = (name: string) =>
  [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === name);

// Spec: accounts.md GS-8 and redesign R3-5 `blocked`: after what is missing and who can add it, Ask
// with an optional reason where one may; "Requested" while one's own request waits.
it("asks for it with the reason given, after the refusal's words", async () => {
  vi.mocked(askForAccess).mockResolvedValue(request("pending"));
  await show(PROPOSE);
  expect(container.textContent).toContain(
    "Contributors and Administrators have it. Ada Fiktiva or Bruno Beispiel can add you.",
  );

  const reason = container.querySelector<HTMLTextAreaElement>("textarea");
  await act(async () => {
    if (reason === null) return;
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(
      reason,
      " To correct three regests ",
    );
    reason.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  await act(async () => {
    button("Ask for it")?.click();
    await Promise.resolve();
    await Promise.resolve();
  });

  expect(askForAccess).toHaveBeenCalledExactlyOnceWith("fictional-project", "propose", "To correct three regests");
  expect(container.textContent).toContain("Requested on");
  expect(button("Ask for it")).toBeUndefined();
});

it("shows one's own waiting request with Withdraw, and asks again once it is withdrawn", async () => {
  vi.mocked(listOwnRequests).mockResolvedValue([request("pending")]);
  vi.mocked(withdrawRequest).mockResolvedValue(request("withdrawn"));
  await show(PROPOSE);
  expect(container.textContent).toContain("Requested on");

  await act(async () => {
    button("Withdraw")?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(withdrawRequest).toHaveBeenCalledWith("fictional-request");
  expect(button("Ask for it")).toBeDefined();
});

it("offers no Ask where one may not ask, and looks up no request", async () => {
  await show({ needs: "create_projects", holders: [], deciders: [], canRequest: false });
  expect(button("Ask for it")).toBeUndefined();
  expect(listOwnRequests).not.toHaveBeenCalled();
});

// Spec: Johannes, 12 Nov 10:38 (todo 3.1.2): a refusal in a project names a way forward, the
// project's Access page, which shows who has the permission and where it is given; one about the
// installation has no project page to lead to.
it("leads a project's refusal to that project's Access page, and an installation's nowhere", async () => {
  await show({ needs: "release", holders: [], deciders: [], canRequest: false });
  const link = [...container.querySelectorAll("a")].find((anchor) =>
    anchor.textContent.startsWith("Open the project's Access page"),
  );
  expect(link?.getAttribute("href")).toBe("/p/fictional-project/settings/access");

  await act(async () => {
    root.render(routed(refused({ needs: "create_projects", holders: [], deciders: [], canRequest: false })));
    await Promise.resolve();
  });
  expect(container.querySelector("a")).toBeNull();
});

// Spec: walk 4 of 17 Nov, fault 3: on the project's Access page itself, a refusal's way to that
// page led to the page the reader was on. No link to the page one is on.
it("offers no way to the project's Access page on that page itself", async () => {
  const access = "/p/fictional-project/settings/access";
  await act(async () => {
    // As the project's tab routes it: its router's basename holds the project (Q-37).
    root.render(
      createElement(
        MemoryRouter,
        { basename: "/p/fictional-project", initialEntries: [access] },
        supplied(
          createElement(BlockedState, {
            decision: refused(
              { needs: "change_rules", holders: [], deciders: [], canRequest: false },
              "fictional-project",
            ),
          }),
        ),
      ),
    );
    await Promise.resolve();
  });
  expect(container.querySelector(`a[href="${access}"]`)).toBeNull();
  expect(container.textContent).toContain(i18n.t("refusals.blocked.administrator"));
});

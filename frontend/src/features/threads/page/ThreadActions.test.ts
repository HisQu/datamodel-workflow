// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import ThreadActions from "./ThreadActions";
import { ThreadContext, type ThreadContextValue } from "./threadPageContext";
import type { StepRunner } from "./useStepRunner";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }) }));
vi.mock("../hosting/HandOffDialog", () => ({ default: () => null }));
vi.mock("../removal/RemoveRunDialog", () => ({ default: () => null }));
vi.mock("../../../api/access/accessRequestsApi", () => ({ listOwnRequests: vi.fn(() => Promise.resolve([])) }));

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  container.remove();
  vi.unstubAllGlobals();
});

/** A saved Run someone else hosts, which the viewer reads: module C's decision on its fork is `fork`. */
async function show(fork: Record<string, unknown>, onForkAt: ((entryNumber: number) => void) | null, answer: Record<string, unknown> | null = null): Promise<void> {
  const answering = answer === null ? [] : [{ action: "answer_request", target: "2", ...answer }];
  const viewer = { actions: [{ action: "post_message", target: null, refusal: "saved_not_host", concern: "viewer" }, { action: "fork", target: null, ...fork }, ...answering] };
  const overview = { projectId: "fictional-project", workflow: null, attachedConnector: null, bindings: {}, settings: {}, title: "Release the fictional register", viewer };
  const context = { threadId: "thread-1", overview, onForkAt } as unknown as ThreadContextValue;
  const runner = { state: { status: "idle" }, act: vi.fn() } as unknown as StepRunner;
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(ThreadContext.Provider, { value: context }, createElement(ThreadActions, { lastEntryNumber: 2, members: [], runner }))));
    await Promise.resolve();
  });
}

it("keeps a Fork the server refuses for a missing permission in view, locked and not leading; one it allows leads", async () => {
  // Spec: the orchestrator's walk on ba58c3c7c, fault 3: on Bruno's release Run Konrad was offered a primary Fork that
  // RunAdmission refuses; module C's fork decision carries that refusal with module A's remedy, so the header shows it.
  const remedy = { needs: "release", holders: ["Administrators"], deciders: ["Bruno Beispiel"], can_request: false };
  const onForkAt = vi.fn();
  await show({ refusal: "missing_permission", concern: "viewer", remedy }, null);
  const locked = container.querySelector("button");
  expect(locked?.textContent).toBe("threads.fork.atLatest");
  expect(locked?.getAttribute("aria-disabled")).toBe("true");
  expect(locked?.className).not.toContain("app-button-primary");
  await act(async () => { locked?.click(); await Promise.resolve(); });
  expect(onForkAt).not.toHaveBeenCalled();
  expect(container.textContent).toContain("refusals.blocked.haveIt");

  await show({ refusal: null, concern: null, remedy: null }, onForkAt);
  const allowed = container.querySelector("button");
  expect(allowed?.hasAttribute("aria-disabled")).toBe(false);
  expect(allowed?.className).toContain("app-button-primary");
  await act(async () => { allowed?.click(); await Promise.resolve(); });
  expect(onForkAt).toHaveBeenCalledWith(2);
});

it("leaves Fork out of the header where the waiting step offers it, its host unable to answer", async () => {
  // Spec: the orchestrator's walk on 710adf694, fault 1: on held-release Bruno was offered Fork three times; the step's
  // "Fork and run it yourself" is the one place.
  const remedy = { needs: "release", holders: ["Administrators"], deciders: [], can_request: false };
  await show({ refusal: null, concern: null, remedy: null }, vi.fn(), { refusal: "host_lacks_permission", concern: "state", remedy });
  expect(container.textContent).not.toContain("threads.fork.atLatest");
});

it("shows no Fork to a reader without the right to propose changes, as before, on a release Run too", async () => {
  // Spec: the orchestrator's walk on 710adf694, fault 3: Clara's locked Fork named only "Propose changes" on a release
  // Run. Like Create a process schema from this Run and Remove, which the header leaves out for whoever lacks them, a
  // Fork she never had isn't shown; only what the Run's Workflow needs is shown locked.
  const remedy = { needs: "propose", holders: ["Administrators", "Contributors"], deciders: [], can_request: true };
  await show({ refusal: "missing_permission", concern: "viewer", remedy }, null);
  expect(container.textContent).not.toContain("threads.fork.atLatest");
});

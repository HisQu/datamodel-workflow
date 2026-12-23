// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import ThreadActions from "./ThreadActions";
import { ThreadContext, type ThreadContextValue } from "./threadPageContext";
import type { StepRunner } from "./useStepRunner";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../hosting/HandOffDialog", () => ({ default: () => null }));
vi.mock("../removal/RemoveRunDialog", () => ({ default: () => null }));
vi.mock("../../../api/access/accessRequestsApi", () => ({ listOwnRequests: vi.fn(() => Promise.resolve([])) }));
const preparation = vi.hoisted(() => ({ prepare: vi.fn() }));
vi.mock("../prepare", () => ({ useThreadPreparation: () => preparation }));

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
  vi.unstubAllGlobals();
});

/** A saved Run someone else hosts, which the viewer reads: module C's decision on its fork is `fork`. */
async function show(
  fork: Record<string, unknown>,
  onForkAt: ((entryNumber: number) => void) | null,
  answer: Record<string, unknown> | null = null,
  latest: Record<string, unknown> = fork,
): Promise<void> {
  const answering = answer === null ? [] : [{ action: "answer_request", target: "2", ...answer }];
  const viewer = {
    actions: [
      { action: "post_message", target: null, refusal: "saved_not_host", concern: "viewer" },
      { action: "fork", target: null, ...fork },
      { action: "fork_at_latest", target: null, ...latest },
      ...answering,
    ],
  };
  await render(
    {
      projectId: "fictional-project",
      workflow: null,
      attachedConnector: null,
      bindings: {},
      settings: {},
      title: "Release the fictional register",
      viewer,
    },
    onForkAt,
  );
}

async function render(
  overview: Record<string, unknown>,
  onForkAt: ((entryNumber: number) => void) | null,
): Promise<void> {
  const context = { threadId: "thread-1", overview, onForkAt } as unknown as ThreadContextValue;
  const runner = { state: { status: "idle" }, act: vi.fn() } as unknown as StepRunner;
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(
          ThreadContext.Provider,
          { value: context },
          createElement(ThreadActions, { lastEntryNumber: 2, members: [], runner }),
        ),
      ),
    );
    await Promise.resolve();
  });
}

it("starts many documents in the Run's preparation, beginning from this Run's process schema, versions and settings", async () => {
  // Spec: SB-21, F31 and UC-8: no modal; a batch is a Run's preparation whose first values are the vetted Run's.
  const settings = {
    route: { kind: "agent", agent_id: "fictional-agent", model_id: null },
    permission_profile: "dmw_tools_only",
  };
  const bindings = { content_version: "content@c1", corpus_version: "letters@v1" };
  const viewer = { actions: [{ action: "run_on_many", target: null, refusal: null, concern: null, remedy: null }] };
  await render(
    {
      projectId: "fictional-project",
      workflow: "annotate@w1",
      attachedConnector: null,
      bindings,
      settings,
      title: "Annotate letter 1",
      viewer,
    },
    null,
  );
  const many = [...container.querySelectorAll("button")].find((button) => button.textContent === "batches.start.open");
  await act(async () => {
    many?.click();
    await Promise.resolve();
  });
  expect(preparation.prepare).toHaveBeenCalledWith(
    expect.objectContaining({
      kind: "run",
      workflow: "annotate@w1",
      contentVersion: "content@c1",
      entries: [],
      batchFrom: { title: "Annotate letter 1", settings, corpusVersion: "letters@v1" },
    }),
  );
});

it("leads with Fork for a viewer who may propose changes but not write in the Run, and forks at the latest entry", async () => {
  // Spec: Sol's round on 2912df2bd, P2 1: opening a fork is the right to propose changes; whether a fork may start is its
  // own plan's, which the fork preparation shows for the entry chosen (ForkPreparation.test.ts).
  const onForkAt = vi.fn();
  await show({ refusal: null, concern: null, remedy: null }, onForkAt);
  const allowed = container.querySelector("button");
  expect(allowed?.hasAttribute("aria-disabled")).toBe(false);
  expect(allowed?.className).toContain("app-button-primary");
  await act(async () => {
    allowed?.click();
    await Promise.resolve();
  });
  expect(onForkAt).toHaveBeenCalledWith(2);
});

it("leaves Fork out of the header where the waiting step offers it, its host unable to answer", async () => {
  // Spec: the orchestrator's walk on 710adf694, fault 1: on held-release Bruno was offered Fork three times; the step's
  // "Fork and run it yourself" is the one place.
  const remedy = { needs: "release", holders: ["Administrators"], deciders: [], can_request: false };
  await show({ refusal: null, concern: null, remedy: null }, vi.fn(), {
    refusal: "host_lacks_permission",
    concern: "state",
    remedy,
  });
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

it("keeps Fork, not leading, where a fork at the latest entry needs what the viewer lacks for the Run's process schema", async () => {
  // Spec: the orchestrator's walk on d0763d1ea, fault 3: on Bruno's release Run, Konrad's primary Fork led only to
  // "You need …"; module C's `fork_at_latest` says so, with its source, and an earlier entry may still need nothing.
  const remedy = { needs: "release", holders: ["Administrators"], deciders: [], can_request: false };
  await show({ refusal: null, concern: null, remedy: null }, vi.fn(), null, {
    refusal: "missing_permission",
    concern: "viewer",
    remedy,
    permission_source: "process_schema",
  });
  const fork = container.querySelector("button");
  expect(fork?.textContent).toBe("threads.fork.atLatest");
  expect(fork?.hasAttribute("aria-disabled")).toBe(false);
  expect(fork?.className).not.toContain("app-button-primary");
});

it("keeps Fork, not leading, in the header of a Run its host can't answer where its step offers the viewer no fork", async () => {
  // Spec: Sol's round on 07cdaf562, P2 1: a contributor could fork at an entry before a switch to a release process
  // schema, but the held step offers no fork for what that schema needs, and the header had left Fork to the step.
  const remedy = { needs: "release", holders: ["Administrators"], deciders: [], can_request: false };
  const onForkAt = vi.fn();
  await show(
    { refusal: null, concern: null, remedy: null },
    onForkAt,
    { refusal: "host_lacks_permission", concern: "state", remedy },
    { refusal: "missing_permission", concern: "viewer", remedy, permission_source: "process_schema" },
  );
  const fork = container.querySelector("button");
  expect(fork?.textContent).toBe("threads.fork.atLatest");
  expect(fork?.className).not.toContain("app-button-primary");
  await act(async () => {
    fork?.click();
    await Promise.resolve();
  });
  expect(onForkAt).toHaveBeenCalledWith(2);
});

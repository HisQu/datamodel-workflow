// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ALLOWED, refused } from "../../../../api/access/decisionFixtures";
import type { Decision } from "../../../../api/access/decisions";
import { previewFork, type ForkPreview } from "../../../../api/threads/forkReads";
import type { ForkChoice } from "../../../../api/threads/threadsApi";
import { UiErrorException } from "../../../../errors/uiError";
import { withWorkspace } from "../../../../shell/workspace/workspaceTestFixture";
import { startFork } from "../startCommands";
import ForkPreparation from "./ForkPreparation";

const BINDINGS = vi.hoisted(() => ({
  content_version: "fictional-content@c0ffee1",
  corpus_version: null,
  subject: null,
}));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../../api/access/accessRequestsApi", () => ({ listOwnRequests: vi.fn(() => Promise.resolve([])) }));
vi.mock("../../../../api/threads/threadsApi", () => ({
  ENTRIES_PAGE_LIMIT: 100,
  readThread: vi.fn(() =>
    Promise.resolve({
      threadId: "thread-1",
      projectId: "fictional-project",
      title: "Fictional register",
      workflow: null,
      lastEntryNumber: 0,
    }),
  ),
  readEntries: vi.fn(() => Promise.resolve({ entries: [] })),
}));
vi.mock("../../../../api/threads/forkReads", () => ({
  readForkPoint: vi.fn((_thread: string, atEntry: number) =>
    Promise.resolve({ atEntry, bindings: BINDINGS, workflow: null }),
  ),
  previewFork: vi.fn(),
}));
vi.mock("../../../../api/content/workflowsApi", () => ({
  listWorkflows: vi.fn(() => Promise.resolve({ version: BINDINGS.content_version, workflows: [] })),
}));
vi.mock("../../data/useThreadProcess", () => ({
  useThreadProcess: () => ({ state: { status: "loaded", value: null } }),
}));
vi.mock("../startCommands", () => ({ startFork: vi.fn(() => Promise.resolve({ threadId: "fork-1" })) }));

let container: HTMLDivElement;
let root: Root | null = null;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
});

async function unmount(): Promise<void> {
  const shown = root;
  root = null;
  if (shown !== null)
    await act(async () => {
      shown.unmount();
      await Promise.resolve();
    });
}

afterEach(async () => {
  await unmount();
  container.remove();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

const settled = () => new Promise((resolve) => setTimeout(resolve, 0));

/** The fork's own plan as the server previews it: nothing to keep, and its decision. */
const preview = (choice: ForkChoice, decision: Decision): ForkPreview =>
  ({
    atEntry: choice.atEntry,
    workflow: null,
    continueWithStep: null,
    steps: [],
    notes: [],
    decision,
    permissionSource: decision.refusal === null ? null : "process_schema",
  }) as ForkPreview;

function button(label: string): HTMLButtonElement {
  const found = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  if (found === undefined) throw new Error(`no ${label} button in ${container.textContent}`);
  return found;
}

/** The fork preparation opened at `atEntry`, as a fresh pane. */
async function prepare(atEntry: number): Promise<HTMLButtonElement> {
  await unmount();
  const intent = {
    kind: "fork",
    projectId: "fictional-project",
    threadId: "thread-1",
    atEntry,
    returnTo: null,
  } as const;
  const shown = createRoot(container);
  root = shown;
  await act(async () => {
    shown.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(ForkPreparation, { intent, requestKey: "fork-request", onStarted: vi.fn() }),
        ),
      ),
    );
    await settled();
  });
  return button("threads.fork.submit");
}

it("shows the server's refusal of the fork chosen, from its own plan, and starts only one it allows", async () => {
  // Spec: Sol's round on 2912df2bd, P2 1: a Run switched to a release process schema; a contributor opens its fork,
  // and a fork at an entry whose process schema needs releasing is refused there with what would open it, while one at
  // an earlier entry, whose process schema needs nothing, starts as the fork route admits it.
  const releasing = refused(
    { needs: "release", holders: [{ name: "Administrators", system: null }], deciders: [], canRequest: false },
    "fictional-project",
  );
  vi.mocked(previewFork).mockImplementation((_thread, _project, choice) =>
    Promise.resolve(preview(choice, choice.atEntry === 4 ? releasing : ALLOWED)),
  );

  const refusedFork = await prepare(4);
  expect(container.textContent).toContain("refusals.blocked.need");
  // The orchestrator's walk on d0763d1ea, fault 3: the refusal says why, in one line.
  expect(container.textContent).toContain("threads.fork.needsWhy");
  // The walk 4 on 07cdaf562, l-en-01: the greyed Fork says on hover what the block above it says.
  expect(refusedFork.getAttribute("aria-disabled")).toBe("true");
  expect(document.getElementById(refusedFork.getAttribute("aria-describedby") ?? "")?.textContent).toContain(
    "refusals.blocked.need",
  );
  await act(async () => {
    refusedFork.click();
    await settled();
  });
  expect(startFork).not.toHaveBeenCalled();

  const allowedFork = await prepare(2);
  expect(container.textContent).not.toContain("refusals.blocked.need");
  expect(container.textContent).not.toContain("threads.fork.needsWhy");
  expect(allowedFork.disabled).toBe(false);
  await act(async () => {
    allowedFork.click();
    await settled();
  });
  expect(startFork).toHaveBeenCalledWith(expect.objectContaining({ atEntry: 2, threadId: "thread-1" }));
});

it("holds the fork while its decision is unknown, and offers to read it again when it couldn't be", async () => {
  // Spec: Sol's round on 2912df2bd, P2 1, as for every start (Sol r1 R1 and r2 R1 of 12 Nov): a fork doesn't start
  // before the server's decision on it is known, nor after reading it failed.
  vi.mocked(previewFork).mockReturnValue(new Promise<ForkPreview>(() => undefined));
  expect((await prepare(2)).disabled).toBe(true);

  vi.mocked(previewFork).mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  expect((await prepare(3)).disabled).toBe(true);
  vi.mocked(previewFork).mockImplementation((_thread, _project, choice) => Promise.resolve(preview(choice, ALLOWED)));
  await act(async () => {
    button("errors.retry").click();
    await settled();
  });
  expect(button("threads.fork.submit").disabled).toBe(false);
});

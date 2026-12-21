// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listConnectors, type ListedConnector } from "../../../../api/connectorsApi";
import { listRouteOptions, type RouteOptionListing } from "../../../../api/threads/routeOptions";
import { changeSettings, type ThreadStepPlan } from "../../../../api/threads/threadsApi";
import type { ThreadEntry } from "../../../../api/threads/liveMessages";
import type { ThreadOverview } from "../../../../api/threads/threadDecoders";
import i18n from "../../../../i18n";
import { SessionContext, type SessionContextValue } from "../../../../session/sessionContext";
import RunDefaultRouteProvider from "../../llmChoice/RunDefaultRouteProvider";
import { ThreadContext, type ThreadContextValue } from "../threadPageContext";
import type { StepRunner } from "../useStepRunner";
import CurrentStep from "./CurrentStep";
import type { StepFocusView } from "./useStepFocus";
import { LLM_ROUTE_PICK } from "../../../../api/content/presentationFixtures";

/**
 * #234 through the step's own Try again: a failed agent step whose LLM the Run's PC no longer
 * runs gets its replacement at the step, and Try again runs it only once a usable LLM is saved
 * in the Run's settings (the review of 0ebaf7030, items 1, 2 and 4). Fictional PCs and LLMs.
 */

vi.mock("../../../../api/connectorsApi", () => ({ listConnectors: vi.fn() }));
vi.mock("../../../../api/threads/routeOptions", () => ({ listRouteOptions: vi.fn() }));
vi.mock("../../../../api/threads/threadsApi", async (original) => ({
  ...(await original<object>()),
  changeSettings: vi.fn(() => Promise.resolve()),
  readThread: vi.fn(),
}));
vi.mock("../../stepPlans/usePromptParts", () => ({ usePromptParts: () => null }));
vi.mock("./useDraftStepPlan", () => ({ useDraftStepPlan: () => null }));
vi.mock("../../../../shell/workspace", () => ({
  useWorkspace: () => ({ open: vi.fn() }),
  usePaneQuery: () => [new URLSearchParams(), vi.fn()],
}));
vi.mock("../../prepare", () => ({
  useThreadPreparation: () => ({ prepare: vi.fn() }),
  useNewThread: () => ({
    status: "may",
    decision: { refusal: null, concern: null, remedy: null, projectId: "fictional-project" },
  }),
  useHerePath: () => "/threads/thread-1",
  editIntent: vi.fn(),
}));

const modelA = { kind: "agent", agent_id: "fictional-agent", model_id: "model-a" } as const;
const modelB = { kind: "agent", agent_id: "fictional-agent", model_id: "model-b" } as const;
const pc = {
  connectorId: "pc-b",
  state: "active",
  name: "Fictional PC B",
  device: { label: "Fictional PC B" },
  status: {
    online: true,
    agents: [
      {
        agentId: "fictional-agent",
        title: null,
        status: "ready",
        unavailableBecause: null,
        models: [
          { modelId: "model-a", displayName: "Model A" },
          { modelId: "model-b", displayName: "Model B" },
        ],
        reasoningEfforts: [],
      },
    ],
    apiRoutes: [],
    permissionProfiles: [],
  },
} as unknown as ListedConnector;
/** The server's options on PC B: model A no longer runs there, model B does. */
const served: RouteOptionListing = {
  reportReceivedAt: null,
  overridesUsed: [],
  workspaceFileSteps: [],
  suggestedPermissionProfile: "reviewed-b",
  needsRoute: true,
  options: [
    {
      route: modelA,
      available: false,
      unavailableReason: "model_unavailable",
      routeIdentity: null,
      capabilities: [],
      fits: [],
      runsEveryTurn: false,
      dropsDefaultReplyTools: false,
    },
    {
      route: modelB,
      available: true,
      unavailableReason: null,
      routeIdentity: null,
      capabilities: [],
      fits: [],
      runsEveryTurn: true,
      dropsDefaultReplyTools: false,
    },
  ],
};
/** The server's options on PC B while both LLMs run there. */
const bothRun: RouteOptionListing = {
  ...served,
  options: served.options.map((option) => ({
    ...option,
    available: true,
    unavailableReason: null,
    runsEveryTurn: true,
  })),
};
const plan = {
  stepKey: "extract",
  name: "Extract",
  stepKind: "agent",
  ready: true,
  waitsFor: [],
  reasons: [],
  inputs: [],
  asked: [],
  prompt: null,
  llmRequirements: {
    requirements: [],
    routePick: LLM_ROUTE_PICK,
  },
  needsPerson: false,
  usesLlm: true,
  runsWith: { route: modelA, own: false },
} as unknown as ThreadStepPlan;
const runner: StepRunner = { state: { status: "idle" }, run: vi.fn(), act: vi.fn() };

/** The Run, live on `runsOn` or saved off every PC (`null`), its default LLM `route`, as its overview says after each settings entry. */
function overviewWith(route: typeof modelA | typeof modelB, runsOn: string | null): ThreadOverview {
  return {
    threadId: "thread-1",
    workflow: "workflow@1",
    state: runsOn === null ? "saved" : "live",
    attachedConnector: runsOn,
    host: "owner",
    projectId: "fictional-project",
    needs: { connector: true, llm: true },
    bindings: {},
    lastEntryNumber: 12,
    settings: {
      route,
      step_routes: {},
      permission_profile: "reviewed-b",
      fallback_routes: [],
      reply_tools: { dmw: [], skill_servers: [], agent_skills: [] },
    },
    viewer: {
      actions: [
        { action: "run_step", target: "extract", refusal: null },
        { action: "change_settings", target: null, refusal: null },
        { action: "attach", target: null, refusal: null },
      ],
    },
  } as unknown as ThreadOverview;
}

let container: HTMLDivElement;
let root: Root;

async function show(route: typeof modelA | typeof modelB, runsOn: string | null = "pc-b"): Promise<void> {
  const overview = overviewWith(route, runsOn);
  const context = {
    threadId: "thread-1",
    overview,
    viewerIsHost: true,
    openTurn: null,
    stepName: () => "Extract",
    currentStep: { current: null },
    highlightedEntry: null,
  } as unknown as ThreadContextValue;
  const focus: StepFocusView = {
    current: { stepKey: "extract", position: 1, state: "failed", shown: "failed" },
    steps: new Map(),
    plans: new Map([["extract", { ...plan, runsWith: { route, own: false } }]]),
    waitingRequest: null,
    bindings: null,
    failedAttempt: 4,
    failedEnding: null,
    sentBack: null,
    readFailed: null,
    retryRead: () => undefined,
  } as unknown as StepFocusView;
  const draft = {
    current: focus.current,
    values: {},
    plan: null,
    pending: false,
    change: () => undefined,
    readFailed: null,
    retryRead: () => undefined,
  };
  await act(async () => {
    // Signed out: the picker reads no one's stars.
    const session = { session: { status: "signedOut" } } as unknown as SessionContextValue;
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(
          SessionContext.Provider,
          { value: session },
          createElement(
            ThreadContext.Provider,
            { value: context },
            createElement(
              RunDefaultRouteProvider,
              null,
              createElement(CurrentStep, { focus, runner, draft, earlier: [] } as unknown as Parameters<
                typeof CurrentStep
              >[0]),
            ),
          ),
        ),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
}

const button = (text: string) =>
  [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === text);
const tryAgain = () => button("Try again");
/** Why Try again waits: said beside it at rest, and named as its description (the visual review of b54e79ecc, V234-1). */
const reasonOf = (held: HTMLButtonElement | undefined) =>
  document.getElementById(held?.getAttribute("aria-describedby") ?? "")?.textContent;
async function pick(name: string): Promise<void> {
  const option = [...container.querySelectorAll('[role="option"]')].find((candidate) =>
    candidate.textContent.includes(name),
  );
  await act(async () => {
    option?.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await Promise.resolve();
  });
}

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  await i18n.changeLanguage("en");
  vi.mocked(listConnectors).mockResolvedValue([pc]);
  vi.mocked(listRouteOptions).mockResolvedValue(served);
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

it("holds Try again while the step's LLM isn't run, and while its replacement is saved; then retries the same step with it", async () => {
  let saved: () => void = () => undefined;
  vi.mocked(changeSettings).mockReturnValueOnce(
    new Promise<ThreadEntry>((resolve) => {
      saved = () => {
        resolve({} as ThreadEntry);
      };
    }),
  );
  await show(modelA);

  expect(tryAgain()?.disabled).toBe(true);
  await act(async () => {
    tryAgain()?.click();
    await Promise.resolve();
  });
  expect(runner.run).not.toHaveBeenCalled();

  await pick("Model B");
  expect(changeSettings).toHaveBeenCalledExactlyOnceWith(
    "thread-1",
    12,
    expect.objectContaining({ route: modelB }) as unknown,
    {},
  );
  await act(async () => {
    tryAgain()?.click();
    await Promise.resolve();
  });
  expect(runner.run).not.toHaveBeenCalled();

  // The save lands and the Run's settings entry brings the new default.
  await act(async () => {
    saved();
    await Promise.resolve();
  });
  await show(modelB);
  expect(tryAgain()?.disabled).toBe(false);
  await act(async () => {
    tryAgain()?.click();
    await Promise.resolve();
  });

  expect(runner.run).toHaveBeenCalledExactlyOnceWith("extract", {});
});

// Spec: review R2-01: until the PC's answer is read, nothing confirms the LLM runs, so Try again waits for it.
it("holds Try again while the PC's LLMs are read", async () => {
  vi.mocked(listRouteOptions).mockReturnValue(new Promise<RouteOptionListing>(() => undefined));
  await show(modelB);

  expect(tryAgain()?.disabled).toBe(true);
  expect(reasonOf(tryAgain())).toBe("Loading LLMs…");
});

// Spec: review R2-02: a replacement that wasn't saved holds Try again even while the Run's LLM still runs, as the host
// chose not to run with it; a later change of the Run's LLM, from anywhere, supersedes the refusal.
it("holds Try again after a refused save, though the Run's LLM still runs, until the Run's LLM changes", async () => {
  vi.mocked(listRouteOptions).mockResolvedValue(bothRun);
  vi.mocked(changeSettings).mockRejectedValueOnce(new Error("fictional refused save"));
  await show(modelA);
  expect(tryAgain()?.disabled).toBe(false);

  await act(async () => {
    button("Change")?.click();
    await Promise.resolve();
  });
  await pick("Model B");
  await act(async () => {
    await Promise.resolve();
  });
  await act(async () => {
    tryAgain()?.click();
    await Promise.resolve();
  });
  expect(tryAgain()?.disabled).toBe(true);
  expect(reasonOf(tryAgain())).toBe("The chosen LLM wasn't saved. Choose it again.");
  expect(runner.run).not.toHaveBeenCalled();

  await show(modelB);
  await act(async () => {
    tryAgain()?.click();
    await Promise.resolve();
  });
  expect(runner.run).toHaveBeenCalledExactlyOnceWith("extract", {});
});

// Spec: review R2-01: the Try again of a Run saved off every PC doesn't look as if it would run, though a PC of the
// host's runs its LLM: it says what is missing.
it("holds Try again of a Run that runs on no PC, and says it must run somewhere first", async () => {
  await show(modelB, null);

  expect(tryAgain()?.disabled).toBe(true);
  expect(reasonOf(tryAgain())).toBe("This Run isn't running on a PC. Choose where it runs first.");
  expect(button("Choose where it runs…")).toBeDefined();
  await act(async () => {
    tryAgain()?.click();
    await Promise.resolve();
  });
  expect(runner.run).not.toHaveBeenCalled();
});

// Spec: the visual review of b54e79ecc (V234-2, V234-3): the failed step leads to its attempt in the log, which says
// what went wrong, instead of repeating it; before anything is chosen, the picker says a choice there changes the Run's
// default, not this step alone; the LLM that no longer runs is named whole, with its reason.
it("leads a failed step to its attempt in the log, and says before choosing that the choice changes the Run's default", async () => {
  await show(modelA);

  expect(container.querySelector('a[href$="#4"]')?.textContent).toBe("See why in the log");
  expect(container.textContent).not.toContain("reached the provider");
  expect(container.textContent).toContain(
    "Your choice changes the Run's default: every step without its own LLM runs with it.",
  );
  const gone = [...container.querySelectorAll('[role="option"]')].find((option) =>
    option.textContent.includes("Model A"),
  );
  expect(gone?.getAttribute("aria-disabled")).toBe("true");
  expect(gone?.textContent).toContain("this LLM is not offered");
});

// Spec: the orchestrator's last round on #234 (inherited P2, server sessions.py refuses a step whose LLM lacks a
// capability it requires): a failed step on the Run's default retries only where the server's options for that step say
// the default runs it (`runsEveryTurn`), though the default runs on the PC and serves the Run's other turns.
it("holds Try again of a step on the Run's default where the default lacks what that step requires", async () => {
  const lacksForStep: RouteOptionListing = {
    ...bothRun,
    options: bothRun.options.map((option) =>
      option.route.model_id === "model-b"
        ? {
            ...option,
            runsEveryTurn: false,
            fits: [{ stepKey: "extract", requirements: [], gaps: [{ capability: "tools", known: "no" }] }],
          }
        : option,
    ),
  };
  vi.mocked(listRouteOptions).mockImplementation((_threadId, _connectorId, _signal, stepKey) =>
    Promise.resolve(stepKey === "extract" ? lacksForStep : bothRun),
  );
  await show(modelB);

  expect(tryAgain()?.disabled).toBe(true);
  expect(reasonOf(tryAgain())).toBe("Fictional PC B: lacks tools. Choose another.");
  await act(async () => {
    tryAgain()?.click();
    await Promise.resolve();
  });
  expect(runner.run).not.toHaveBeenCalled();
});

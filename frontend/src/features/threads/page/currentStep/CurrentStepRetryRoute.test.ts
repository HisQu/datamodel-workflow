// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listConnectors, type ListedConnector } from "../../../../api/connectorsApi";
import { listRouteOptions, type RouteOptionListing } from "../../../../api/threads/routeOptions";
import type { ThreadStepPlan } from "../../../../api/threads/threadsApi";
import type { ThreadOverview } from "../../../../api/threads/threadDecoders";
import i18n from "../../../../i18n";
import { SessionContext, type SessionContextValue } from "../../../../session/sessionContext";
import { changeThreadSettings } from "../../data/settingsChanges";
import RunDefaultRouteProvider from "../../llmChoice/RunDefaultRouteProvider";
import { ThreadContext, type ThreadContextValue } from "../threadPageContext";
import type { StepRunner } from "../useStepRunner";
import CurrentStep from "./CurrentStep";
import type { StepFocusView } from "./useStepFocus";

/**
 * #234 through the step's own Try again: a failed agent step whose LLM the Run's PC no longer
 * runs gets its replacement at the step, and Try again runs it only once a usable LLM is saved
 * in the Run's settings (the review of 0ebaf7030, items 1, 2 and 4). Fictional PCs and LLMs.
 */

vi.mock("../../../../api/connectorsApi", () => ({ listConnectors: vi.fn() }));
vi.mock("../../../../api/threads/routeOptions", () => ({ listRouteOptions: vi.fn() }));
vi.mock("../../data/settingsChanges", () => ({ changeThreadSettings: vi.fn() }));
vi.mock("../../stepPlans/usePromptParts", () => ({ usePromptParts: () => null }));
vi.mock("./useDraftStepPlan", () => ({ useDraftStepPlan: () => null }));
vi.mock("../../../../shell/workspace", () => ({ useWorkspace: () => ({ open: vi.fn() }), usePaneQuery: () => [new URLSearchParams(), vi.fn()] }));
vi.mock("../../prepare", () => ({
  useThreadPreparation: () => ({ prepare: vi.fn() }),
  useNewThread: () => ({ status: "may", decision: { refusal: null, concern: null, remedy: null, projectId: "fictional-project" } }),
  useHerePath: () => "/threads/thread-1",
  editIntent: vi.fn(),
}));

const modelA = { kind: "agent", agent_id: "fictional-agent", model_id: "model-a" } as const;
const modelB = { kind: "agent", agent_id: "fictional-agent", model_id: "model-b" } as const;
const pc = { connectorId: "pc-b", state: "active", name: "Fictional PC B", device: { label: "Fictional PC B" }, status: { online: true, agents: [{ agentId: "fictional-agent", title: null, status: "ready", unavailableBecause: null, models: [{ modelId: "model-b", displayName: "Model B" }], reasoningEfforts: [] }], apiRoutes: [], permissionProfiles: [] } } as unknown as ListedConnector;
/** The server's options on PC B: model A no longer runs there, model B does. */
const served: RouteOptionListing = {
  reportReceivedAt: null, overridesUsed: [], workspaceFileSteps: [], suggestedPermissionProfile: "reviewed-b", needsRoute: true,
  options: [
    { route: modelA, available: false, unavailableReason: "model_unavailable", routeIdentity: null, capabilities: [], fits: [], runsEveryTurn: false, dropsDefaultReplyTools: false },
    { route: modelB, available: true, unavailableReason: null, routeIdentity: null, capabilities: [], fits: [], runsEveryTurn: true, dropsDefaultReplyTools: false },
  ],
};
const plan = { stepKey: "extract", name: "Extract", stepKind: "agent", ready: true, waitsFor: [], reasons: [], inputs: [], asked: [], prompt: null, llmRequirements: { routeType: "https://w3id.org/hisqu/dmw/process#LlmRoute", requirements: [] }, needsPerson: false, usesLlm: true, runsWith: { route: modelA, own: false } } as unknown as ThreadStepPlan;
const runner: StepRunner = { state: { status: "idle" }, run: vi.fn(), act: vi.fn() };

/** The live Run on PC B, its default LLM `route`, as its overview says after each settings entry. */
function overviewWith(route: typeof modelA | typeof modelB): ThreadOverview {
  return {
    threadId: "thread-1", workflow: "workflow@1", state: "live", attachedConnector: "pc-b", host: "owner", projectId: "fictional-project",
    needs: { connector: true, llm: true }, bindings: {}, lastEntryNumber: 12,
    settings: { route, step_routes: {}, permission_profile: "reviewed-b", fallback_routes: [], reply_tools: { dmw: [], skill_servers: [], agent_skills: [] } },
    viewer: { actions: [{ action: "run_step", target: "extract", refusal: null }, { action: "change_settings", target: null, refusal: null }] },
  } as unknown as ThreadOverview;
}

let container: HTMLDivElement;
let root: Root;

async function show(route: typeof modelA | typeof modelB): Promise<void> {
  const overview = overviewWith(route);
  const context = { threadId: "thread-1", overview, viewerIsHost: true, openTurn: null, stepName: () => "Extract", currentStep: { current: null }, highlightedEntry: null } as unknown as ThreadContextValue;
  const focus: StepFocusView = { current: { stepKey: "extract", position: 1, state: "failed", shown: "failed" }, steps: new Map(), plans: new Map([["extract", { ...plan, runsWith: { route, own: false } }]]), waitingRequest: null, bindings: null } as unknown as StepFocusView;
  const draft = { current: focus.current, values: {}, plan: null, pending: false, change: () => undefined };
  await act(async () => {
    // Signed out: the picker reads no one's stars.
    const session = { session: { status: "signedOut" } } as unknown as SessionContextValue;
    root.render(createElement(SessionContext.Provider, { value: session }, createElement(ThreadContext.Provider, { value: context }, createElement(RunDefaultRouteProvider, null, createElement(CurrentStep, { focus, runner, draft, earlier: [] } as unknown as Parameters<typeof CurrentStep>[0])))));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
}

const tryAgain = () => [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === "Try again");
async function pick(name: string): Promise<void> {
  const option = [...container.querySelectorAll('[role="option"]')].find((candidate) => candidate.textContent.includes(name));
  await act(async () => { option?.dispatchEvent(new MouseEvent("mousedown", { bubbles: true })); await Promise.resolve(); });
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
  await act(async () => { root.unmount(); await Promise.resolve(); });
  container.remove();
  vi.unstubAllGlobals();
});

it("holds Try again while the step's LLM isn't run, and while its replacement is saved; then retries the same step with it", async () => {
  let saved: () => void = () => undefined;
  vi.mocked(changeThreadSettings).mockReturnValueOnce(new Promise<void>((resolve) => { saved = resolve; }));
  await show(modelA);

  expect(tryAgain()?.getAttribute("aria-disabled")).toBe("true");
  await act(async () => { tryAgain()?.click(); await Promise.resolve(); });
  expect(runner.run).not.toHaveBeenCalled();

  await pick("Model B");
  expect(changeThreadSettings).toHaveBeenCalledExactlyOnceWith("thread-1", 12, expect.objectContaining({ route: modelB }) as unknown, {});
  await act(async () => { tryAgain()?.click(); await Promise.resolve(); });
  expect(runner.run).not.toHaveBeenCalled();

  // The save lands and the Run's settings entry brings the new default.
  await act(async () => { saved(); await Promise.resolve(); });
  await show(modelB);
  expect(tryAgain()?.getAttribute("aria-disabled")).toBeNull();
  await act(async () => { tryAgain()?.click(); await Promise.resolve(); });

  expect(runner.run).toHaveBeenCalledExactlyOnceWith("extract", {});
});

it("keeps Try again held when the replacement couldn't be saved, as the Run still has the LLM its PC doesn't run", async () => {
  vi.mocked(changeThreadSettings).mockRejectedValueOnce(new Error("fictional refused save"));
  await show(modelA);

  await pick("Model B");
  await act(async () => { await Promise.resolve(); });
  await act(async () => { tryAgain()?.click(); await Promise.resolve(); });

  expect(tryAgain()?.getAttribute("aria-disabled")).toBe("true");
  expect(runner.run).not.toHaveBeenCalled();
});
